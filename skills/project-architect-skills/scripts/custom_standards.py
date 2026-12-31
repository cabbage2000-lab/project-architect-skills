"""用户同意扫描后，将已核实的项目约定写入独立规范。"""

import re
import sys

from coding_references import CUSTOM, GUIDES, file_standard, visible_lines
from sensitive_paths import sensitive_config
from standards import custom_template, digest, local_path, run_cli, safe_path


HEADING = "## Project Conventions"
MARKER = "<!-- project-architect-skills:conventions "
FOOTER = re.compile(re.escape(MARKER) + r"(\d+) ([0-9a-f]{64}) -->\r?$", re.M)

CUSTOM_FIELDS = {"scan_confirmed", "analysis", "conventions"}


def english_rules(value):
    if not isinstance(value, list):
        raise ValueError("conventions 需要英文规则数组")
    for line in value:
        if (not isinstance(line, str) or len(line.splitlines()) != 1 or line != line.strip()
                or not re.search("[a-zA-Z]", line) or re.search(r"[\u3400-\u9fff]|<!--|(?:^|\s)@", line)):
            raise ValueError("conventions 每项须为单行英文规则，不能包含导入或管理标记")
    return list(dict.fromkeys(value))


def conventions(text, desired, newline):
    """仅接管上轮写入的项目规则。正文中的人工段落始终保留。"""
    markers = list(FOOTER.finditer(text))
    if text.count(MARKER) != len(markers) or len(markers) > 1:
        raise ValueError("项目规则校验信息异常，保留原文件")
    prefix, suffix = text, ""
    if markers:
        marker = markers[0]
        end = marker.start()
        start = end - int(marker[1])
        if start < 0 or digest(text[start:end].encode()) != marker[2]:
            raise ValueError("项目规则已被人工修改，保留原文件，请核对冲突")
        prefix = text[:start]
        suffix = text[marker.end():].removeprefix("\n")
    if desired is None:
        return text
    manual = prefix + suffix
    lines = manual.splitlines(keepends=True)
    visible = list(visible_lines(manual))
    present = {lines[index].strip().removeprefix("- ") for index, _ in visible}
    pending = [line for line in english_rules(desired) if line not in present]
    if not pending:
        return prefix + suffix
    heading = HEADING + newline * 2
    section = next((i for i, line in visible if line.strip() == HEADING), None)
    if manual.strip() == "# Custom Standards":
        heading = ""
    elif section is not None:
        heading = ""
        if not markers:
            end = next((i for i, line in visible if i > section and line.startswith("#")), len(lines))
            prefix, suffix = "".join(lines[:end]), "".join(lines[end:])
    separator = "" if prefix.endswith(newline * 2) else newline if prefix.endswith(newline) else newline * 2
    body = separator + heading + "".join("- " + rule + newline for rule in pending)
    footer = f"{MARKER}{len(body)} {digest(body.encode())} -->{newline}"
    return prefix + body + footer + suffix


def validate_analysis(work, target, analysis):
    """仅核对用户授权范围内的出处，不读取来源正文或保存分析。"""
    if not isinstance(analysis, dict) or set(analysis) != {"sources", "flow", "decision"}:
        raise ValueError("analysis 需要 sources、flow 和 decision")
    for field in ("flow", "decision"):
        if not isinstance(analysis[field], str) or not analysis[field].strip():
            raise ValueError(f"analysis.{field} 需要非空说明")
    sources = analysis["sources"]
    if not isinstance(sources, list) or not sources:
        raise ValueError("analysis.sources 需要本轮已核对的项目文件路径数组")
    for name in sources:
        path = local_path(name)
        if (path in (*GUIDES, target) or file_standard(path) or sensitive_config(path)
                or not safe_path(work.scope / path).is_file()):
            raise ValueError("analysis.sources 请使用范围内实际存在的非敏感项目资料，排除指引和规范")


def standards_body(work, target, record):
    text = custom_template(work, target, record)
    if CUSTOM_FIELDS.isdisjoint(record):
        return conventions(text, None, work.newline(target))
    if record.get("scan_confirmed") is not True:
        raise ValueError("用户明确同意扫描项目上下文后才能设置 scan_confirmed 为 true")
    validate_analysis(work, target, record.get("analysis"))
    if record.get("conventions") is None:
        raise ValueError("conventions 需要本轮完整的项目规则数组")
    return conventions(text, record["conventions"], work.newline(target))


if __name__ == "__main__":
    sys.exit(run_cli(__doc__, CUSTOM, standards_body, extra_fields=CUSTOM_FIELDS))
