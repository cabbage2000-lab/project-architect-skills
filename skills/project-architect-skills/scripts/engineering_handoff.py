"""校验产品原型的运行记录与工程交接结论，生成接手说明。"""

import re

from round_recheck import verify_workspace
from plan_evidence import SOURCE_NOTES, SOURCE_URL, location_issue
from report_fields import required_text, table_row, text_list


QUALITY_AREAS = {
    "maintainability": "可维护性",
    "security": "安全",
    "testing": "可测试性",
    "deployment": "可部署性",
    "operations": "可运维性",
}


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


def handoff_section(record, root, *, current=True):
    if not isinstance(record, dict) or not isinstance(record.get("handoff"), dict):
        raise ValueError("handoff 需要工程交接记录")
    handoff = record["handoff"]
    prototype = required_text(handoff.get("prototype"), "handoff.prototype")
    scope = required_text(handoff.get("scope"), "handoff.scope")
    sections = ["## 工程交接", prototype, f"**本次交接范围**　{scope}"]
    if "snapshot" in handoff:
        sections.append(snapshot_note(handoff["snapshot"], root, current=current))
    sections.extend((
        render_prototype_run(handoff.get("run"), root),
        render_quality_conditions(handoff.get("quality"), root),
    ))
    return "\n\n".join(sections)
