"""识别项目指引中实际使用的规范入口，只改引用所在的一行。"""

import os
import re
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit


DEFAULT = Path("docs/coding-standards.md")
AGENTS = Path("AGENTS.md")
OVERRIDE = Path("AGENTS.override.md")
CLAUDE = Path("CLAUDE.md")
HIDDEN = Path(".claude/CLAUDE.md")
GUIDES = (AGENTS, OVERRIDE, CLAUDE, HIDDEN)
INSTRUCTION = "Before coding or reviewing changes, read and follow the [Coding Standards]({})."
LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(<?([^>\n)]+?)>?\)")
IMPORT = re.compile(r"(?<!\S)@((?:\\ |[^\s`])+?\.md)(?=\s|$|[.,])", re.I)
SECTION = re.compile(
    r"^#{1,6}\s+(?:coding (?:standards|style|conventions)|development|contributing|"
    r"编码(?:规范|风格)|开发(?:规范|约定|指南)|代码(?:规范|风格))", re.I)


def visible_lines(text):
    """保留原行号和列位置，排除 Markdown 示例和注释。"""
    fence = None
    comment = False
    for index, line in enumerate(text.splitlines()):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        start = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if start and not comment:
            fence = start[1]
            continue
        if line.startswith(("    ", "\t")):
            continue
        line = re.sub(r"(`+).*?\1", lambda m: " " * len(m[0]), line)
        pos = 0
        while comment or "<!--" in line[pos:]:
            start = pos if comment else line.index("<!--", pos)
            end = line.find("-->", start)
            comment = end < 0
            pos = len(line) if comment else end + 3
            line = line[:start] + " " * (pos - start) + line[pos:]
            if comment:
                break
        if line.strip():
            yield index, line


def relative_file(source, value):
    """引用可以从 .claude/ 返回项目根，但不得越过所选范围。"""
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith(("~", "/")):
        return None
    name = unquote(parsed.path.replace("\\ ", " "))
    if "\\" in name or Path(name).is_absolute():
        return None
    path = Path(os.path.normpath(source.parent / name))
    if ".." in path.parts or ".git" in path.parts:
        return None
    return path


def looks_like_standard(path):
    return re.fullmatch(r"coding[-_ ]standards?\.md", path.name, re.I)


def imports(text, source):
    for _, line in visible_lines(text):
        for match in IMPORT.finditer(line):
            path = relative_file(source, match[1])
            if path is not None:
                yield path
            elif looks_like_standard(Path(match[1])):
                raise ValueError(f"{source} 的规范导入超出本轮范围")


def import_tree(read, source, parents=()):
    """沿 Claude Code 的本地 Markdown 导入检查共享入口和循环。"""
    if source in parents:
        raise ValueError("循环导入 " + " → ".join(map(str, (*parents, source))))
    if len(parents) > 4:
        raise ValueError(f"{source} 超出导入深度，请核对生效范围")
    yield source
    for path in imports(read(source) or "", source):
        yield from import_tree(read, path, (*parents, source))


def entrypoints(read, tools):
    if tools is not None and (not isinstance(tools, list) or not tools
                              or any(t not in ("codex", "claude") for t in tools)):
        raise ValueError("tools 需要包含 codex 或 claude 的数组")
    codex = AGENTS
    if (tools is None or "codex" in tools) and (read(OVERRIDE) or "").strip():
        codex = OVERRIDE
    claude = CLAUDE
    if (tools is None or "claude" in tools) and read(CLAUDE) is None and read(HIDDEN) is not None:
        claude = HIDDEN
    if tools is None:
        tools = []
        if read(codex) is not None:
            tools.append("codex")
        if read(claude) is not None:
            tools.append("claude")
        tools = tools or ["codex"]
    paths = []
    if "codex" in tools:
        paths.append(codex)
    if "claude" not in tools:
        return paths, None
    shared = [p for p in import_tree(read, claude) if p in (AGENTS, OVERRIDE)]
    if len(shared) > 1:
        raise ValueError(f"{claude} 中存在多重指引引用，请核对入口")
    if shared:
        paths.extend(shared)
    elif read(claude) is not None or AGENTS not in paths:
        paths.append(claude)
    return list(dict.fromkeys(paths)), claude


def references(text, source, selected):
    """返回目标、行号和路径的列区间。保留用户的链接文字和所在段落。"""
    for index, line in visible_lines(text):
        for match in LINK.finditer(line):
            target = relative_file(source, match[2])
            named = match[1].casefold() in ("coding standards", "编码规范", "代码规范")
            if named or (target and (target == selected or looks_like_standard(target))):
                if not target or target.suffix.lower() != ".md":
                    raise ValueError(f"{source} 规范链接超出范围或无法识别")
                yield target, index, match.span(2)
        if source in (CLAUDE, HIDDEN):
            for match in IMPORT.finditer(line):
                target = relative_file(source, match[1])
                if target and (target == selected or looks_like_standard(target)):
                    yield target, index, match.span(1)


def locate(read, paths, requested):
    selected = Path(requested) if requested else DEFAULT
    refs = {path: list(references(read(path) or "", path, selected)) for path in paths}
    linked = {target for items in refs.values() for target, _, _ in items
              if read(target) is not None}
    if not requested and not linked:
        candidates = (DEFAULT, Path("CODING_STANDARDS.md"), Path("docs/CODING_STANDARDS.md"),
                      Path("coding-standards.md"))
        linked.update(path for path in candidates if read(path) is not None)
    if len(linked) > 1 or (requested and linked and selected not in linked):
        raise ValueError("存在不同的有效规范，请核对 " + ", ".join(sorted(map(str, linked))))
    target = next(iter(linked), selected)
    if target.name.casefold() in {p.name.casefold() for p in GUIDES} or target.suffix.lower() != ".md":
        raise ValueError("规范须为独立的 Markdown 文件，不能循环引用指引")
    # 从命名链接确定自定义文件名后，再核对另一份指引中的直接导入。
    if target != selected:
        refs = {path: list(references(read(path) or "", path, target)) for path in paths}
    return target, refs


def add_reference(text, source, target, refs, newline):
    relative = Path(os.path.relpath(target, source.parent)).as_posix()
    link = quote(relative, safe="/-._~")
    native = relative.replace(" ", "\\ ")
    lines = text.splitlines(keepends=True)
    if refs:
        if len(refs) > 1:
            raise ValueError(f"{source} 存在重复规范引用，保留人工内容，请核对")
        current, index, (start, end) = refs[0]
        if current == target:
            return text
        original = lines[index]
        value = native if original[start - 1] == "@" else link
        lines[index] = original[:start] + value + original[end:]
        return "".join(lines)

    instruction = "@" + native if source in (CLAUDE, HIDDEN) else INSTRUCTION.format(link)
    position = len(lines)
    for index, line in visible_lines(text):
        if SECTION.match(line):
            position = index + 1
            while position < len(lines) and not lines[position].strip():
                position += 1
            break
    before = "".join(lines[:position])
    if before and not before.endswith(("\n", "\r")):
        before += newline
    return before + instruction + newline + "".join(lines[position:])
