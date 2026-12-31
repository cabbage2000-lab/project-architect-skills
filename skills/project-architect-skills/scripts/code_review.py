"""校验本地 Code Review 的差异、缺陷、工程质量建议与复审记录，输出 Markdown 或可续审的 JSON。"""

import argparse
import json
import re
import stat
import sys
from collections import Counter
from pathlib import Path

from change_check import DIFF_OPTIONS, collect_scope
from git_evidence import git
from report_fields import records, required_text, text_list


FORMAT = "code-review/v1"
LEVELS = ("P0", "P1", "P2", "P3")
QUALITY = {"comments": "注释质量", "conventions": "项目结构与编码规范",
           "maintainability": "复杂度、复用与可维护性"}
MODES = {"static": "静态核对", "run": "实跑"}
LAYERS = {"range": "提交范围", "staged": "暂存区", "worktree": "工作区"}
STATUSES = ("已解决", "仍存在", "部分解决", "待确认", "未复审")
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


def scope_label(scope):
    if scope["mode"] == "range":
        return f'{scope["range"]}（{scope["base"][:12]} → {scope["target"][:12]}）'
    return LAYERS[scope["mode"]] + " " + scope["branch"] + "@" + (scope["head"] or "初始提交前")[:12]


def current_scope(record):
    scope = record.get("scope")
    if not isinstance(scope, dict) or scope.get("mode") not in tuple(LAYERS):
        raise ValueError("scope 需要 change_check.py --review 的输出")
    spec = required_text(scope.get("range"), "scope.range") if scope["mode"] == "range" else None
    current = collect_scope(spec, staged=scope["mode"] == "staged", review=True,
                            sensitive=scope.get("sensitive"), sanitized=scope.get("sanitized_examples"))
    if scope != current:
        raise ValueError("审查范围或版本已变化，请重新取证")
    return current


def coverage(record, changes):
    checked = record.get("checked")
    missing = record.get("unreviewed", {})
    if not isinstance(checked, list) or not all(isinstance(p, str) for p in checked) or not isinstance(missing, dict):
        raise ValueError("checked 需要路径数组，unreviewed 需要路径和原因")
    seen = set(checked)
    if len(seen) != len(checked) or seen & missing.keys() or seen | missing.keys() != changes.keys():
        raise ValueError("checked 与 unreviewed 需要逐一覆盖改动路径，不能遗漏或重复")
    for path, reason in missing.items():
        required_text(reason, "unreviewed." + path)
    for path in checked:
        if any(change.get("conflict") for change in changes[path].values()):
            raise ValueError("冲突路径须列入 unreviewed")
    checks = text_list(record.get("checks"), "checks") if checked or record.get("checks", []) != [] else []
    pending = text_list(record["pending"], "pending") if record.get("pending", []) != [] else []
    return checks, pending, missing


def layers(scope, change):
    if scope["mode"] != "worktree":
        return [scope["mode"]]
    if change["status"] == "??":
        return ["worktree"]
    return [key for key, code in zip(("staged", "worktree"), change["status"]) if code != "."]


def line_ranges(scope, change, layer):
    """Return old/new changed lines. Never read a working file for an index or branch finding."""
    path = change["path"]
    if change["status"] == "??":
        file = Path(path)
        if not stat.S_ISREG(file.lstat().st_mode):
            return []
        with file.open("rb") as stream:
            if b"\0" in stream.read(8192):
                return []
            stream.seek(0)
            count = sum(1 for _ in stream)
        return [(range(0), range(1, count + 1))] if count else []
    endpoints = []
    if layer == "range":
        endpoints = [scope["base"], scope["target"]]
    elif layer == "staged":
        endpoints = ["--cached"]
    names = [path]
    if "old_path" in change and layer != "worktree":
        names.append(change["old_path"])
    patch = git("--literal-pathspecs", "diff", *DIFF_OPTIONS, "--no-color", "--unified=0",
                "--inter-hunk-context=0", *endpoints, "--", *names)
    result = []
    for match in HUNK.finditer(patch):
        old, old_size, new, new_size = (int(n or 1) for n in match.groups())
        result.append((range(old, old + old_size), range(new, new + new_size)))
    return result


def review_item(item, *, advisory=False):
    fields = ("target", "basis", "impact")
    if advisory:
        if "level" in item:
            raise ValueError("工程质量建议不使用缺陷等级 level")
        fields += ("category", "suggestion")
    else:
        fields += ("level", "mode", "trigger", "before", "expected", "observed", "operation")
        if "suggestion" in item:
            fields += ("suggestion",)
    row = {key: required_text(item.get(key), key) for key in fields}
    if advisory and row["category"] not in QUALITY:
        raise ValueError("工程质量建议 category 需要 " + "、".join(QUALITY))
    if not advisory and (row["level"] not in LEVELS or row["mode"] not in MODES):
        raise ValueError("level 需要 P0–P3，mode 需要 run 或 static")
    path, line, side = item.get("path"), item.get("line"), item.get("side", "new")
    if not isinstance(path, str) or not path or type(line) is not int or line < 0 or side not in ("old", "new"):
        raise ValueError("问题需要差异路径 path、行号 line 和有效的 side")
    row.update(path=path, line=line, side=side)
    return row


def locate_item(row, item, scope, checked, hunks):
    path, line = row["path"], row["line"]
    if path not in checked:
        raise ValueError(f"问题未定位到已查差异路径：{path}")
    options = list(checked[path])
    layer = item.get("layer", options[0] if len(options) == 1 else None)
    if layer not in options:
        raise ValueError(f"{path} 需要指定正确的 layer：{options}")
    change = checked[path][layer]
    if (path, layer) not in hunks:
        hunks[path, layer] = line_ranges(scope, change, layer)
    spans = hunks[path, layer]
    side = 0 if row["side"] == "old" else 1
    located = any(line in pair[side] for pair in spans) if spans else line == 0
    if not located:
        raise ValueError(f"{path}:{line} 不在所选版本的差异行内")
    row.update(layer=layer, observed_version=scope["version"])
    if row["side"] == "old" and "old_path" in change and layer != "worktree":
        row["old_path"] = change["old_path"]


def review_items(record, scope, changes, previous):
    checked = {path: changes[path] for path in record["checked"]}
    found, suggestions, hunks = {}, {}, {}
    for field, output in (("findings", found), ("suggestions", suggestions)):
        items = record.get(field, [] if field == "suggestions" else None)
        for item in records(items, field):
            row = review_item(item, advisory=field == "suggestions")
            target = row["target"]
            if target in previous or target in found or target in suggestions:
                raise ValueError(f"重复问题 {target}，请合并同根因证据或填写 rechecks")
            locate_item(row, item, scope, checked, hunks)
            output[target] = row
    return found, list(suggestions.values())


def prior_findings(previous, scope):
    if not isinstance(previous, dict) or previous.get("format") != FORMAT:
        raise ValueError("上轮记录需要 code-review/v1 格式")
    old = previous.get("scope")
    if not isinstance(old, dict) or any(old.get(k) != scope.get(k) for k in ("repository", "mode", "range", "branch")):
        raise ValueError("上轮仓库或审查范围不匹配，请确认分支和比较方式")
    if not re.fullmatch("[0-9a-f]{64}", required_text(old.get("version"), "scope.version")):
        raise ValueError("上轮缺少有效版本")
    issues = {}
    for item in records(previous.get("open"), "open"):
        row = review_item(item)
        target = row["target"]
        if target in issues or item.get("layer") not in tuple(LAYERS):
            raise ValueError("上轮问题重复或缺少 layer")
        row["layer"] = item["layer"]
        version = required_text(item.get("observed_version", old["version"]), "observed_version")
        if not re.fullmatch("[0-9a-f]{64}", version):
            raise ValueError("问题缺少有效版本")
        row["observed_version"] = version
        if "old_path" in item:
            row["old_path"] = required_text(item["old_path"], "old_path")
        issues[target] = row
    return issues


def compare(record, issues, scope):
    outcomes = {}
    for item in records(record.get("rechecks", []), "rechecks"):
        target = required_text(item.get("target"), "rechecks.target")
        status = item.get("status")
        if target not in issues or target in outcomes or status not in STATUSES:
            raise ValueError(f"复审问题未知、重复或状态无效：{target}")
        result = {"status": status, "observed": required_text(item.get("observed"), "rechecks.observed")}
        if status not in ("待确认", "未复审"):
            if item.get("mode") not in tuple(MODES):
                raise ValueError("复审需要 run 或 static")
            result["mode"] = item["mode"]
            result["operation"] = required_text(item.get("operation"), "rechecks.operation")
        if status == "已解决":
            if scope["version"] == issues[target]["observed_version"]:
                raise ValueError("版本与上轮相同，不能宣称已修复")
            if result["mode"] != "run":
                raise ValueError("已解决需要重放原用例的实跑证据")
            result["expected"] = required_text(item.get("expected"), "rechecks.expected")
            if result["expected"] != issues[target]["expected"]:
                raise ValueError("复审预期与原用例不一致")
            if issues[target]["path"] in record.get("unreviewed", {}):
                raise ValueError("原问题路径未查，不能判定已解决")
            if not record["independent"]:
                result.update(status="待确认", observed=result["observed"] + "（普通复核，仍需独立复审）")
        elif status in ("仍存在", "部分解决"):
            issues[target]["observed_version"] = scope["version"]
        outcomes[target] = result
    for target in issues:
        outcomes.setdefault(target, {"status": "未复审", "observed": "本轮没有重放记录"})
    return outcomes


def sentence(value):
    return value if value.endswith(("。", "！", "？", ".", "!", "?")) else value + "。"


def location_label(row):
    path = row.get("old_path", row["path"])
    location = f'{path}:{row["line"]}' if row["line"] else path
    side = "旧侧" if row["side"] == "old" else "新侧"
    return f'`{location}`（{LAYERS[row["layer"]]}，{side}）'


def finding_lines(row):
    lines = [
        f'#### [{row["level"]}] {row["target"]}',
        location_label(row),
        f'- 触发与影响　{sentence(row["trigger"])}{row["impact"]}',
        f'- 改前　{row["before"]}',
        f'- 预期　{row["expected"]}（{row["basis"]}）',
        f'- {MODES[row["mode"]]}　{sentence(row["operation"])}{row["observed"]}',
    ]
    if "suggestion" in row:
        lines.append("- 建议　" + row["suggestion"])
    return lines


def render(state, found, issues, previous):
    scope, outcomes = state["scope"], state["rechecks"]
    role = "独立审查" if state["independent"] else "普通核对，独立审查待确认"
    total = len(state["checked"]) + len(state["unreviewed"])
    lines = ["## 本地 Code Review", "", scope_label(scope) + " · " + scope["version"][:12],
             f'{role} · {state["reviewer"]} · 已查 {len(state["checked"])}/{total} 个路径']
    if previous is not None:
        caption = "独立复审" if state["independent"] else "普通复核，独立复审待确认"
        lines.extend(["", f'### {caption}（上轮 {previous["scope"]["version"][:12]}）'])
        if not issues:
            lines.append("上轮无未关闭问题。")
        for target, outcome in outcomes.items():
            line = f'- [{issues[target]["level"]}] {target} · {outcome["status"]}　'
            if "operation" in outcome:
                line += f'{MODES[outcome["mode"]]} {sentence(outcome["operation"])}'
            lines.append(line + outcome["observed"])
    if found:
        lines.extend(["", "### 新增问题 · 缺陷与风险" if previous is not None else "### 缺陷与风险"])
    for row in sorted(found.values(), key=lambda f: f["level"]):
        lines.extend(["", *finding_lines(row)])
    if state["suggestions"]:
        lines.extend(["", "### 工程质量建议"])
        for row in state["suggestions"]:
            lines.extend(["", f'#### {QUALITY[row["category"]]} · {row["target"]}', location_label(row),
                          f'- 依据　{row["basis"]}', f'- 维护影响　{row["impact"]}', f'- 建议　{row["suggestion"]}'])
    if not scope["changes"]:
        lines.extend(["", "范围内没有改动。"])
    if state["pending"]:
        lines.extend(["", "### 待确认事项", *("- " + v for v in state["pending"])])
    checks = list(state["checks"])
    quality = state["quality_checks"]
    checks.extend(f"{label}　{quality[key]}" for key, label in QUALITY.items() if key in quality)
    missing = [label for key, label in QUALITY.items() if key not in quality]
    if state["checked"] and missing:
        checks.append("未记录专项核对　" + "、".join(missing))
    for title, entries in (("核对依据", checks), ("未查", [f"{p}　{v}" for p, v in state["unreviewed"].items()])):
        if entries:
            lines.extend(["", f"**{title}**", *("- " + v for v in entries)])
    counts = Counter(issue["level"] for issue in state["open"])
    if counts:
        summary = "未关闭　" + "、".join(f"{level} {counts[level]} 项" for level in LEVELS if counts[level])
        if counts["P0"] or counts["P1"]:
            summary += "。建议提交前优先处理高影响问题"
    elif state["pending"] or state["unreviewed"]:
        summary = "仍有待确认或未查范围，无法判定全部通过"
    elif previous is not None and issues:
        summary = "上轮问题已逐项验证，本轮已查范围内未发现新增问题"
    elif not scope["changes"]:
        return "\n".join(lines)
    else:
        summary = "已查范围内未发现本次引入的缺陷"
    return "\n".join([*lines, "", summary + "。"])


def review(record, previous):
    scope = current_scope(record)
    # A staged deletion and an untracked replacement may share a path.
    changes = {}
    for item in scope["changes"]:
        for layer in layers(scope, item):
            changes.setdefault(item["path"], {})[layer] = item
    checks, pending, missing = coverage(record, changes)
    if set(scope.get("sensitive", [])) - missing.keys():
        raise ValueError("敏感配置须列入 unreviewed，禁止读取内容")
    reviewer = required_text(record.get("reviewer"), "reviewer")
    if type(record.get("independent")) is not bool:
        raise ValueError("independent 需要布尔值")
    issues = prior_findings(previous, scope) if previous is not None else {}
    outcomes = compare(record, issues, scope)
    quality = record.get("quality_checks", {})
    if not isinstance(quality, dict) or quality.keys() - QUALITY.keys():
        raise ValueError("quality_checks 只接受 " + "、".join(QUALITY))
    quality = {key: required_text(value, "quality_checks." + key) for key, value in quality.items()}
    found, suggestions = review_items(record, scope, changes, issues)
    remaining = [row for key, row in issues.items() if outcomes[key]["status"] != "已解决"]
    state = {"format": FORMAT, "scope": scope, "reviewer": reviewer, "independent": record["independent"],
             "checked": record["checked"], "checks": checks, "pending": pending, "unreviewed": missing,
             "quality_checks": quality, "suggestions": suggestions,
             "rechecks": outcomes, "open": remaining + list(found.values())}
    return state, render(state, found, issues, previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", nargs="?", type=Path, help="审查 JSON，默认读标准输入")
    parser.add_argument("--previous", type=Path, help="上轮 --state 的 JSON 文件")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--state", action="store_true", help="输出可供下轮复审的 JSON")
    output.add_argument("--save", type=Path, help="在目标仓库外新建复审记录，保留 Markdown 输出")
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8")) if args.record else json.load(sys.stdin)
        if not isinstance(record, dict):
            raise ValueError("需要审查记录对象")
        if args.previous and "previous" in record:
            raise ValueError("只能指定一份上轮记录")
        previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else record.get("previous")
        if (args.previous or "previous" in record) and previous is None:
            raise ValueError("上轮记录为空")
        state, report = review(record, previous)
        data = json.dumps(state, ensure_ascii=False, indent=2)
        if args.save:
            if args.save.resolve().is_relative_to(Path.cwd()):
                raise ValueError("请指定目标仓库外的新文件，避免把记录纳入下一轮审查")
            with args.save.open("x", encoding="utf-8") as stream:
                stream.write(data + "\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"无法交付代码审查：{error}\n")
    print(data if args.state else report)


if __name__ == "__main__":
    main()
