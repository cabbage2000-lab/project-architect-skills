"""在目标仓库核对、预览或维护独立的英文安全规范及项目指引引用。"""

import re
import sys
from pathlib import Path

from coding_references import SECURITY, visible_lines
from standards import complete_section, run_cli


TEMPLATE = Path(__file__).resolve().parents[1] / "templates/security-standards.md"
# 与 Configuration and Secrets 的四条规则依次对应。仅替换原样保留的旧模板行。
LEGACY_RULES = (
    "- Never open, search, or load configuration files that may contain secrets, including .env, .env.local, "
    "and production credential files. Exclude them from bulk searches, diffs, history, and tool inputs.",
    "- Read ordinary project configuration and confirmed sanitized examples such as .env.example only as needed. "
    "Check paths and documentation before opening files. If unsure, skip the file and request a redacted example.",
    "- Never request or retrieve real API keys, tokens, passwords, private keys, or other credentials. "
    "Do not dump environment variables or inspect logs for secret values.",
    "- Never print, log, store, commit, or share secret values. Use variable names and placeholders. "
    "If a secret appears unexpectedly, report only its type and location.",
)


def add_section_heading(text, heading, rules, newline):
    """整组模板条目原样保留时原位恢复标题，避免单条相同的手写规则被重新分节。"""
    lines = text.splitlines(keepends=True)
    entries = rules.splitlines()
    for index, line in visible_lines(text):
        if line != entries[0]:
            continue
        block = lines[index:index + len(entries)]
        if [item.rstrip("\r\n") for item in block] == entries:
            gap = newline if index and lines[index - 1].strip() else ""
            lines.insert(index, gap + heading + newline * 2)
            return "".join(lines)
    return text + (newline if text.endswith(newline) else newline * 2) + heading + newline


def standards_body(work, target, _record):
    """保留手写规范，在已有安全小节补齐规则或为其独立建节。"""
    old = work.read(target)
    newline = work.newline(target)
    template = TEMPLATE.read_text(encoding="utf-8")
    if not old or not old.strip():
        return template.replace("\n", newline)
    title, *sections = re.split(r"\n\n(?=## )", template.strip())
    headings = {line.strip().casefold() for _, line in visible_lines(old) if line.lstrip().startswith("#")}
    text = old
    for index, section in enumerate(sections):
        heading, rules = section.split("\n\n", 1)
        after_title = index == 0 and title.casefold() in headings
        if not after_title and heading.casefold() not in headings:
            text = add_section_heading(text, heading, rules, newline)
        legacy = LEGACY_RULES if heading == "## Configuration and Secrets" else ()
        text = complete_section(text, heading, rules, newline, title=title if after_title else None,
                                legacy_rules=legacy)
    return text


if __name__ == "__main__":
    sys.exit(run_cli(__doc__, SECURITY, standards_body))
