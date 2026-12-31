"""通用规范与项目规范共用的文档维护、预览和写入校验。"""

import argparse
import codecs
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

from coding_references import (AGENTS, CUSTOM, GUIDES, add_reference, entrypoints, import_tree,
                               imports, locate, references, visible_lines)
from report_publication import publish_file
from sensitive_paths import sensitive_config


COMMON_FIELDS = {"scope", "tools", "standards", "versions"}
CUSTOM_TEMPLATE = Path(__file__).resolve().parents[1] / "templates/custom-standards.md"
SCAN_QUESTION = "是否扫描项目上下文，将项目特有的约定写入 custom-standards.md？"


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
    if path.suffix.casefold() != ".md" or sensitive_config(path):
        raise ValueError("仅读写非敏感的 Markdown 指引和规范")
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


def complete_section(text, heading, rules, newline, *, title=None, complete_multiline=None, legacy_rules=()):
    """在必备小节内补齐模板条目。传入总标题时允许在其后恢复缺失的小节。"""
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
    replacements = dict(zip(legacy_rules, rules.splitlines()))
    upgrades = []
    for i, line in visible:
        if i <= start:
            continue
        if re.match(r"^ {0,3}#{1,6}\s", line):
            break
        original = lines[i].rstrip("\r\n")
        if original in replacements:
            upgrades.append((i, original, replacements[original]))
        else:
            present[line.strip()] = i
    for i, old, rule in upgrades:
        if rule in present:
            lines[i] = ""
        else:
            lines[i] = lines[i].replace(old, rule)
            present[rule] = i
    for item in re.split(r"\n(?=- )", rules):
        if "\n" in item and complete_multiline:
            complete_multiline(item, present, lines, newline)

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


def custom_template(work, target, _record):
    existing = work.read(target)
    if existing is not None:
        return existing
    return CUSTOM_TEMPLATE.read_text(encoding="utf-8")


def stage_standard(work, paths, standard, build_body, record):
    requested = local_path(record["standards"]) if "standards" in record else None
    target, refs = locate(work.effective, paths, requested, standard)
    text = build_body(work, target, record)
    if standard != CUSTOM and not any(not line.startswith("#") for _, line in visible_lines(text)):
        raise ValueError(f"{target} 缺少规范正文，请核对已有内容")
    if any(path in (*GUIDES, target) for path in imports(text, target)):
        raise ValueError(f"{target} 存在循环导入")
    work.stage(target, text)
    for path in paths:
        result = add_reference(work.effective(path) or "", path, target, refs[path], work.newline(path), standard)
        effective = list(references(result, path, target, standard))
        if len(effective) != 1 or effective[0][0] != target:
            raise ValueError(f"{path} 规范引用无效")
        work.stage(path, result)
    return target


def plan(record, standard, build_body, extra_fields):
    unknown = set(record) - COMMON_FIELDS - set(extra_fields)
    if unknown:
        if unknown & {"conventions", "analysis", "scan_confirmed"}:
            raise ValueError("通用规范不接收项目规则或分析，用户同意扫描后请用 custom_standards.py")
        raise ValueError("未知字段 " + ", ".join(sorted(unknown)))
    work = Workspace(record.get("scope", "."))
    paths, claude = entrypoints(work.read, record.get("tools"))
    targets = [stage_standard(work, paths, standard, build_body, record)]
    if standard != CUSTOM:
        # 两类通用规范共享项目规范。只补文件和引用，不改写已有项目约定。
        targets.append(stage_standard(work, paths, CUSTOM, custom_template, {}))
        if targets[0] == targets[1]:
            raise ValueError("各类规范须使用独立文件")
    if claude:
        if claude not in paths and work.read(claude) is None:
            work.stage(claude, "@" + str(AGENTS) + "\n")
        chain = list(import_tree(work.effective, claude))
        if sum(chain.count(path) for path in paths) > 1 or any(chain.count(t) > 1 for t in targets):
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


def run_cli(description, standard, build_body, extra_fields=()):
    parser = argparse.ArgumentParser(description=description)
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
        work = plan(record, standard, build_body, extra_fields)
        result = report(work, args.mode)
        if args.mode == "write" and standard != CUSTOM:
            result["scan_question"] = SCAN_QUESTION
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
        if "scan_question" in result:
            print(result["scan_question"])
    return int(args.mode == "check" and any(s != "unchanged" for s in result["files"].values()))
