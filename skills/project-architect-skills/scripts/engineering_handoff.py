"""校验产品原型的运行记录与工程交接结论，生成接手说明。"""

import re

from round_recheck import verify_workspace
from plan_evidence import SOURCE_NOTES, SOURCE_URL, location_issue
from report_fields import records, required_text, table_row, text_list


QUALITY_AREAS = {
    "maintainability": "可维护性",
    "security": "安全",
    "testing": "可测试性",
    "deployment": "可部署性",
    "operations": "可运维性",
}
OPEN = ("未通过", "待确认")


def rule_basis(basis, root):
    """A source is normative only when the collector identifies its authority."""
    if not isinstance(basis, dict) or basis.get("kind") not in ("产品约定", "认可的验收样例", "产品确认"):
        raise ValueError("规则 basis.kind 需要产品约定、认可的验收样例或产品确认")
    source = required_text(basis.get("source"), "规则 basis.source")
    kind = basis["kind"]
    if source.startswith(SOURCE_NOTES):
        if kind != "产品确认" or not source.startswith("观察：") or not source.removeprefix("观察：").strip():
            raise ValueError("规则 basis.source 需要可定位的约定、样例或产品确认原话")
    elif not SOURCE_URL.match(source):
        issue = location_issue(source, root, require_file=True)
        if issue:
            return "待确认", f"{source}（{issue}）"
    return "已确认", f"{kind} · {source}"


def product_rules(handoff, root):
    rules = {}
    rows = []
    for rule in records(handoff.get("rules", []), "handoff.rules"):
        name = required_text(rule.get("rule"), "handoff.rules.rule")
        if name in rules:
            raise ValueError(f"handoff.rules.rule 重复：{name}")
        status, source = rule_basis(rule["basis"], root) if "basis" in rule else ("待确认", "尚缺产品预期出处")
        check = required_text(rule.get("check", f"向产品方核实「{name}」并记录约定或认可的验收样例。"), "规则 check")
        rules[name] = {"status": status, "detail": source, "next": check}
        rows.append(table_row((name, status, source)))
    if not rows:
        return "### 产品规则\n\n产品预期待确认。当前记录没有单列规则及其预期出处。", rules
    return "\n".join(["### 产品规则", "", "| 业务规则 | 产品预期 | 预期出处 |", "| --- | --- | --- |", *rows]), rules


def evidence_text(item, field, root, *, required):
    if not required and "evidence" not in item:
        return ""
    sources = text_list(item.get("evidence"), f"{field}.evidence")
    for source in sources:
        if source in SOURCE_NOTES:
            raise ValueError(f"{field}.evidence 缺少观察或资料内容")
        if source.startswith(SOURCE_NOTES) or SOURCE_URL.match(source):
            continue
        issue = location_issue(source, root, require_file=True)
        if issue:
            raise ValueError(f"{field}.evidence 无法定位 {source}（{issue}）")
    return "、".join(sources)


def render_prototype_run(run, root):
    if not isinstance(run, dict) or run.get("status") not in ("通过", "未通过", "待确认"):
        raise ValueError("handoff.run.status 需要通过、未通过或待确认")
    lines = ["### 复现原型", "", f"**{run['status']}**"]
    attempted = run["status"] != "待确认"
    for key, label in (("operation", "环境与操作"), ("expected", "预期"), ("observed", "实测")):
        if attempted or key in run:
            # 保留用户可复制的命令块、工作目录和逐行输出。
            value = required_text(run.get(key), f"handoff.run.{key}", preserve_lines=True)
            lines.extend(["", f"**{label}**", "", value])
    sources = evidence_text(run, "handoff.run", root, required=attempted)
    if sources:
        lines.extend(["", f"**核对依据**　{sources}"])
    if run["status"] != "通过":
        next_step = required_text(run.get("next"), "handoff.run.next")
        lines.extend(["", f"**接下来要核实**　{next_step}"])

    return "\n".join(lines)


def render_quality_conditions(quality, root):
    if not isinstance(quality, dict) or quality.keys() != QUALITY_AREAS.keys():
        raise ValueError("handoff.quality 需要覆盖 " + "、".join(QUALITY_AREAS))
    lines = ["### 工程质检", "", "| 交接条件 | 结论 | 范围与观察 | 依据 | 下一步 |",
             "| --- | --- | --- | --- | --- |"]
    for key, label in QUALITY_AREAS.items():
        field = f"handoff.quality.{key}"
        item = quality[key]
        if not isinstance(item, dict) or item.get("status") not in ("通过", "未通过", "待确认", "不适用"):
            raise ValueError(f"{field}.status 需要通过、未通过、待确认或不适用")
        status = item["status"]
        detail = required_text(item.get("detail"), f"{field}.detail")
        sources = evidence_text(item, field, root, required=status != "待确认")
        next_step = ""
        if status in ("未通过", "待确认") or "next" in item:
            next_step = required_text(item.get("next"), f"{field}.next")
        lines.append(table_row((label, status, detail, sources or "—", next_step or "—")))
    return "\n".join(lines)


def snapshot_note(snapshot, root, *, current):
    if not isinstance(snapshot, dict):
        raise ValueError("handoff.snapshot 需要工作区签名及文件清单")
    workspace = snapshot.get("workspace")
    if not isinstance(workspace, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", workspace):
        raise ValueError("handoff.snapshot.workspace 需要 --workspace 生成的 SHA256 签名")
    files = text_list(snapshot.get("files"), "handoff.snapshot.files", preserve_lines=True)
    heading = f"**取证版本**　{workspace}"
    if not current:
        return heading + "\n\n签名范围（含缺失路径）　" + "、".join(files)
    verify_workspace(snapshot, root)
    present, absent = [], []
    for name in files:
        (present if (root / name).is_file() else absent).append(name)
    lines = [heading]
    if present:
        lines.append("核实时存在　" + "、".join(present))
    if absent:
        lines.append("核实时缺失　" + "、".join(absent))
    return "\n\n".join(lines)


def combined_status(statuses):
    if "未通过" in statuses:
        return "未通过"
    if any(status != "通过" for status in statuses):
        return "待确认"
    return "通过"


def goal_verdict(statuses):
    return {"未通过": "受阻", "待确认": "待确认", "通过": "可以交付"}[combined_status(statuses)]


def delivery_goals(value):
    goals = records(value if isinstance(value, list) else [value], "handoff.goal")
    if not goals:
        raise ValueError("handoff.goal 需要至少一个交付目标")
    return [{"name": required_text(goal.get("name"), "handoff.goal.name"),
             "requires": list(dict.fromkeys(text_list(goal.get("requires"), "handoff.goal.requires")))}
            for goal in goals]


def goal_section(goal, conditions):
    required = goal["requires"]
    blockers, verified = [], []
    for key in required:
        if key not in conditions:
            raise ValueError(f"handoff.goal.requires 未知条件：{key}")
        label, item = conditions[key]
        status = item["status"]
        observation = item["detail"]
        if item.get("evidence"):
            observation += "（" + "、".join(item["evidence"]) + "）"
        if status == "通过":
            verified.append(f"{label} · {observation}")
        else:
            action = item.get("next") or "核实这项条件对当前目标的适用范围。"
            blockers.append(f"- {label} · {status}。{observation} 下一步　{action}")
    verdict = goal_verdict([conditions[key][1]["status"] for key in required])
    lines = [f"### 本次目标 · {goal['name']}", "", f"**{verdict}**"]
    if verified:
        lines.extend(["", "已核实", "", *(f"- {item}" for item in verified)])
    if blockers:
        lines.extend(["", "需先处理", "", *blockers])
    return "\n".join(lines)


def quality_gaps(key, item, root):
    gaps = {}
    for gap in records(item["gaps"], f"handoff.quality.{key}.gaps"):
        label = required_text(gap.get("target"), f"{key}.gaps.target")
        target = f"{key}:{label}"
        if target in gaps or gap.get("status") not in OPEN:
            raise ValueError(f"{key}.gaps 需要独立的未通过或待确认事项：{label}")
        finding = {**gap, "detail": required_text(gap.get("detail"), f"{target}.detail"),
                   "next": required_text(gap.get("next"), f"{target}.next")}
        evidence_text(finding, target, root, required=finding["status"] == "未通过")
        gaps[target] = gap_record(label, finding)
    if not gaps or combined_status([gap["status"] for gap in gaps.values()]) != item["status"]:
        raise ValueError(f"{key}.gaps 与该交接条件的结论不一致")
    return gaps


def handoff_conditions(run, quality, rules, replay, root):
    reproduction = {**run, "detail": run.get("observed", "复现条件待核实")}
    if "check" not in run and run.get("operation") and run.get("expected"):
        reproduction["check"] = run["operation"] + "\n\n预期　" + run["expected"]
    conditions = {"run": ("复现原型", reproduction)}
    conditions.update({key: (label, quality[key]) for key, label in QUALITY_AREAS.items()})
    gaps, members = {}, {}
    for key, (label, item) in conditions.items():
        if key in QUALITY_AREAS and "gaps" in item:
            findings = quality_gaps(key, item, root)
            members[key] = list(findings)
            gaps.update(findings)
        elif item["status"] in OPEN:
            gaps[key] = gap_record(label, item)
    pending_rules = [name for name, item in rules.items() if item["status"] == "待确认"]
    for name, item in rules.items():
        key = "rule:" + name
        conditions[key] = (name, {**item, "status": "通过" if item["status"] == "已确认" else "待确认"})
        if item["status"] == "待确认":
            gaps[key] = gap_record(name, item)
    rules_known = bool(rules) and not pending_rules
    conditions["rules"] = ("产品规则", {
        "status": "通过" if rules_known else "待确认",
        "detail": "、".join(f"{name}（{rules[name]['detail']}）" for name in (pending_rules or rules)) or "尚缺产品预期出处",
        "next": "取得产品约定或认可的验收样例。",
    })
    if pending_rules:
        members["rules"] = ["rule:" + name for name in pending_rules]
    elif not rules:
        gaps["rules"] = gap_record("产品预期出处", conditions["rules"][1])
    if not isinstance(replay, dict):
        raise ValueError("guide_replay 需要独立复验记录")
    replay_item = {"status": replay.get("status", "待确认"),
                   "detail": replay.get("reason") or replay.get("observed") or "尚缺独立接手记录",
                   "next": "交由独立接手者复验维护导读并记录结果。"}
    conditions["guide_replay"] = ("独立接手复验", replay_item)
    return conditions, gaps, members


def handoff_assessment(record, root, *, current=True):
    if not isinstance(record, dict) or not isinstance(record.get("handoff"), dict):
        raise ValueError("handoff 需要工程交接记录")
    handoff = record["handoff"]
    prototype = required_text(handoff.get("prototype"), "handoff.prototype")
    scope = required_text(handoff.get("scope"), "handoff.scope")
    run = handoff.get("run")
    quality = handoff.get("quality")
    run_text = render_prototype_run(run, root)
    quality_text = render_quality_conditions(quality, root)
    rules_text, rules = product_rules(handoff, root)
    conditions, gaps, members = handoff_conditions(run, quality, rules, record.get("guide_replay", {}), root)
    sections = ["## 工程交接", prototype, f"**本次交接范围**　{scope}"]
    state = {"prototype": prototype, "scope": scope, "items": gaps}
    if "goal" in handoff:
        goals = delivery_goals(handoff["goal"])
        sections.extend(goal_section(item, conditions) for item in goals)
        state["goal"] = goals if isinstance(handoff["goal"], list) else goals[0]
        required = dict.fromkeys(key for item in goals for key in item["requires"])
        state["conditions"] = {}
        for key in required:
            label, item = conditions[key]
            state["conditions"][key] = {"label": label, "status": item["status"]}
            if key in members:
                state["conditions"][key]["members"] = members[key]
            if item["status"] == "不适用":
                gaps[key] = gap_record(label, {**item, "status": "待确认",
                                              "next": "核实这项条件对当前目标的适用范围。"})
            if key == "guide_replay" and item["status"] in OPEN:
                gaps[key] = gap_record(label, item)
    else:
        sections.append("**交付目标待确认**　当前仅交代已核实的运行范围和工程条件。")
    if "snapshot" in handoff:
        sections.append(snapshot_note(handoff["snapshot"], root, current=current))
        state["initial_snapshot"] = handoff["snapshot"]
    sections.extend((rules_text, run_text, quality_text))
    for key in QUALITY_AREAS:
        if key in members:
            details = [f"- {gaps[t]['label']} · {gaps[t]['status']}。{gaps[t]['observed']} 核对方法　{gaps[t]['check']}"
                       for t in members[key]]
            sections.append(f"**{QUALITY_AREAS[key]}的待办事项**\n\n" + "\n".join(details))
    return "\n\n".join(sections), state


def handoff_section(record, root, *, current=True):
    return handoff_assessment(record, root, current=current)[0]


def gap_record(label, item):
    status = item["status"]
    return {"label": label, "original_status": status, "status": status, "observed": item["detail"],
            "check": required_text(item.get("check", item["next"]), f"{label}.check", preserve_lines=True),
            "next": item["next"], "evidence": item.get("evidence", [])}


def rechecked_goals(state, items):
    if "conditions" not in state:
        return [], {}
    conditions = {key: dict(item) for key, item in state["conditions"].items()}
    for key, item in conditions.items():
        if key in items:
            item["status"] = items[key]["status"]
        elif "members" in item:
            item["status"] = combined_status([items[target]["status"] for target in item["members"]])
    goal = state["goal"]
    goals = goal if isinstance(goal, list) else [goal]
    lines = ["**按各项最近一次取证判断**", ""]
    for goal in goals:
        required = [conditions[key] for key in goal["requires"]]
        verdict = goal_verdict([item["status"] for item in required])
        pending = "、".join(f"{item['label']}（{item['status']}）" for item in required if item["status"] != "通过")
        lines.append(f"- {goal['name']} · {verdict}" + (f"。尚需核实或处理　{pending}" if pending else ""))
    return lines + [""], conditions


def recheck_handoff(record, previous, root, verify_guide):
    """Update only the findings for which the receiver supplied fresh observations."""
    if not isinstance(record, dict):
        raise ValueError("交接复检需要 updates 记录")
    updates = records(record.get("updates"), "updates")
    if not updates:
        raise ValueError("updates 需要至少一项实际复检")
    items = dict(previous["items"])
    rows, seen = [], set()
    if "snapshot" in record:
        rows.extend([snapshot_note(record["snapshot"], root, current=True), ""])
    for update in updates:
        target = required_text(update.get("target"), "updates.target")
        if target not in items or target in seen:
            raise ValueError(f"updates.target 需要对应一项已留存且本轮尚未登记的缺口：{target}")
        seen.add(target)
        old = items[target]
        status = required_text(update.get("status"), "updates.status")
        if status not in (*OPEN, "通过"):
            raise ValueError("updates.status 需要通过、未通过或待确认")
        observed = required_text(update.get("observed"), "updates.observed")
        operation = required_text(update.get("operation"), "updates.operation", preserve_lines=True)
        evidence = evidence_text(update, "updates", root, required=status != "待确认")
        item = {**old, "status": status, "operation": operation, "observed": observed,
                "evidence": update.get("evidence", [])}
        item.pop("snapshot", None)
        item.pop("basis", None)
        if "snapshot" in record:
            item["snapshot"] = record["snapshot"]
        if status == "通过" and (target == "rules" or target.startswith("rule:")):
            confirmed, source = rule_basis(update.get("basis"), root)
            if confirmed != "已确认":
                raise ValueError(f"updates.basis 预期出处仍待确认：{source}")
            item["basis"] = update["basis"]
            evidence = "、".join((evidence, source))
        if target == "guide_replay" and status == "通过":
            if "guide_replay" not in record or verify_guide(record, root)[0] != "通过":
                raise ValueError("关闭独立复验缺口需要本轮通过的 guide_replay")
        if status in OPEN:
            item["next"] = required_text(update.get("next", old.get("next")), "updates.next")
        else:
            item.pop("next", None)
        if "check" in update:
            item["check"] = required_text(update["check"], "updates.check", preserve_lines=True)
        items[target] = item
        result = "已解决" if status == "通过" else status
        rows.extend([f"### {item['label']} · {result}", "",
                     f"上次结论　{old['status']}。{old['observed']}", "", operation, "", f"本次实测　{observed}"])
        if evidence:
            rows.extend(["", "本次依据　" + evidence])
        if item.get("next"):
            rows.extend(["", "下一步　" + item["next"]])
        rows.append("")
    carried = [f"{item['label']}（{item['status']}）" for key, item in items.items() if key not in seen]
    if carried:
        rows.append("本轮未复检，沿用上次结论　" + "、".join(carried))
    goals, conditions = rechecked_goals(previous, items)
    state = {**previous, "items": items}
    if conditions:
        state["conditions"] = conditions
    return "## 本轮交接缺口复检\n\n" + "\n".join(goals + rows).rstrip(), state
