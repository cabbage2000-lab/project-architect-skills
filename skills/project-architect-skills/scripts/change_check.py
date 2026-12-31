"""列出本次改动质检的取证范围。默认检查未提交改动，可指定两个提交比较。"""

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from git_evidence import git
from sensitive_paths import protect_config


# Number of fields before the path in Git porcelain v2 records.
STATUS_PREFIX = {"1": 8, "2": 9, "u": 10}
DIFF_OPTIONS = ("--find-renames", "--no-ext-diff", "--no-textconv", "--ignore-submodules=none")


def worktree_scope(*, review=False, staged=False):
    untracked = "no" if staged else "all"
    raw = git("-c", "core.fsmonitor=false", "status", "--porcelain=v2", "-z", "--branch",
              "--no-ahead-behind", "--untracked-files=" + untracked, "--find-renames", "--ignore-submodules=none")
    fields = iter(os.fsdecode(raw).split("\0"))
    changes = []
    head = None
    branch = None
    for field in fields:
        if field.startswith("# branch.oid "):
            oid = field.split()[-1]
            head = None if oid == "(initial)" else oid
        if field.startswith("# branch.head "):
            branch = field[len("# branch.head "):]
            if staged:
                break
        if not field or field.startswith("# "):
            continue
        kind = field[0]
        if kind == "?":
            changes.append({"status": "??", "path": field[2:]})
            continue
        # Porcelain v2 ordinary, rename/copy and unmerged records have
        # different fixed prefixes. The remaining path may itself contain spaces.
        if kind not in STATUS_PREFIX:
            raise ValueError(f"未知的 Git 状态记录 {kind!r}")
        parts = field.split(" ", STATUS_PREFIX[kind])
        change = {"status": parts[1], "path": parts[-1]}
        if kind == "2":
            change["old_path"] = next(fields)
        if kind == "u":
            change["conflict"] = True
        if parts[2].startswith("S"):
            change["submodule"] = parts[2]
        changes.append(change)
    scope = {"mode": "staged" if staged else "worktree", "head": head,
             "changes": diff_changes("--cached") if staged else changes}
    if review:
        scope["branch"] = branch
    return scope


def revision(name):
    try:
        oid = git("rev-parse", "--verify", "--end-of-options", name + "^{commit}").strip().decode("ascii")
    except ValueError as error:
        raise ValueError(f"无法解析本地提交 {name!r}：{error}") from error
    if not re.fullmatch("[0-9a-f]+", oid):
        raise ValueError(f"需要单个提交作为端点：{name!r}")
    return oid


def diff_changes(*endpoints):
    raw = git("diff", "--name-status", "-z", *DIFF_OPTIONS, *endpoints, "--")
    fields = iter(os.fsdecode(raw).split("\0"))
    changes = []
    for status in fields:
        if not status:
            continue
        path = next(fields)
        change = {"status": status, "path": path}
        if status.startswith(("R", "C")):
            change.update(old_path=path, path=next(fields))
        if status == "U":
            change["conflict"] = True
        changes.append(change)
    return changes


def range_scope(spec, *, review=False):
    separator = "..." if "..." in spec else ".."
    left, found, right = spec.partition(separator)
    if not found or not left or not right or ".." in right:
        raise ValueError("请用 A..B 指定两个端点，或用 A...B 从共同祖先检查到 B")
    left_oid, target = revision(left), revision(right)
    base = left_oid
    if separator == "...":
        try:
            bases = git("merge-base", "--all", base, target).decode("ascii").splitlines()
        except ValueError as error:
            raise ValueError(f"无法取得 {left!r} 和 {right!r} 的共同祖先：{error}") from error
        if len(bases) != 1:
            raise ValueError("无法确定唯一共同祖先，请用 A..B 明确指定比较端点")
        base = bases[0]
    scope = {"mode": "range", "range": spec, "base": base, "target": target, "changes": diff_changes(base, target)}
    if review:
        scope["left"] = left_oid
        if right == "HEAD":
            scope["branch"] = os.fsdecode(git("rev-parse", "--symbolic-full-name", "HEAD").strip())
    return scope


def file_version(name):
    path = Path(name)
    # A deleted directory can be replaced by a symlink to an unrelated tree.
    if any(parent.is_symlink() for parent in path.parents):
        return None
    try:
        mode = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return None
    if stat.S_ISLNK(mode):
        return [mode, os.readlink(path)]
    if not stat.S_ISREG(mode):
        return [mode, None]
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(131072), b""):
            digest.update(block)
    return [mode, digest.hexdigest()]


def collect_scope(spec=None, *, staged=False, review=False, sensitive=None, sanitized=None):
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("请在目标 Git 仓库根目录运行")
    if spec is not None:
        scope = range_scope(spec, review=review)
    else:
        scope = worktree_scope(review=review, staged=staged)
    if review:
        protected = protect_config(scope, sensitive or [], sanitized or [])
        common = Path(os.fsdecode(git("rev-parse", "--git-common-dir").rstrip(b"\n"))).resolve()
        scope["repository"] = hashlib.sha256(os.fsencode(common)).hexdigest()
        digest = hashlib.sha256(json.dumps(scope, sort_keys=True).encode())
        if spec is None:
            # The index can change while paths and XY status stay identical.
            digest.update(git("ls-files", "--stage", "-z"))
            if not staged:
                for change in scope["changes"]:
                    if change["path"] in protected:
                        continue
                    digest.update(json.dumps(file_version(change["path"])).encode())
        scope["version"] = digest.hexdigest()
    return scope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--range", metavar="A..B", help="比较两个本地提交，A...B 表示从共同祖先到 B")
    group.add_argument("--staged", action="store_true", help="只检查暂存区相对 HEAD 的改动")
    parser.add_argument("--review", action="store_true", help="附带本地代码审查所需的版本标识")
    parser.add_argument("--sensitive", action="append", metavar="PATH", help="另列不读内容的配置路径，可重复")
    parser.add_argument("--sanitized-example", action="append", metavar="PATH", help="已确认脱敏的配置示例，可重复")
    args = parser.parse_args()
    if (args.sensitive or args.sanitized_example) and not args.review:
        parser.error("配置路径选项需与 --review 一起使用")
    try:
        scope = collect_scope(args.range, staged=args.staged, review=args.review,
                              sensitive=args.sensitive, sanitized=args.sanitized_example)
    except (OSError, ValueError) as error:
        parser.exit(1, f"无法取得改动范围：{error}\n")
    print(json.dumps(scope, indent=2))


if __name__ == "__main__":
    main()
