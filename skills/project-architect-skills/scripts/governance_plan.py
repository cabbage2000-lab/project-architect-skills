"""校验按维护影响排序的治理候选，并生成本轮治理计划。"""

import argparse
import json
import sys
from pathlib import Path

from inspection_coverage import coverage_lines
from necessary_docs import PENDING, required_text, table_row, text_list
from plan_evidence import check_sources
from report_publication import HANDOFF_PATH, REPORT_PATH, previous_report, read_published
from round_recheck import DEFERRED, OPTIONAL, plan_candidates, verify_workspace, workspace_snapshot


READY = "可执行"
UNVERIFIED = "待验证"
NOT_RUN = "未执行"
PLAN_FIELDS = {
    "scope": "目标与范围",
    "baseline": "改前基线",
    "steps": "执行步骤",
    "acceptance": "验收方法",
    "rollback": "回退办法",
}


def select_candidates(candidates, mode, root=None):
    targets = set()
    selected = {}
    deferred = []
    checked = []
    for index, candidate in enumerate(candidates):
        field = f"candidates[{index}]"
        if not isinstance(candidate, dict):
            raise ValueError(f"{field} 需要治理候选记录")
        target = required_text(candidate.get("target"), f"{field}.target")
        if target in targets:
            raise ValueError(f"{field}.target 重复，请合并同一治理目标的证据（{target}）")
        targets.add(target)

        title = required_text(candidate.get("title"), f"{field}.title")
        sources = text_list(candidate.get("evidence"), f"{field}.evidence")
        impact = required_text(candidate.get("impact"), f"{field}.impact")
        reason = required_text(candidate.get("reason"), f"{field}.reason")
        status = candidate.get("status")
        if status not in (READY, PENDING, UNVERIFIED, DEFERRED, OPTIONAL, NOT_RUN):
            raise ValueError(f"{field}.status 需要可执行、待确认、待验证、暂缓、可选优化或未执行")

        if mode == "inspect":
            if status != NOT_RUN:
                candidate = {**candidate, "disposition": status}
            if status in (PENDING, UNVERIFIED, DEFERRED, OPTIONAL):
                reason = f"{status}。{reason}"
            status = NOT_RUN
        elif status == NOT_RUN:
            raise ValueError(f"{field}.status 在 execute 模式下需要写明暂缓类型")
        elif status == READY:
            requirements = {
                label: required_text(candidate.get(key), f"{field}.{key}") for key, label in PLAN_FIELDS.items()
            }
            if root is not None:
                usable, issues = check_sources(sources, root, require_local_on_error=True)
                if issues:
                    reason += " 待核实出处：" + "、".join(issues) + "。"
                    status = READY if usable else PENDING
                    sources = usable or sources
        checked.append({**candidate, "target": target, "status": status, "evidence": sources, "reason": reason})
        evidence = "、".join(sources)
        if status == READY:
            details = {
                "优先理由": reason,
                "维护影响": impact,
                "核对依据": evidence,
                **requirements,
            }
            selected[target] = (title, details)
            continue
        deferred.append((title, status, reason, impact, evidence))
    return selected, deferred, checked


def prepare_plan(record, *, preview=False, root=None):
    if not isinstance(record, dict):
        raise ValueError("治理计划记录需要 JSON 对象")
    mode = record.get("mode")
    if mode not in ("execute", "inspect"):
        raise ValueError("mode 需要 execute 或 inspect")
    candidates = record.get("candidates")
    if not isinstance(candidates, list):
        raise ValueError("candidates 需要数组，无治理候选时传入 []")

    if "inspection" in record:
        if root is not None:
            verify_workspace(record["inspection"], root)
            version, previous = previous_report(root)
            record = {"report_base": version, "previous": previous, **record}
            if record["previous"] is None and (root / REPORT_PATH).is_file():
                record["previous_unavailable"] = True
        candidates = plan_candidates(record, candidates)
    selected, deferred, checked = select_candidates(candidates, mode, root)
    lines = ["## 治理计划", ""]
    if "coverage" in record:
        lines.extend(coverage_lines(record["coverage"]))
    if selected:
        if preview:
            lines.append(f"本轮拟治理 {len(selected)} 项，待授权。")
        else:
            lines.append(f"本轮按以下顺序执行 {len(selected)} 项。")
        for number, (title, details) in enumerate(selected.values(), 1):
            lines.extend(["", f"### {number}. {title}", ""])
            lines.extend(f"- **{label}**　{value}" for label, value in details.items())
    elif mode == "inspect" and deferred:
        lines.append("本轮仅交付治理建议。")
    else:
        lines.append("本轮无可执行的治理事项。")
    if deferred:
        lines.extend([
            "", "### 未纳入本轮执行", "",
            "| 发现 | 状态 | 原因 | 维护影响 | 核对依据 |",
            "| --- | --- | --- | --- | --- |", *(table_row(row) for row in deferred),
        ])
    if preview and selected:
        lines.extend([
            "", "本轮治理如何处理？", "",
            "- A. **同意治理（推荐）**　拟执行项已有基线和验收方法，按计划逐项修复。",
            "- B. **仅交付检查结果**　在会话中查看报告和建议。",
        ])
        if len(selected) > 1:
            lines.append("- C. **逐项选择**　分别决定本轮执行哪些事项。")
    titles = {target: title for target, (title, _) in selected.items()}
    checked_plan = {**record, "candidates": checked}
    checked_plan.pop("scoring", None)
    return "\n".join(lines) + "\n", titles, checked_plan


def build_plan(record, *, preview=False, replay=False):
    root = None if replay else Path.cwd()
    report, titles, _ = prepare_plan(record, preview=preview, root=root)
    return report, titles


def render_report(record, *, preview=False):
    return build_plan(record, preview=preview)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", nargs="?", type=Path, help="治理候选 JSON，默认读取标准输入")
    read = parser.add_mutually_exclusive_group()
    read.add_argument("--previous", action="store_true", help="只读输出上轮可重放记录，没有记录时返回 null")
    read.add_argument("--previous-handoff", action="store_true", help="只读输出已保存的独立交接缺口和报告版本")
    read.add_argument("--workspace", nargs="+", metavar="FILE", help="标识本轮验收文件的实际内容，含未提交编辑")
    parser.add_argument("--preview", action="store_true", help="预览拟治理事项并在有入选项时提示授权")
    parser.add_argument("--json", action="store_true", help="返回计划及其 Markdown，配合 --workspace 则返回签名和文件清单")
    args = parser.parse_args()
    try:
        if args.previous:
            print(json.dumps(previous_report(Path.cwd())[1], ensure_ascii=False))
            return
        if args.previous_handoff:
            version, state, _ = read_published(Path.cwd() / HANDOFF_PATH)
            packet = {"base": version, **state} if isinstance(state, dict) and "items" in state else None
            print(json.dumps(packet, ensure_ascii=False))
            return
        if args.workspace:
            snapshot = workspace_snapshot(args.workspace, Path.cwd())
            print(json.dumps(snapshot, ensure_ascii=False) if args.json else snapshot["workspace"])
            return
        if args.record is None:
            record = json.load(sys.stdin)
        else:
            record = json.loads(args.record.read_text(encoding="utf-8"))
        report, _, checked = prepare_plan(record, preview=args.preview, root=Path.cwd())
        if args.json:
            report = json.dumps({"markdown": report, "plan": checked}, ensure_ascii=False) + "\n"
    except (OSError, ValueError) as error:
        parser.exit(2, f"治理计划无法汇总（{error}）\n")
    sys.stdout.write(report)


if __name__ == "__main__":
    main()
