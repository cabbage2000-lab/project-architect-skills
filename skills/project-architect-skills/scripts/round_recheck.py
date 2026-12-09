"""按同一入口和验收用例核对初检、最终工作区与上轮交付。"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from inspection_coverage import coverage_units, indexed_units
from report_fields import records, required_text, table_row, text_list


PASS, FAIL, UNKNOWN = "通过", "未通过", "待验证"
DEFERRED, OPTIONAL = "暂缓", "可选优化"
DEFINITION = ("check", "unit", "operation", "expected")


def workspace_snapshot(paths, root):
    """Identify the actual scoped inputs, including untracked edits and missing files."""
    files = {}
    for name in paths:
        path = root / name
        if not path.resolve().is_relative_to(root) or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError(f"工作区文件需要仓库内的相对路径：{name}")
        key = path.relative_to(root).as_posix()
        if not path.exists():
            files[key] = None
            continue
        if not path.is_file():
            raise ValueError(f"请列出参与验收的具体文件：{name}")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(131072), b""):
                digest.update(chunk)
        files[key] = [path.stat().st_mode & 0o111, digest.hexdigest()]
    data = json.dumps(files, sort_keys=True).encode()
    return {"workspace": "sha256:" + hashlib.sha256(data).hexdigest(), "files": sorted(files)}


def verify_workspace(block, root, default_files=None, *, require_signature=False):
    if not isinstance(block, dict):
        return
    files = block.get("files", default_files)
    workspace = block.get("workspace")
    if require_signature or (files and isinstance(workspace, str) and workspace.startswith("sha256:")):
        names = text_list(files, "workspace.files", preserve_lines=True)
        if workspace != workspace_snapshot(names, root)["workspace"]:
            raise ValueError("验收文件在取证后已变化，请在当前工作区重放用例并更新工作区签名")


def verify_delivery_workspace(inspection, final, root):
    if final is None:
        verify_workspace(inspection, root)
        return
    if not isinstance(final, dict):
        raise ValueError("final_check 需要工作区和用例记录")
    initial_files = inspection.get("files")
    if initial_files is not None:
        initial_names = text_list(initial_files, "inspection.files", preserve_lines=True)
        final_names = text_list(final.get("files", initial_names), "final_check.files", preserve_lines=True)
        missing = set(map(Path, initial_names)) - set(map(Path, final_names))
        if missing:
            raise ValueError("final_check.files 遗漏初检验收文件：" + "、".join(map(str, sorted(missing))))
    initial_id = required_text(inspection.get("workspace"), "inspection.workspace")
    verify_workspace(final, root, initial_files, require_signature=bool(initial_files) and initial_id.startswith("sha256:"))


def outcome(row, field):
    result = required_text(row.get("result"), field + ".result")
    if result not in (PASS, FAIL, UNKNOWN):
        raise ValueError(f"{field}.result 需要通过、未通过或待验证")
    return {"result": result, "observed": required_text(row.get("observed"), field + ".observed")}


def observations(block, field, originals=None):
    if not isinstance(block, dict):
        raise ValueError(f"{field} 需要工作区和用例记录")
    required_text(block.get("workspace"), field + ".workspace")
    if "files" in block:
        for name in text_list(block["files"], field + ".files", preserve_lines=True):
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(f"{field}.files 需要仓库相对路径")
    cases = {}
    for index, row in enumerate(records(block.get("cases"), field + ".cases")):
        location = f"{field}.cases[{index}]"
        target = required_text(row.get("target"), location + ".target")
        if target in cases:
            raise ValueError(f"{location}.target 重复：{target}")
        original = (originals or {}).get(target, {})
        case = {"target": target}
        for key in DEFINITION:
            value = required_text(row.get(key, original.get(key)), location + "." + key,
                                  preserve_lines=key in ("operation", "expected"))
            if key in original and value != original[key]:
                raise ValueError(f"{location}.{key} 与初检用例不同，请另列新的用例")
            case[key] = value
        case.update(outcome(row, location))
        if "repair_evidence" in row:
            case["repair_evidence"] = required_text(row["repair_evidence"], location + ".repair_evidence")
        if "comparison" in row:
            if not isinstance(row["comparison"], dict):
                raise ValueError(f"{location}.comparison 需要同一用例在历史版本的观察")
            case["comparison"] = row["comparison"]
        cases[target] = case
    if originals and originals.keys() - cases.keys():
        raise ValueError("final_check 缺少初检用例的收尾复检：" + "、".join(originals.keys() - cases.keys()))
    return cases


def scoped_cases(coverage, cases, *, initial):
    selected, results, _ = coverage_units(coverage)
    by_unit = {key: set() for key in selected}
    for case in cases.values():
        key = case["check"], case["unit"]
        if key not in selected:
            raise ValueError(f"用例 {case['target']} 超出选定范围：{key}")
        by_unit[key].add(case["result"])
    for key, outcomes in by_unit.items():
        row = results.get(key, {"status": "未查", "verdict": "未查"})
        verdict = row.get("verdict")
        if row["status"] == "未查" and outcomes - {UNKNOWN}:
            raise ValueError(f"{key} 记为未查，已有实际用例结果，请核对覆盖记录")
        if initial:
            if verdict is None:
                raise ValueError(f"{key} 的用例需要对应专家回传的 verdict")
            if verdict == FAIL and FAIL not in outcomes:
                raise ValueError(f"{key} 的未通过结论缺少失败用例")
            if verdict != FAIL and FAIL in outcomes:
                raise ValueError(f"{key} 的检查结论与失败用例不符")
            if verdict == PASS and (PASS not in outcomes or UNKNOWN in outcomes):
                raise ValueError(f"{key} 的通过结论需要已通过的用例")
    return selected, results


def delivery_coverage(coverage, cases, final):
    if "added" in final:
        added = indexed_units(final["added"], "added")
        for row in added.values():
            required_text(row.get("reason"), "final_check.added.reason")
        coverage = {**coverage, "selected": [*coverage["selected"], *added.values()]}
    if "results" in final:
        updated = {**coverage, "results": final["results"]}
        scoped_cases(updated, cases, initial=True)
        return updated
    selected, results = scoped_cases(coverage, cases, initial=False)
    outcomes = {key: set() for key in selected}
    for case in cases.values():
        outcomes[case["check"], case["unit"]].add(case["result"])
    updated = []
    for key, row in results.items():
        values = outcomes[key]
        if row["status"] == "未查" or (not values and row.get("verdict") == "不适用"):
            updated.append(row)
            continue
        partial = row["status"] == "部分已查" or UNKNOWN in values or not values
        verdict = FAIL if FAIL in values else ("待确认" if partial else PASS)
        item = {**row, "status": "部分已查" if partial else "已查", "verdict": verdict}
        if partial:
            item.setdefault("reason", "最终工作区尚有用例待验证")
        updated.append(item)
    return {**coverage, "results": updated}


def prior_cases(previous):
    if previous is None:
        return {}
    cases = observations(previous, "previous")
    coverage_units(previous.get("coverage"))
    required_text(previous.get("initial_workspace"), "previous.initial_workspace")
    for row in previous["cases"]:
        case = cases[required_text(row["target"], "previous.cases.target")]
        for key in ("decision", "workspace"):
            case[key] = required_text(row.get(key), "previous.cases." + key)
        if not isinstance(row.get("fixed"), bool):
            raise ValueError("previous.cases.fixed 需要布尔值")
        case["fixed"] = row["fixed"]
        if row.get("deferred") or case["decision"] == DEFERRED:
            case["deferred"] = True
        if row.get("carried"):
            case["carried"] = True
    return cases


def same_case(first, second):
    return all(first[key] == second[key] for key in DEFINITION)


def disposition(item):
    status = item.get("status")
    return item.get("disposition", status) if status == "未执行" else status


def plan_candidates(plan, candidates):
    cases = observations(plan["inspection"], "inspection")
    scoped_cases(plan.get("coverage"), cases, initial=True)
    previous = prior_cases(plan.get("previous"))
    for case in cases.values():
        historical_replays(case, plan.get("previous"))
    prepared = []
    for candidate in records(candidates, "candidates"):
        target = required_text(candidate.get("target"), "candidates.target")
        status = disposition(candidate)
        if status == OPTIONAL:
            if target in cases and cases[target]["result"] == FAIL:
                raise ValueError(f"{target} 已有失败用例，请核对可选优化与必修问题的归属")
            prepared.append(candidate)
            continue
        if target not in cases:
            raise ValueError(f"inspection 缺少治理目标 {target} 的验收用例")
        case = cases[target]
        if case["result"] == PASS:
            continue
        old = previous.get(target)
        if (status == "可执行" and old and same_case(old, case) and old.get("deferred")
                and candidate.get("resume") is not True and case["result"] == FAIL):
            reason = required_text(candidate.get("reason"), "candidates.reason")
            candidate = {**candidate, "status": DEFERRED, "reason": "沿用上轮暂缓决定。" + reason}
        elif case["result"] == UNKNOWN and candidate.get("status") == "可执行":
            candidate = {**candidate, "status": UNKNOWN, "reason": case["observed"]}
        prepared.append(candidate)
    return prepared


def historical_replays(case, previous):
    comparisons = case.get("comparison", {})
    evidence = {}
    for key, row in comparisons.items():
        if key not in ("initial", "delivered") or not isinstance(row, dict) or not previous:
            raise ValueError("comparison 需要对应上轮的 initial 或 delivered 版本")
        revision = previous["initial_workspace" if key == "initial" else "workspace"]
        if row.get("workspace") != revision:
            raise ValueError("comparison.workspace 与上轮相应版本不符")
        evidence[key] = outcome(row, "comparison." + key)
    return evidence


def origin(case, old, previous, evidence, earlier_scope, workspace):
    if not previous:
        return ""
    if old and not same_case(old, case):
        return "用例口径变化，来源待确认"
    if case["result"] == UNKNOWN:
        return "本次待验证"
    if case["result"] == PASS:
        if old and old["fixed"] and old["result"] == PASS:
            return "此前修复仍通过" if old.get("carried") else "上轮修复仍通过"
        return "原问题已消除" if old and old["result"] == FAIL else ""
    if old and old.get("deferred"):
        return "上轮暂缓"
    if old and old["result"] == FAIL:
        return "上轮未修好" if old["decision"] == "未修好" else "上轮遗留"
    initial = evidence.get("initial", {}).get("result")
    delivered = evidence.get("delivered", {}).get("result")
    if old and old["fixed"]:
        if delivered == FAIL:
            return "上轮未修好，原项重开"
        if workspace == old["workspace"] and delivered != PASS:
            return "原项重开，来源待确认"
        return "旧问题复发，原项重开"
    key = (case["check"], case["unit"])
    if (initial == PASS and delivered == FAIL and case.get("repair_evidence")
            and previous["initial_workspace"] != previous["workspace"]):
        return "修复引入回归"
    if old and old["result"] == UNKNOWN:
        return "上轮待验证，本次确认"
    initial_scope, delivered_scope = earlier_scope
    earlier = initial_scope.get(key, {})
    if delivered_scope.get(key, {}).get("status", "未查") == "未查" and not old:
        return "本次首次覆盖该入口"
    if initial == FAIL and earlier.get("status") == "已查" and earlier.get("verdict") != "不适用":
        return "上轮漏检"
    return "来源待确认"


def decision_for(case, baseline, status, review, deferred):
    if case["result"] == UNKNOWN:
        return "待确认" if status == "待确认" or review == "待确认" else UNKNOWN
    if case["result"] == PASS:
        if review == PASS and baseline and baseline["result"] == FAIL:
            return "已修复"
        return PASS
    if review in (PASS, "已解决", "发现差异"):
        return "未修好"
    if deferred:
        return DEFERRED
    if review in ("待确认", UNKNOWN):
        return review
    if status in ("待确认", UNKNOWN):
        return status
    return "需修复"


def round_summary(counts, scope, limits, lines, heading, *, replay_ok):
    open_states = ("需修复", "未修好", DEFERRED, "待确认", UNKNOWN, "未复检")
    labels = ("已修复", "上轮修复仍通过", *open_states, OPTIONAL)
    counts_text = "，".join(f"{label} {counts[label]} 项" for label in labels if counts[label])
    if not counts_text:
        counts_text = "已核对的用例均通过" if counts[PASS] else "本轮没有可判定的用例"
    has_pending = bool(limits) or any(counts[label] for label in open_states)
    if replay_ok and (counts[PASS] or counts["已修复"]) and not has_pending:
        counts_text += "。本轮暂无需要修复的问题"
    summary = [f"{heading}（{scope}）。{counts_text}。"]
    if limits:
        summary.append("覆盖尚不完整的入口　" + "、".join(dict.fromkeys(limits)) + "。")
    if lines:
        summary.extend(["", "| 入口 | 问题或用例 | 当前状态 | 来源 | 实测 |", "| --- | --- | --- | --- | --- |", *lines])
    return "\n".join(summary)


def finding_row(case, decision, source, evidence, baseline):
    observations = [case["observed"]]
    if baseline and baseline["result"] != case["result"]:
        observations = ["初检　" + baseline["observed"], "收尾　" + case["observed"]]
    for key, label in (("initial", "上轮初检"), ("delivered", "上轮交付")):
        if key in evidence:
            observations.append(label + "实测　" + evidence[key]["observed"])
    if case.get("repair_evidence"):
        observations.append(case["repair_evidence"])
    return table_row((case["unit"], case["target"], decision, source or "本轮", "。".join(observations)))


def current_case(case, baseline, candidate, review, old, workspace):
    tracked = old if old and same_case(old, case) else {}
    deferred = review == DEFERRED or disposition(candidate) == DEFERRED or (
        tracked.get("deferred") and candidate.get("resume") is not True
    )
    decision = decision_for(case, baseline, disposition(candidate), review, deferred)
    failed_before = (baseline and baseline["result"] == FAIL) or tracked.get("result") == FAIL
    fixed = tracked.get("fixed") or (case["result"] == PASS and failed_before)
    saved = {key: value for key, value in case.items() if key != "comparison"}
    saved.update(decision=decision, fixed=bool(fixed), workspace=workspace)
    if deferred and case["result"] != PASS:
        saved["deferred"] = True
    return saved


def closeout_source(case, baseline, source, changed, added):
    if case["result"] != FAIL:
        return source
    if baseline is None:
        if (case["check"], case["unit"]) in added:
            return "收尾首次覆盖该入口"
        return source or "收尾首次发现，来源待确认"
    if baseline["result"] == PASS:
        return "修复引入回归" if changed and case.get("repair_evidence") else "收尾发现差异，来源待确认"
    return "原先受阻，本次确认" if baseline["result"] == UNKNOWN else source


def unchecked_rows(carried, selected, results):
    lines = []
    for target, old in carried.items():
        if old["result"] == PASS and not old["fixed"]:
            continue
        key = old["check"], old["unit"]
        reason = "本次未重放" if key in selected else "本次范围外"
        lines.append(table_row((old["unit"], target, "未复检", reason, "上次记录为" + old["decision"])))
        row = results.get(key, {})
        if row.get("status") == "已查":
            verdict = FAIL if row.get("verdict") == FAIL else "待确认"
            results[key] = {**row, "status": "部分已查", "verdict": verdict, "reason": "上轮用例尚未重放"}
    return lines


def round_result(plan, final=None, reviews=(), *, show_cases=True, replay_ok=True):
    inspection = plan["inspection"]
    initial = observations(inspection, "inspection")
    cases = initial if final is None else observations(final, "final_check", initial)
    coverage = plan["coverage"]
    if final is not None:
        coverage = delivery_coverage(coverage, cases, final)
    selected, results, _ = coverage_units(coverage)
    previous = plan.get("previous")
    old_cases = prior_cases(previous)
    last_scope = coverage_units(previous["coverage"])[1] if previous else {}
    initial_scope = last_scope
    if previous and "initial_coverage" in previous:
        initial_scope = coverage_units(previous["initial_coverage"])[1]
    workspace = (final or inspection)["workspace"]
    changed = workspace != inspection["workspace"] and any(item.get("changes") for item in reviews)
    added = {(row["check"], row["unit"]) for row in (final or {}).get("added", [])}
    candidates = {item["target"]: item for item in plan["candidates"]}
    review_by_target = {item["target"]: item["status"] for item in reviews}
    counts = Counter()
    lines = []
    saved = {}
    for target, case in cases.items():
        old = old_cases.get(target)
        baseline = initial.get(target)
        # Show where a finding came from even after the current repair passes.
        evidence = historical_replays(baseline or case, previous)
        version = inspection["workspace"] if baseline else workspace
        source = origin(baseline or case, old, previous, evidence, (initial_scope, last_scope), version)
        if final is not None:
            source = closeout_source(case, baseline, source, changed, added)
        saved[target] = current_case(case, baseline, candidates.get(target, {}), review_by_target.get(target),
                                     old, workspace)
        decision = saved[target]["decision"]
        counts[decision] += 1
        if source == "上轮修复仍通过" and decision == PASS:
            counts[source] += 1
        if show_cases and (decision != PASS or source or (baseline and baseline["result"] != PASS)):
            display = {**(baseline or {}), **case}
            lines.append(finding_row(display, decision, source, evidence, baseline))
    carried = {target: {**old, "carried": True} for target, old in old_cases.items() if target not in cases}
    unchecked = unchecked_rows(carried, selected, results)
    counts["未复检"] = len(unchecked)
    lines.extend(unchecked)
    saved.update(carried)
    coverage = {**coverage, "results": list(results.values())}
    counts[OPTIONAL] = sum(disposition(item) == OPTIONAL for item in candidates.values())
    limits = [unit for (check, unit) in selected if results.get((check, unit), {}).get("status") != "已查"]
    scope = "、".join(dict.fromkeys(unit for check, unit in selected))
    heading = "最终工作区复检" if final is not None else ("与上轮对照" if previous else "初检")
    state = {"workspace": workspace, "initial_workspace": inspection["workspace"],
             "coverage": coverage, "cases": list(saved.values())}
    initial_files = inspection.get("files")
    files = (final or {}).get("files", initial_files)
    if files:
        state["files"] = sorted(set(files))
    if initial_files and initial_files != files:
        state["initial_files"] = sorted(set(initial_files))
    if coverage != plan["coverage"]:
        state["initial_coverage"] = plan["coverage"]
    summary = round_summary(counts, scope, limits, lines, heading, replay_ok=replay_ok)
    if not previous and plan.get("previous_unavailable"):
        summary += "\n\n现有报告缺少可比较的上轮记录，本轮建立基线。"
    return summary, state
