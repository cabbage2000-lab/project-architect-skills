"""在目标仓库核对、预览或维护英文编码规范及项目指引引用。"""

import argparse
import codecs
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

from coding_references import (AGENTS, GUIDES, add_reference, entrypoints, import_tree, imports, locate,
                               references, visible_lines)
from report_publication import publish_file


TEMPLATE = Path(__file__).resolve().parents[1] / "templates/coding-standards.md"
NAMING = "Use precise, domain-specific names."
LEGACY_NAMING = NAMING + " Comment on intent and non-obvious constraints."
REQUIRED_SECTIONS = ("## Principles", "## Comments")
HEADING = "## Project Conventions"
MARKER = "<!-- project-architect-skills:conventions "
FOOTER = re.compile(re.escape(MARKER) + r"(\d+) ([0-9a-f]{64}) -->\r?$", re.M)


def digest(content):
    return hashlib.sha256(content).hexdigest() if content is not None else None


def local_path(name):
    if not isinstance(name, str) or not name.strip() or any(ord(c) < 32 for c in name):
        raise ValueError("需要有效的项目相对路径")
    path = Path(name)
    if path.anchor or ".." in path.parts or ".git" in name.casefold().split("/") or "\\" in name:
        raise ValueError(f"路径超出允许范围 {name}")
    return path


def safe_path(path):
    local_path(str(path))
    for part in (*reversed(path.parents), path):
        if part.is_symlink():
            raise ValueError(f"不通过符号链接读写 {part}")
    return path


def read_bytes(path):
    safe_path(path)
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"{path} 不是普通文件")
    return path.read_bytes()


class Workspace:
    """预览和写入共用同一份字节快照，路径均相对于本轮选定的目录。"""

    def __init__(self, scope):
        self.scope = safe_path(local_path(scope))
        if not self.scope.is_dir():
            raise ValueError(f"目标目录不存在 {scope}")
        self.original = {}
        self.planned = {}

    def read(self, path):
        if path not in self.original:
            self.original[path] = read_bytes(self.scope / local_path(str(path)))
        content = self.original[path]
        if content is None:
            return None
        text = content.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError(f"{path} 不是 UTF-8 文档")
        return text

    def newline(self, path):
        match = re.search(r"\r?\n|\r", self.read(path) or "")
        return match[0] if match else "\n"

    def stage(self, path, text):
        old = self.original[path] or b""
        encoding = "utf-8-sig" if old.startswith(codecs.BOM_UTF8) else "utf-8"
        self.planned[path] = text.encode(encoding)

    def effective(self, path):
        if path in self.planned:
            return self.planned[path].decode("utf-8-sig")
        return self.read(path)

    def versions(self):
        return {str(self.scope / path): digest(data) for path, data in self.original.items()}

    def verify(self, expected):
        for path, data in expected.items():
            if read_bytes(self.scope / path) != data:
                raise ValueError(f"{self.scope / path} 在维护期间有变化")

    def publish(self):
        expected = self.original.copy()
        applied = []
        try:
            for path, content in self.planned.items():
                if expected[path] == content:
                    continue
                self.verify(expected)
                if not publish_file(self.scope / path, expected[path], content):
                    raise ValueError(f"{path} 发生并发编辑")
                applied.append(path)
                expected[path] = content
                self.verify(expected)
        except (OSError, ValueError) as error:
            # 仅回退仍为本次写入版本的文件。保留并发保存的内容。
            preserved = []
            for path in reversed(applied):
                target = self.scope / path
                try:
                    if read_bytes(target) != self.planned[path]:
                        preserved.append(str(target))
                    elif self.original[path] is None:
                        target.unlink()
                    elif not publish_file(target, self.planned[path], self.original[path]):
                        preserved.append(str(target))
                except (OSError, ValueError):
                    preserved.append(str(target))
            if preserved:
                raise ValueError(f"{error}，请核对保留的文件 {', '.join(preserved)}") from error
            raise


def english_rules(value):
    if not isinstance(value, list):
        raise ValueError("conventions 需要英文规则数组")
    for line in value:
        if (not isinstance(line, str) or len(line.splitlines()) != 1 or line != line.strip()
                or not re.search("[a-zA-Z]", line) or re.search(r"[\u3400-\u9fff]|<!--|(?:^|\s)@", line)):
            raise ValueError("conventions 每项须为单行英文规则，不能包含导入或管理标记")
    return list(dict.fromkeys(value))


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


def complete_section(text, heading, rules, newline, *, title=None):
    """在必备小节内补齐模板条目。只有原则小节允许紧跟规范总标题新建。"""
    lines = text.splitlines(keepends=True)
    visible = list(visible_lines(text))
    sections = [i for i, line in visible if line.strip().casefold() == heading.casefold()]
    if len(sections) > 1:
        raise ValueError(f"存在多个 {heading} 小节，请核对原文")
    if sections:
        start = sections[0]
    elif title:
        start = next((i for i, line in visible if line.strip().casefold() == title.casefold()), None)
        if start is None:
            return text
    else:
        raise ValueError(f"无法定位 {heading} 小节，请核对原文")

    # 以现有条目为插入位置，保留穿插的人工说明和行尾注释。
    present = {}
    for i, line in visible:
        if i <= start:
            continue
        if re.match(r"^ {0,3}#{1,6}\s", line):
            break
        present[line.strip()] = i
    for item in re.split(r"\n(?=- )", rules):
        if "\n" in item:
            complete_priority(item, present, lines, newline)

    if not sections:
        lines[start] = lines[start].rstrip("\r\n") + newline * 2 + heading + newline
    missing = []
    previous = start
    for rule in rules.splitlines():
        if rule.strip() not in present:
            missing.append(rule)
            continue
        previous = present[rule.strip()]
        if missing:
            lines[previous] = newline.join([*missing, lines[previous]])
            missing.clear()
    if missing:
        gap = newline * 2 if previous == start else newline
        lines[previous] = lines[previous].rstrip("\r\n") + gap + newline.join(missing) + newline
        if previous == start and start + 1 < len(lines) and lines[start + 1].strip():
            lines[start] += newline
    return "".join(lines)


def upgrade_comments(text, rules, newline):
    """仅升级已识别的模板规范。缺少注释章节时放在设计规则之后。"""
    lines = text.splitlines(keepends=True)
    visible = list(visible_lines(text))
    headings = {line.strip().casefold(): i for i, line in visible if re.match(r"^ {0,3}#{1,6}\s", line)}
    if "## principles" not in headings:
        return text

    start = headings.get("## code design", headings["## principles"])
    in_design = "## code design" in headings
    comment_rules = set(rules.splitlines())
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
    return complete_section("".join(lines), "## Comments", rules, newline)


def standards_body(old, omit, newline):
    """新建时只允许省略可选规则。更新时保留项目手写内容并补齐必备章节。"""
    template = TEMPLATE.read_text(encoding="utf-8").strip()
    title, *parts = re.split(r"\n\n(?=## )", template)
    sections = dict(part.split("\n\n", 1) for part in parts)
    if old and old.strip():
        text = complete_section(old, "## Principles", sections["## Principles"], newline, title=title)
        return upgrade_comments(text, sections["## Comments"], newline)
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
    if section is not None:
        heading = ""
        if not markers:
            end = next((i for i, line in visible if i > section and line.startswith("#")), len(lines))
            prefix, suffix = "".join(lines[:end]), "".join(lines[end:])
    separator = "" if prefix.endswith(newline * 2) else newline if prefix.endswith(newline) else newline * 2
    body = separator + heading + "".join("- " + rule + newline for rule in pending)
    footer = f"{MARKER}{len(body)} {digest(body.encode())} -->{newline}"
    return prefix + body + footer + suffix


def plan(record):
    unknown = set(record) - {"scope", "tools", "standards", "conventions", "omit", "versions"}
    if unknown:
        raise ValueError("未知字段 " + ", ".join(sorted(unknown)))
    work = Workspace(record.get("scope", "."))
    paths, claude = entrypoints(work.read, record.get("tools"))
    requested = local_path(record["standards"]) if "standards" in record else None
    target, refs = locate(work.read, paths, requested)
    old = work.read(target)
    newline = work.newline(target)
    text = standards_body(old, record.get("omit", []), newline)
    text = conventions(text, record.get("conventions"), newline)
    if not any(not line.startswith("#") for _, line in visible_lines(text)):
        raise ValueError(f"{target} 缺少规范正文，请核对已有内容")
    if any(path in (*GUIDES, target) for path in imports(text, target)):
        raise ValueError(f"{target} 存在循环导入")
    work.stage(target, text)
    for path in paths:
        result = add_reference(work.read(path) or "", path, target, refs[path], work.newline(path))
        effective = list(references(result, path, target))
        if len(effective) != 1 or effective[0][0] != target:
            raise ValueError(f"{path} 规范引用无效")
        work.stage(path, result)
    if claude:
        if claude not in paths and work.read(claude) is None:
            work.stage(claude, "@" + str(AGENTS) + "\n")
        chain = list(import_tree(work.effective, claude))
        if sum(chain.count(path) for path in paths) > 1 or chain.count(target) > 1:
            raise ValueError(f"{claude} 重复导入规范，请核对引用链")
    if "versions" in record and record["versions"] != work.versions():
        raise ValueError("文件版本与预览不一致，请重新核对")
    return work


def report(work, mode):
    files, diff = {}, []
    for path, new in work.planned.items():
        name = str(work.scope / path)
        old = work.original[path]
        files[name] = "unchanged" if old == new else "create" if old is None else "update"
        if mode == "preview" and old != new:
            diff.extend(difflib.unified_diff(
                (old or b"").decode("utf-8-sig").splitlines(), new.decode("utf-8-sig").splitlines(),
                fromfile=name if old is not None else "/dev/null", tofile=name, lineterm=""))
    result = {"mode": mode, "files": files, "versions": work.versions()}
    if diff:
        result["diff"] = "\n".join(diff)
    if mode == "write":
        work.publish()
        result["versions"].update({str(work.scope / path): digest(data)
                                   for path, data in work.planned.items()})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for name, help_text in (("check", "只读检查"), ("preview", "预览差异（默认）"), ("write", "写入并复核")):
        group.add_argument("--" + name, action="store_const", const=name, dest="mode", help=help_text)
    parser.set_defaults(mode="preview")
    parser.add_argument("--json", action="store_true", help="输出文件状态和版本信息")
    args = parser.parse_args()
    try:
        raw = "" if sys.stdin.isatty() else sys.stdin.read()
        record = json.loads(raw) if raw.strip() else {}
        if not isinstance(record, dict):
            raise ValueError("输入须为 JSON 对象")
        result = report(plan(record), args.mode)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        labels = {"unchanged": "已核对", "create": "新建", "update": "更新"}
        for path, state in result["files"].items():
            prefix = "" if state == "unchanged" else "已" if args.mode == "write" else "待"
            print(prefix + labels[state] + "　" + path)
        if "diff" in result:
            print(result["diff"])
    return int(args.mode == "check" and any(s != "unchanged" for s in result["files"].values()))


if __name__ == "__main__":
    sys.exit(main())
