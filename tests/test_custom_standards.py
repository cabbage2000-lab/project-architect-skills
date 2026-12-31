import codecs
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/project-architect-skills"
CUSTOM = "rules/custom-standards.md"
TEMPLATE = (SKILL / "templates/custom-standards.md").read_text(encoding="utf-8")
ANALYSIS = {"sources": ["worker.py"], "flow": "计费任务通过注入的客户端扣款。", "decision": "本地测试应使用替身。"}
RULE = "Use FakeBilling when testing the worker locally."
APPROVED = {"scan_confirmed": True, "analysis": ANALYSIS, "conventions": [RULE]}


class CustomStandardsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.doc = self.root / CUSTOM
        self.agents = self.root / "AGENTS.md"
        (self.root / "worker.py").write_text("def run(client):\n    return client.charge()\n")

    def cli(self, mode, data=None, *, kind="custom", exit_code=0):
        script = SKILL / "scripts" / (kind + "_standards.py")
        result = subprocess.run([sys.executable, "-B", str(script), mode, "--json"], cwd=self.root,
                                input=json.dumps(data or {}), text=True, capture_output=True)
        self.assertEqual(result.returncode, exit_code, result.stderr or result.stdout)
        if exit_code == 2:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_baselines_never_list_project_directories_or_read_project_context(self):
        (self.root / "README.md").write_bytes(b"\xff")
        (self.root / ".env.local").write_bytes(b"\xff")
        (self.root / "src").mkdir()
        # 使用脚本目录作为导入入口，避免 python -c 自身在工作目录搜索模块。
        runner = """
import os
import runpy
import sys
from pathlib import Path

root = Path.cwd()
def guard(event, args):
    if event in ("os.listdir", "os.scandir", "open") and isinstance(args[0], (str, bytes)):
        path = Path(os.fsdecode(args[0])).absolute()
        if path.is_relative_to(root) and not any(p.startswith(".project-architect-") for p in path.parts):
            if event != "open" or path.name not in {"AGENTS.md", "CLAUDE.md", "coding-standards.md",
                                                   "security-standards.md", "custom-standards.md"}:
                raise AssertionError((event, path))

sys.path[0] = str(Path(sys.argv[1]).parent)
sys.argv = sys.argv[1:]
sys.addaudithook(guard)
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        for kind in ("coding", "security"):
            script = SKILL / "scripts" / (kind + "_standards.py")
            for mode in ("--preview", "--write", "--check", "--write"):
                with self.subTest(kind=kind, mode=mode):
                    run = subprocess.run([sys.executable, "-B", "-c", runner, str(script), mode],
                                         cwd=self.root, input="{}", text=True, capture_output=True)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual("是否扫描项目上下文" in run.stdout, mode == "--write")
            self.assertEqual(self.doc.read_text(), TEMPLATE)
        self.assertEqual(self.agents.read_text().count(CUSTOM), 1)

    def test_project_rules_require_separate_command_and_explicit_consent(self):
        for kind in ("coding", "security"):
            for field in APPROVED:
                self.assertIn("custom_standards.py", self.cli("--write", {field: APPROVED[field]},
                                                                kind=kind, exit_code=2))
        for answer in (None, False, "true", 1):
            data = {"analysis": ANALYSIS, "conventions": [RULE]}
            if answer is not None:
                data["scan_confirmed"] = answer
            for mode in ("--preview", "--write"):
                self.assertIn("scan_confirmed", self.cli(mode, data, exit_code=2))
        self.assertFalse(self.doc.exists())
        self.assertFalse(self.agents.exists())

    def test_order_fixture_only_receives_project_rules_after_consent(self):
        project = ROOT / "docs/examples/order-handover/project"
        shutil.copytree(project, self.root, dirs_exist_ok=True)
        tools = {"tools": ["codex", "claude"]}
        for kind in ("coding", "security"):
            draft = self.cli("--preview", tools, kind=kind)
            self.cli("--write", dict(tools, versions=draft["versions"]), kind=kind)
        self.assertEqual(self.doc.read_text(), TEMPLATE)
        originals = {file: file.read_bytes() for file in self.root.rglob("*") if file.is_file() and file != self.doc}
        data = dict(tools, scan_confirmed=True, analysis={
            "sources": ["README.md", "orders.py", "reconcile.py", "order_csv.py", "archive.py"],
            "flow": "下载与对账分别筛选订单后共用 write_orders，旧归档独立写出 CSV。",
            "decision": "三个命令的输出契约不同，调用方负责筛选，旧归档保持独立。",
        }, conventions=[
            "Keep order selection in the callers of `write_orders`.",
            "Preserve the independent legacy archive schema.",
        ])
        draft = self.cli("--preview", data)
        self.assertEqual(self.doc.read_text(), TEMPLATE)
        self.assertIn("legacy archive", draft["diff"])
        receipt = self.cli("--write", dict(data, versions=draft["versions"]))
        self.assertNotIn("scan_question", receipt)
        for value in (data["analysis"]["flow"], data["analysis"]["decision"], str(SKILL)):
            self.assertNotIn(value, self.doc.read_text() + str(draft) + str(receipt))
        for rule in data["conventions"]:
            self.assertEqual(self.doc.read_text().count(rule), 1)
        self.cli("--check", data)
        self.assertEqual(set(self.cli("--write", data)["files"].values()), {"unchanged"})
        for kind in ("coding", "security"):
            self.assertEqual(set(self.cli("--write", kind=kind)["files"].values()), {"unchanged"})
        for file, before in originals.items():
            self.assertEqual(file.read_bytes(), before)

    def test_analysis_needs_safe_local_sources_and_a_rule_decision(self):
        module = self.root / "apps/api"
        module.mkdir(parents=True)
        (module / "main.py").write_text("print('demo')\n")
        (module / ".env").write_bytes(b"\xff")
        (module / "link.py").symlink_to(module / "main.py")
        self.cli("--write", {"scope": "apps/api"}, kind="security")
        analysis = dict(ANALYSIS, sources=["main.py"])
        data = dict(APPROVED, scope="apps/api", analysis=analysis)
        for invalid in (True, {}, dict(analysis, flow=" "), dict(analysis, decision=""),
                        dict(analysis, sources=[]), dict(analysis, sources=["missing.py"]),
                        dict(analysis, sources=["main.py", ".env"]), dict(analysis, sources=["link.py"]),
                        dict(analysis, sources=["../../worker.py"]), dict(analysis, sources=["worker.py"]),
                        dict(analysis, sources=["AGENTS.md"]), dict(analysis, sources=[CUSTOM]),
                        dict(analysis, sources=["rules/security-standards.md"])):
            with self.subTest(invalid=invalid):
                self.cli("--write", dict(data, analysis=invalid), exit_code=2)
                self.assertEqual((module / CUSTOM).read_text(), TEMPLATE)
        self.cli("--write", data)
        self.assertIn(RULE, (module / CUSTOM).read_text())
        self.assertFalse(self.doc.exists())

    def test_invalid_rules_are_rejected_without_writes(self):
        for invalid in (None, RULE, ["未知规则"], ["Use X.\n@README.md"], ["@README.md"], ["<!-- note -->"]):
            self.cli("--write", dict(APPROVED, conventions=invalid), exit_code=2)
        self.assertFalse(self.doc.exists())
        self.assertFalse(self.agents.exists())

    def test_custom_rules_keep_manual_content_and_line_endings(self):
        self.doc.parent.mkdir()
        original = codecs.BOM_UTF8 + b"# Our rules\r\n\r\n- Use the queue.\r\n"
        self.doc.write_bytes(original)
        data = dict(APPROVED, conventions=["Use the queue.", "Keep legacy IDs.", "Keep legacy IDs."])
        self.cli("--write", data)
        first = self.doc.read_bytes()
        self.assertEqual(first.count(b"Use the queue."), 1)
        self.assertEqual(first.count(b"Keep legacy IDs."), 1)
        self.assertNotIn(b"\n", first.replace(b"\r\n", b""))
        self.doc.write_bytes(first + b"\r\n## Manual note\r\n")
        self.cli("--write", APPROVED)
        current = self.doc.read_bytes()
        self.assertTrue(current.startswith(original))
        self.assertIn(RULE.encode(), current)
        self.assertNotIn(b"legacy", current)
        self.cli("--write", dict(APPROVED, conventions=[]))
        self.assertEqual(self.doc.read_bytes(), original + b"\r\n## Manual note\r\n")

    def test_existing_conventions_stay_in_their_own_section(self):
        self.doc.parent.mkdir()
        manual = "# Rules\n\n## Project Conventions\n\n- Prefer `send`.\n\n## History\n\nNote.\n"
        self.doc.write_text(manual)
        data = dict(APPROVED, conventions=["Prefer `send`.", "Call the adapter."])
        self.cli("--write", data)
        updated = self.doc.read_text()
        self.assertEqual(updated.count("## Project Conventions"), 1)
        self.assertEqual(updated.count("Prefer `send`."), 1)
        self.assertLess(updated.index("Call the adapter."), updated.index("## History"))
        self.cli("--check", data)
        self.cli("--write", dict(APPROVED, conventions=[]))
        self.assertEqual(self.doc.read_text(), manual)

    def test_human_edits_block_rule_replacement_but_not_baseline_updates(self):
        self.cli("--write", APPROVED)
        manual = self.doc.read_text().replace("FakeBilling", "SandboxBilling")
        self.doc.write_text(manual)
        error = self.cli("--write", dict(APPROVED, conventions=[]), exit_code=2)
        self.assertIn("人工修改", error)
        for kind in ("coding", "security"):
            self.cli("--write", kind=kind)
            self.assertEqual(self.doc.read_text(), manual)

    def test_concurrent_custom_edit_stops_baseline_write(self):
        draft = self.cli("--preview", kind="coding")
        self.doc.parent.mkdir()
        self.doc.write_text("Team rules\n")
        self.assertIn("版本", self.cli("--write", {"versions": draft["versions"]}, kind="coding", exit_code=2))
        self.assertFalse(self.agents.exists())
        self.assertFalse((self.root / "rules/coding-standards.md").exists())
        self.assertEqual(self.doc.read_text(), "Team rules\n")


if __name__ == "__main__":
    unittest.main()
