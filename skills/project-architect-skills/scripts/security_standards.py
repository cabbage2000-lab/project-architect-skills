"""在目标仓库核对、预览或维护独立的英文安全规范及项目指引引用。"""

import re
import sys
from pathlib import Path

from coding_references import SECURITY, visible_lines
from standards import complete_section, run_cli


TEMPLATE = Path(__file__).resolve().parents[1] / "templates/security-standards.md"


def standards_body(old, newline, _record):
    """保留手写规范，在已有安全小节补齐规则或为其独立建节。"""
    template = TEMPLATE.read_text(encoding="utf-8")
    if not old or not old.strip():
        return template.replace("\n", newline)
    title, *sections = re.split(r"\n\n(?=## )", template.strip())
    headings = {line.strip().casefold() for _, line in visible_lines(old) if line.lstrip().startswith("#")}
    text = old
    for index, section in enumerate(sections):
        heading, rules = section.split("\n\n", 1)
        # 首节可在总标题后原位恢复。其余缺失小节追加到文末，避免移动手写内容。
        after_title = index == 0 and title.casefold() in headings
        if not after_title and heading.casefold() not in headings:
            text += (newline if text.endswith(newline) else newline * 2) + heading + newline
        text = complete_section(text, heading, rules, newline, title=title if after_title else None)
    return text


if __name__ == "__main__":
    sys.exit(run_cli(__doc__, SECURITY, standards_body))
