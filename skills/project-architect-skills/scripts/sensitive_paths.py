"""仅凭路径识别常见凭据文件，项目特有名称由调用方在读取前补充。"""

import re
from pathlib import Path


PRIVATE_NAMES = {".netrc", ".npmrc", ".pypirc", ".pgpass", ".git-credentials", ".envrc",
                 "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", "credentials", "secrets",
                 "credentials.md", "secrets.md", "auth.json"}
PRIVATE_SUFFIXES = (".key", ".pem", ".p12", ".pfx", ".jks", ".keystore")
EXAMPLE = re.compile(r"\.(?:example|sample|template)(?=\.(?:json|ya?ml|toml|ini|conf|properties|xml|txt)$|$)", re.I)
CREDENTIAL_FILE = re.compile(
    r"(?:^|[-_.])(?:secrets?|credentials?|service[-_]?account|private[-_]?key|api[-_]?keys?)"
    r"(?:[-_.].*)?\.(?:json|ya?ml|toml|ini|conf|properties|xml|txt)$")


def sensitive_config(path):
    path = Path(path)
    # 仅凭示例后缀无法判定已脱敏，先按去掉该后缀的原文件名识别。
    name = EXAMPLE.sub("", path.name.casefold())
    return (name in PRIVATE_NAMES or name.endswith(PRIVATE_SUFFIXES)
            or name.endswith(".env") or ".env." in name
            or (path.parent.name.casefold(), name) in {(".docker", "config.json"), (".kube", "config")}
            or CREDENTIAL_FILE.search(name) is not None)


def protect_config(scope, sensitive, sanitized):
    """先确定不可读路径，再对剩余工作区文件取版本。改名同时核对新旧路径。"""
    paths = {row["path"] for row in scope["changes"]}
    for options in (sensitive, sanitized):
        if not isinstance(options, list) or any(not isinstance(p, str) or p not in paths for p in options):
            raise ValueError("敏感配置与脱敏示例须使用本轮清单中的 path")
    protected = set(sensitive)
    examples = set(sanitized)
    for path in examples:
        if not EXAMPLE.search(Path(path).name):
            raise ValueError("只允许指定已确认脱敏的示例文件")
    for row in scope["changes"]:
        path = row["path"]
        was_sensitive = "old_path" in row and sensitive_config(row["old_path"])
        if was_sensitive or (sensitive_config(path) and path not in examples):
            protected.add(path)
    if protected & examples:
        raise ValueError("敏感配置或其改名目标不能同时声明为脱敏示例")
    if protected:
        scope["sensitive"] = sorted(protected)
    if examples:
        scope["sanitized_examples"] = sorted(examples)
    return protected
