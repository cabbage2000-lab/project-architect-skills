"""对照项目约定与已取证的控制措施，汇总一个维护单元的安全检查。"""

import argparse
import json
import sys
from pathlib import Path

from inspection_coverage import inspection_output, selected_checks
from necessary_docs import COVERED, GAP, NOT_APPLICABLE, PENDING, overall_status, project_summary
from report_fields import labeled_fields, records, required_text, table_row, text_list
from sensitive_paths import sensitive_config


BASIC = "安全检查"
API = "api_security"
API_LABEL = "API 暴露与访问控制"
AREAS = {
    "access": "身份、权限与数据隔离",
    "input": "输入与外部资源边界",
    "data": "敏感数据与日志",
    "secrets": "配置与凭据处理",
    "dependencies": "依赖与构建",
    "deployment": "部署与运行权限",
    "tests": "安全回归验证",
}
CONTROLS = {"exposure": "开放范围", "authn": "身份认证", "signature": "请求验签", "authz": "资源授权"}
EXPOSURE = ("本地", "内部", "外部")
UNCHECKED = "未查"


def observation(item, field, status):
    detail = required_text(item.get("detail"), f"{field}.detail")
    evidence = text_list(item.get("evidence"), f"{field}.evidence")
    lines = [f"{detail}　依据　{'、'.join(evidence)}"]
    if status == GAP:
        level = required_text(item.get("level"), f"{field}.level")
        if level not in ("高", "中", "低"):
            raise ValueError(f"{field}.level 需要高、中或低")
        lines.append(f"- 风险　{level}")
    lines.extend(labeled_fields(item, field, (
        ("impact", "影响", status == GAP),
        ("next", "下一步", status in (GAP, PENDING)),
        ("verify", "复核方法", status == GAP),
    )))
    return lines


def compare_controls(review, field):
    expected, actual = review.get("expected"), review.get("actual")
    for key, values in (("expected", expected), ("actual", actual)):
        if not isinstance(values, dict) or values.keys() != CONTROLS.keys():
            raise ValueError(f"{field}.{key} 需要 {', '.join(CONTROLS)}")
    failures, unknown, pairs = [], [], []
    for key, label in CONTROLS.items():
        rule, observed = expected[key], actual[key]
        rules = EXPOSURE if key == "exposure" else ("必需", "豁免")
        observations = EXPOSURE if key == "exposure" else ("已落实", "未落实")
        if key != "exposure" and rule == "豁免":
            observations += (NOT_APPLICABLE,)
        if rule not in (*rules, PENDING) or observed not in (*observations, PENDING):
            raise ValueError(f"{field} 的 {key} 约定或观察无效")
        if PENDING in (rule, observed):
            unknown.append(label)
        elif key == "exposure":
            if EXPOSURE.index(observed) > EXPOSURE.index(rule):
                failures.append("超出约定开放范围")
        elif rule == "必需" and observed == "未落实":
            failures.append(f"缺少{label}")
        if rule == "豁免" and observed == "未落实":
            pairs.append("豁免 → 按约定未启用")
        elif observed == NOT_APPLICABLE:
            pairs.append("按约定豁免")
        else:
            pairs.append(f"{rule} → {observed}")
    return failures, unknown, pairs


def api_section(api):
    if not isinstance(api, dict) or not isinstance(api.get("complete"), bool):
        raise ValueError("api.complete 需要布尔值")
    inventory = api.get("inventory")
    entries = [] if inventory == [] else text_list(inventory, "api.inventory")
    if len(set(entries)) != len(entries):
        raise ValueError("api.inventory 入口重复")
    states, limits = set(), []
    complete = api["complete"]
    lines = observation(api, "api", COVERED if complete else PENDING)
    if not complete:
        states.add(PENDING)
        limits.append("API 清单待补齐")
    if not entries and complete:
        states.add(NOT_APPLICABLE)

    seen = set()
    rows, notes = [], []
    confirmed = failed = 0
    available = set(entries)
    for index, review in enumerate(records(api.get("reviews", []), "api.reviews")):
        field = f"api.reviews[{index}]"
        group = text_list(review.get("entries"), f"{field}.entries")
        for entry in group:
            if entry not in available or entry in seen:
                raise ValueError(f"{field}.entries 含清单外或重复入口")
            seen.add(entry)
        failures, unknown, pairs = compare_controls(review, field)
        basis = text_list(review.get("basis"), f"{field}.basis")
        name = "、".join(group)
        if unknown:
            states.add(PENDING)
            limits.append(f"{name} 的{'、'.join(unknown)}待确认")
        else:
            confirmed += len(group)
        if failures:
            failed += len(group)
        status = GAP if failures else PENDING if unknown else COVERED
        states.add(status)
        conclusion = "、".join(failures) or status
        if unknown and failures:
            conclusion += "，另有待确认项"
        rows.append(table_row((name, *pairs, conclusion)))
        notes.extend(["", f"**{name}**　约定出处　{'、'.join(basis)}", "",
                      *observation(review, field, status)])

    missing = [entry for entry in entries if entry not in seen]
    if missing:
        states.add(UNCHECKED)
        limits.append("API 未查　" + "、".join(missing))
        rows.extend(table_row((entry, "—", "—", "—", "—", UNCHECKED)) for entry in missing)
    coverage = {"complete": complete, "total": len(entries), "verified": confirmed,
                "pending": len(seen) - confirmed, "unchecked": len(missing), "failed": failed}
    if entries:
        lines.extend(["", f"清单内 {len(entries)} 个入口，四项均已核实 {confirmed} 个，"
                      f"待确认 {coverage['pending']} 个，未查 {len(missing)} 个。"
                      f"其中 {failed} 个入口存在已确认问题。",
                      "", "各列按「约定 → 观察」排列。", "",
                      table_row(("入口", *CONTROLS.values(), "结论")), "| --- | --- | --- | --- | --- | --- |",
                      *rows, *notes])
    status = overall_status(states, bool(limits))
    header = ["", f"### {API_LABEL}", "", f"**{status}**　{'清单完整' if complete else '清单待补齐'}", ""]
    return header + lines, status, limits, coverage


def render_report(record, *, as_json=False):
    if not isinstance(record, dict):
        raise ValueError("检查记录需要 JSON 对象")
    selected = selected_checks(record, (API,), BASIC)
    if not selected:
        raise ValueError("selected 需要本次检查项及维护单元")
    unit = next(iter(selected.values()))
    checks = record.get("checks", {})
    if not isinstance(checks, dict) or checks.keys() - AREAS.keys():
        raise ValueError("checks 需要由已知安全检查项组成的对象")
    if BASIC not in selected and checks:
        raise ValueError("仅核对 API 时不能提交其他 checks")
    states, limits, answers = set(), [], {}
    coverage = None
    if "api" in record:
        sections, status, reasons, coverage = api_section(record["api"])
        states.add(status)
        limits.extend(reasons)
        if status != UNCHECKED:
            answers[API] = status, "、".join(reasons)
    else:
        sections = ["", f"### {API_LABEL}", "", "未查。缺少入口清单。"]
        states.add(UNCHECKED)
        limits.append("API 未查")

    if BASIC in selected:
        for key, label in AREAS.items():
            items = records(checks.get(key, []), f"checks.{key}")
            sections.extend(["", f"### {label}"])
            if not items:
                sections.extend(["", UNCHECKED])
                states.add(UNCHECKED)
                limits.append(f"{label}未查")
            for index, item in enumerate(items):
                field = f"checks.{key}[{index}]"
                status = required_text(item.get("status"), f"{field}.status")
                if status not in (COVERED, GAP, PENDING, NOT_APPLICABLE):
                    raise ValueError(f"{field}.status 无效")
                states.add(status)
                if status == PENDING:
                    limits.append(f"{label}待确认")
                sections.extend(["", f"**{status}**", "", *observation(item, field, status)])
    status = overall_status(states, bool(limits))
    if BASIC in selected and status != UNCHECKED:
        answers[BASIC] = status, "、".join(dict.fromkeys(limits))
    summary = project_summary(record["project"]) if "project" in record else []
    lines = [f"## {BASIC} · {unit}", "", *summary, f"**检查结果**　{status}", *sections]
    return inspection_output(lines, selected, answers, as_json, BASIC, status, api_coverage=coverage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", nargs="?", type=Path, help="脱敏检查记录 JSON，默认读取标准输入")
    parser.add_argument("--json", action="store_true", help="返回质检章节和检查范围记录")
    args = parser.parse_args()
    try:
        if args.record is None:
            record = json.load(sys.stdin)
        else:
            if sensitive_config(args.record) or sensitive_config(args.record.resolve()):
                raise ValueError("不能使用敏感配置作为检查记录")
            record = json.loads(args.record.read_text(encoding="utf-8"))
        report = render_report(record, as_json=args.json)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"安全检查记录无法汇总（{error}）\n")
    sys.stdout.write(report)


if __name__ == "__main__":
    main()
