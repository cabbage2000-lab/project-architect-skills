"""在目标仓库核对、预览或维护英文编码规范及项目指引引用。"""

import re
import sys
from pathlib import Path

from coding_references import CODING, visible_lines
from standards import complete_section, run_cli


TEMPLATE = Path(__file__).resolve().parents[1] / "templates/coding-standards.md"
NAMING = "Use precise, domain-specific names."
LEGACY_NAMING = NAMING + " Comment on intent and non-obvious constraints."
REQUIRED_SECTIONS = ("## Principles", "## Comments")
LEGACY_COMMENTS = (
    "- Add or update required comments in the same change as the code.",
    "- Document public APIs and core business functions at their definitions. Explain their purpose, "
    "contracts, and relevant constraints, side effects, or failure conditions.",
    "- Explain non-obvious business rules, complex algorithms, and compatibility constraints near the "
    "affected code. Cover ordering, concurrency, transactions, retries, and error handling where "
    "mistakes are easy to make.",
    "- Explain why a constraint exists and what must be preserved. Use verified facts only.",
    "- Follow the project's existing comment language and style. Default to Chinese when no convention "
    "exists.",
    "- Avoid redundant comments that merely restate the code.",
    "- Before completing a change, review the diff and fix missing, outdated, or misleading comments.",
)


def complete_priority(item, present, lines, newline):
    """优先级是上一条的续行，不能补在穿插的其他规则之后。"""
    lead, order = item.split("\n")
    key = order.strip()
    joined = lead + " " + key
    if joined in present:
        index = present[joined]
        lines[index] = lines[index].replace(joined, lead + newline + order)
        present[lead] = present[key] = index
        return
    if lead not in present:
        return
    index = present[lead]
    if present.get(key) == index + 1:
        return
    following = lines[index + 1].rstrip("\r\n") if index + 1 < len(lines) else ""
    if key not in present and " > " in following and order.startswith(following):
        lines[index + 1] = order + newline
        present[key] = index + 1
        return
    continuation = order
    if key in present:
        continuation = lines[present[key]].rstrip("\r\n")
        lines[present[key]] = ""
    lines[index] = lines[index].rstrip("\r\n") + newline + continuation + newline
    present[key] = index


def upgrade_comments(text, rules, newline):
    """仅升级已识别的模板规范。缺少注释章节时放在设计规则之后。"""
    lines = text.splitlines(keepends=True)
    visible = list(visible_lines(text))
    headings = {line.strip().casefold(): i for i, line in visible if re.match(r"^ {0,3}#{1,6}\s", line)}
    if "## principles" not in headings:
        return text

    start = headings.get("## code design", headings["## principles"])
    in_design = "## code design" in headings
    comment_rules = set(rules.splitlines()).union(LEGACY_COMMENTS)
    index = len(lines)
    for i, line in visible:
        if i <= start:
            continue
        # 仅标题被删时沿用原有条目。保留前一节下的手写子标题及其内容。
        if re.match(r"^ {0,3}#{1,2}\s", line) or line.strip() in comment_rules:
            index = i
            break
        if re.match(r"^ {0,3}#{3,6}\s", line):
            in_design = False
        # 旧版把命名和注释合在一行，只迁移未经编辑的原句。
        if in_design and lines[i].rstrip("\r\n") == "- " + LEGACY_NAMING:
            lines[i] = lines[i].replace(LEGACY_NAMING, NAMING)

    if "## comments" not in headings:
        prefix = "" if not lines[index - 1].strip() else newline
        if not lines[index - 1].endswith(("\n", "\r")):
            prefix += newline
        suffix = newline if index == len(lines) else newline * 2
        lines.insert(index, prefix + "## Comments" + suffix)
    return complete_section("".join(lines), "## Comments", rules, newline, legacy_rules=LEGACY_COMMENTS)


def standards_body(work, target, record):
    """新建时只允许省略可选规则。更新时保留项目手写内容并补齐必备章节。"""
    old = work.read(target)
    newline = work.newline(target)
    template = TEMPLATE.read_text(encoding="utf-8").strip()
    title, *parts = re.split(r"\n\n(?=## )", template)
    sections = dict(part.split("\n\n", 1) for part in parts)
    if old and old.strip():
        text = complete_section(old, "## Principles", sections["## Principles"], newline,
                                title=title, complete_multiline=complete_priority)
        return upgrade_comments(text, sections["## Comments"], newline)
    omit = record.get("omit", [])
    if not isinstance(omit, list) or not all(isinstance(item, str) for item in omit):
        raise ValueError("omit 需要模板规则首行数组")
    excluded = {NAMING if item == LEGACY_NAMING else item for item in omit}
    kept = [title]
    for heading, rules in sections.items():
        items = []
        for item in re.split(r"\n(?=- )", rules):
            first = item.splitlines()[0].removeprefix("- ")
            if heading in REQUIRED_SECTIONS or first not in excluded:
                items.append(item)
            excluded.discard(first)
        if items:
            kept.append(heading + "\n\n" + "\n".join(items))
    if excluded:
        raise ValueError("omit 只能指定模板现有规则的首行")
    return ("\n\n".join(kept) + "\n").replace("\n", newline)


def main():
    return run_cli(__doc__, CODING, standards_body, extra_fields=("omit",))


if __name__ == "__main__":
    sys.exit(main())
