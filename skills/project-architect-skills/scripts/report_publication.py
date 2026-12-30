"""刷新报告时保留文件系统实际换出的版本，供并发修改时恢复。"""

import ctypes
import errno
import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


REPORT_PATH = Path("docs/project-architect-report.md")
HANDOFF_PATH = Path("docs/project-architect-handoff.md")
ROUND_MARKER = "<!-- project-architect-recheck-v1 "


def managed_report(body, skill_name="project-architect-skills"):
    digest = hashlib.sha256(body).hexdigest()
    return f"<!-- {skill_name} sha256={digest} -->\n\n".encode("ascii") + body


def managed_body(content):
    _, _, body = content.partition(b"\n\n")
    if content in (managed_report(body), managed_report(body, "code-architect-skills")):
        return body
    return None


def round_footer(state):
    data = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    # Keep arbitrary observed output on one inert Markdown comment line.
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("--", r"\u002d\u002d")
    return ROUND_MARKER + data + " -->"


def read_published(path):
    """Read the version, replay state and visible report from the same managed file."""
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        return None, None, None
    try:
        content = path.read_bytes()
        body = managed_body(content)
        if body is None:
            return None, None, None
        version = hashlib.sha256(content).hexdigest()
        visible, _, last = body.decode("utf-8").rstrip("\n").rpartition("\n")
        if last.startswith(ROUND_MARKER) and last.endswith(" -->"):
            return version, json.loads(last[len(ROUND_MARKER):-4]), visible.rstrip("\n")
        return version, None, body.decode("utf-8")
    except (OSError, ValueError):
        return None, None, None


def previous_report(root):
    return read_published(root / REPORT_PATH)[:2]


def replace_with_backup(source, target, backup):
    """发布 source 并返回同一次替换中取下的 target，两个路径在同一文件系统。"""
    if os.name == "nt":
        replace = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
        replace.argtypes = [ctypes.c_wchar_p] * 3 + [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
        if not replace(str(target), str(source), str(backup), 0, None, None):
            error = ctypes.WinError(ctypes.get_last_error())
            if backup.is_file() and not target.exists():
                try:
                    os.link(backup, target)
                except FileExistsError:
                    pass
            raise error
        return backup

    libc = ctypes.CDLL(None, use_errno=True)
    old, new = os.fsencode(source), os.fsencode(target)
    if sys.platform == "darwin" and hasattr(libc, "renamex_np"):
        # RENAME_SWAP exchanges both names in a single filesystem operation.
        result = libc.renamex_np(old, new, 2)
    elif sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        # AT_FDCWD, RENAME_EXCHANGE
        result = libc.renameat2(-100, old, -100, new, 2)
    else:
        raise OSError(errno.ENOTSUP, "文件系统缺少可保留原件的替换操作")
    if result != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(target))
    return source


def matches(path, content):
    return not path.is_symlink() and path.is_file() and path.read_bytes() == content


def refresh_managed(staged, target, before, content):
    previous = replace_with_backup(staged, target, staged.with_name("previous.md"))
    if matches(previous, before):
        previous.unlink()
        return True
    # A maintainer saved after the last read. Restore that exact file. If
    # another save overlaps the restoration, retain both versions.
    if not matches(target, content):
        raise OSError(f"报告再次变化，另一个版本保留在 {previous}")
    displaced = replace_with_backup(previous, target, staged.with_name("during-restore.md"))
    if not matches(displaced, content):
        raise OSError(f"已恢复先前的人工版本，复原时收到的版本保留在 {displaced}")
    displaced.unlink()
    return False


def publish_file(path, before, content):
    """仅当原文件仍与取证时一致时发布。before 为 None 时只允许新建。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(dir=path.parent, prefix=".project-architect-"))
    staged = directory / path.name
    try:
        staged.write_bytes(content)
        if before is None:
            os.link(staged, path)
            return True
        if not matches(path, before):
            return False
        staged.chmod(stat.S_IMODE(path.stat().st_mode))
        return refresh_managed(staged, path, before, content)
    finally:
        # An unexpected displaced file may be the only copy of a concurrent save.
        if matches(staged, content):
            staged.unlink()
        if any(directory.iterdir()):
            print(f"发布期间保留的文件位于 {directory}", file=sys.stderr)
        else:
            directory.rmdir()
