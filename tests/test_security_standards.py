import codecs
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "skills/project-architect-skills"
TEMPLATE = (SKILL / "templates/security-standards.md").read_text(encoding="utf-8")
API_SECTION = TEMPLATE[TEMPLATE.index("## API Security\n"):]
DOCUMENT = "rules/security-standards.md"
CODING = "rules/coding-standards.md"
LINK = "Before inspecting or changing the project, read and follow the [Security Standards](" + DOCUMENT + ")."
CUSTOM = "rules/custom-standards.md"
CUSTOM_LINK = "Follow the [Custom Standards](rules/custom-standards.md)."
DUAL = {"tools": ["codex", "claude"]}


class SecurityStandardsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.doc = self.root / DOCUMENT
        self.agents = self.root / "AGENTS.md"
        self.claude = self.root / "CLAUDE.md"

    def cli(self, mode, data=None, *, kind="security", exit_code=0):
        script = SKILL / "scripts" / (kind + "_standards.py")
        run = subprocess.run([sys.executable, "-B", str(script), mode, "--json"], cwd=self.root,
                             text=True, input=json.dumps(data or {}), capture_output=True)
        self.assertEqual(run.returncode, exit_code, run.stderr or run.stdout)
        if exit_code == 2:
            self.assertEqual(run.stdout, "")
            self.assertTrue(run.stderr)
            self.assertNotIn("Traceback", run.stderr)
            return run.stderr
        self.assertEqual(run.stderr, "")
        return json.loads(run.stdout)

    def test_new_project_previews_checks_writes_and_repeats(self):
        self.cli("--check", DUAL, exit_code=1)
        draft = self.cli("--preview", DUAL)
        self.assertIn("+" + LINK, draft["diff"])
        self.assertEqual(list(self.root.iterdir()), [])
        result = self.cli("--write", dict(DUAL, versions=draft["versions"]))
        self.assertEqual(result["files"], {DOCUMENT: "create", CUSTOM: "create",
                                           "AGENTS.md": "create", "CLAUDE.md": "create"})
        self.assertIn("是否扫描项目上下文", result["scan_question"])
        self.assertNotIn("scan_question", draft)
        self.assertEqual((self.root / CUSTOM).read_text(), "# Custom Standards\n")
        self.assertEqual(self.agents.read_text(), f"{LINK}\n{CUSTOM_LINK}\n")
        self.assertEqual(self.claude.read_text(), "@AGENTS.md\n")
        self.assertEqual(self.doc.read_text(), TEMPLATE)
        configuration = TEMPLATE.removesuffix(API_SECTION)
        for text in ("may contain secrets", "through tools", "ordinary configuration",
                     "examples verified to be free of secrets", "Skip files when unsure",
                     "Never request or retrieve real credentials", "placeholders",
                     "Never record or disclose secrets", "only their type and location"):
            self.assertIn(text, configuration)
        self.assertEqual(configuration.count("\n- "), 4)
        for text in ("Return only the fields", "authorized for the caller", "URLs, logs, and error messages",
                     "Mask personal data", "sensitive data in transit", "Require authentication",
                     "explicitly allows anonymous access", "permissions, resource ownership, and tenant boundaries",
                     "on the server", "Verify request signatures", "where required by the API contract",
                     "third-party callbacks", "Reject missing or invalid signatures before running business logic"):
            self.assertIn(text, API_SECTION)
        self.assertEqual(API_SECTION.count("\n- "), 6)
        self.assertNotIn(".env", TEMPLATE)
        self.assertFalse((self.root / CODING).exists())
        self.cli("--check")
        self.assertEqual(set(self.cli("--write", DUAL)["files"].values()), {"unchanged"})

    def test_independent_claude_and_codex_entries_keep_both_standards_separate(self):
        self.agents.write_text("## 安全规范\n\nTeam instructions\n")
        self.claude.write_text("Claude instructions\n")
        self.cli("--write", kind="coding")
        custom = self.root / CUSTOM
        custom.write_text("# Custom Standards\n\n- Keep the export format stable.\n")
        original = (self.root / CODING).read_bytes()
        entry = self.agents.read_text()
        claude = self.claude.read_text()
        self.cli("--write")
        self.assertEqual(self.agents.read_text(), entry.replace("Team", LINK + "\nTeam"))
        self.assertEqual(self.claude.read_text(), claude + "@" + DOCUMENT + "\n")
        self.assertEqual((self.root / CODING).read_bytes(), original)
        self.assertNotIn("export format", self.doc.read_text())
        security = self.doc.read_bytes()
        self.cli("--write", kind="coding")
        self.assertEqual(custom.read_text(), "# Custom Standards\n\n- Keep the export format stable.\n")
        self.assertEqual(self.agents.read_text().count(CUSTOM_LINK), 1)
        self.assertEqual(self.claude.read_text().count("@" + CUSTOM), 1)
        self.assertEqual(self.doc.read_bytes(), security)
        for kind in ("coding", "security"):
            self.cli("--check", kind=kind)
        self.assertEqual(self.agents.read_text().count(LINK), 1)
        self.assertEqual(self.claude.read_text().count("@" + DOCUMENT), 1)

    def test_module_scope_and_hidden_claude_with_security_first(self):
        module = self.root / "apps/api"
        hidden = module / ".claude/CLAUDE.md"
        hidden.parent.mkdir(parents=True)
        hidden.write_text("Team\n")
        data = {"scope": "apps/api"}
        self.cli("--write", data)
        self.cli("--write", data, kind="coding")
        self.assertEqual(hidden.read_text(), f"Team\n@../{DOCUMENT}\n@../{CUSTOM}\n@../{CODING}\n")
        self.assertEqual((module / DOCUMENT).read_text(), TEMPLATE)
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.doc.exists())
        self.cli("--check", data)

    def test_existing_docs_standards_are_reused_without_creating_duplicates(self):
        (self.root / "docs").mkdir()
        self.claude.write_text("Team notes\n")
        self.agents.write_text("Team notes\n")
        custom = self.root / "docs/custom-standards.md"
        custom.write_text("# Custom Standards\n\n- Keep test data local.\n")
        for kind in ("coding", "security"):
            with self.subTest(kind=kind):
                filename = f"{kind}-standards.md"
                legacy = self.root / "docs" / filename
                original = (SKILL / "templates" / filename).read_text() + "\n- Keep the team rule.\n"
                legacy.write_text(original)
                result = self.cli("--write", kind=kind)
                self.assertEqual(result["files"][f"docs/{filename}"], "unchanged")
                self.assertIn(f"](docs/{filename})", self.agents.read_text())
                self.assertIn(f"@docs/{filename}\n", self.claude.read_text())
                self.assertEqual(legacy.read_text(), original)
                self.assertIn("Keep test data local.", custom.read_text())
                self.assertEqual(self.agents.read_text().count("docs/custom-standards.md"), 1)
                self.cli("--check", kind=kind)
        self.assertFalse((self.root / "rules").exists())

    def test_missing_docs_targets_are_repaired_in_rules(self):
        self.agents.write_text("[编码规范](docs/coding-standards.md)\n[安全规范](docs/security-standards.md)\n")
        self.claude.write_text("@docs/coding-standards.md\n@docs/security-standards.md\n")
        for kind in ("coding", "security"):
            self.cli("--write", kind=kind)
            self.cli("--check", kind=kind)
        self.assertEqual(self.agents.read_text(), f"[编码规范]({CODING})\n[安全规范]({DOCUMENT})\n{CUSTOM_LINK}\n")
        self.assertEqual(self.claude.read_text(), f"@{CODING}\n@{DOCUMENT}\n@{CUSTOM}\n")
        self.assertFalse((self.root / "docs").exists())

    def test_upgrade_adds_api_security_once_and_preserves_team_rules(self):
        self.cli("--write")
        team = "\n## Team notes\n\n- Keep fixtures local.\n"
        before = TEMPLATE.removesuffix("\n" + API_SECTION) + team
        expected = before + "\n" + API_SECTION
        self.doc.write_text(before)
        self.cli("--check", exit_code=1)
        draft = self.cli("--preview")
        self.assertIn("+## API Security", draft["diff"])
        self.assertEqual(self.doc.read_text(), before)
        self.cli("--write", {"versions": draft["versions"]})
        self.assertEqual(self.doc.read_text(), expected)
        self.cli("--check")
        self.assertEqual(self.cli("--write")["files"][DOCUMENT], "unchanged")
        self.doc.write_text(expected.replace("## API Security\n\n", ""))
        self.cli("--write")
        self.assertEqual(self.doc.read_text(), expected)

    def test_upgrade_shortens_only_unedited_rules_in_the_security_section(self):
        self.cli("--write")
        current = self.doc.read_text()
        first = next(line for line in TEMPLATE.splitlines() if line.startswith("- "))
        old = ("- Never open, search, or load configuration files that may contain secrets, including .env, "
               ".env.local, and production credential files. Exclude them from bulk searches, diffs, history, "
               "and tool inputs.")
        manual = f"- Use synthetic fixtures.\n{old} <!-- Team note -->\n\n```md\n{old}\n```\n"
        expected = current.replace(first, first + "\n" + manual) + f"\n## Notes\n\n{old}\n"
        before = expected.replace(first, old, 1)
        self.doc.write_text(before)
        self.cli("--check", exit_code=1)
        draft = self.cli("--preview")
        self.assertIn("-" + old, draft["diff"])
        self.assertIn("+" + first, draft["diff"])
        self.assertEqual(self.doc.read_text(), before)
        self.cli("--write", {"versions": draft["versions"]})
        self.assertEqual(self.doc.read_text(), expected)
        self.cli("--check")
        self.doc.write_text(expected.replace(first, old + "\n" + first, 1))
        self.cli("--write")
        self.assertEqual(self.doc.read_text(), expected)
        self.cli("--check")

    def test_missing_rules_and_heading_are_restored_without_changing_team_notes(self):
        self.cli("--write")
        current = self.doc.read_text()
        note = "\n## Team notes\n\n- Keep fixtures local.\n"
        for line in TEMPLATE.splitlines():
            if not line.startswith(("- ", "## ")):
                continue
            with self.subTest(line=line):
                before = current.replace(line + ("\n\n" if line.startswith("#") else "\n"), "") + note
                self.doc.write_text(before)
                self.cli("--check", exit_code=1)
                preview = self.cli("--preview")
                self.assertIn("+" + line, preview["diff"])
                self.assertEqual(self.doc.read_text(), before)
                self.cli("--write", {"versions": preview["versions"]})
                self.assertEqual(self.doc.read_text(), current + note)
                self.cli("--check")

    def test_reuses_manual_security_document_and_preserves_line_endings(self):
        rules = self.root / "policy guide.md"
        original = codecs.BOM_UTF8 + b"# Team policy\r\n\r\n- Keep test data local.\r\n"
        rules.write_bytes(original)
        entry = "[安全规范](policy%20guide.md)\n"
        self.agents.write_text(entry)
        self.claude.write_text("@AGENTS.md\n")
        self.cli("--write")
        self.assertTrue(rules.read_bytes().startswith(original))
        self.assertNotIn(b"\n", rules.read_bytes().replace(b"\r\n", b""))
        self.assertIn("Never open", rules.read_text())
        self.assertFalse(self.doc.exists())
        self.assertEqual(self.agents.read_text(), entry + CUSTOM_LINK + "\n")
        self.cli("--check")

    def test_stale_preview_and_ambiguous_sections_do_not_change_anything(self):
        self.agents.write_text("Original\n")
        draft = self.cli("--preview")
        self.agents.write_text("New instructions\n")
        self.assertIn("版本", self.cli("--write", {"versions": draft["versions"]}, exit_code=2))
        self.assertFalse(self.doc.exists())
        self.doc.parent.mkdir()
        original = TEMPLATE + "\n## Configuration and Secrets\n"
        self.doc.write_text(original)
        self.assertIn("多个", self.cli("--write", exit_code=2))
        self.assertEqual(self.doc.read_text(), original)
        self.assertEqual(self.agents.read_text(), "New instructions\n")

    def test_indented_heading_is_reused_and_fenced_examples_do_not_count(self):
        self.doc.parent.mkdir()
        heading = "  ## Configuration and Secrets\n"
        example = "~~~md\n" + TEMPLATE + "~~~\n"
        self.doc.write_text("# Team policy\n\n" + heading + "\n" + example)
        self.cli("--check", exit_code=1)
        self.cli("--write")
        updated = self.doc.read_text()
        self.assertEqual(updated.count("## Configuration and Secrets"), 2)
        self.assertIn(heading + "\n- Never open", updated)
        self.assertTrue(updated.endswith(example + "\n" + API_SECTION))
        self.cli("--check")
        malformed = "# Manual\n\nKeep this.\n\n~~~md\n"
        self.doc.write_text(malformed)
        self.assertIn("无法定位", self.cli("--write", exit_code=2))
        self.assertEqual(self.doc.read_text(), malformed)

    def test_cross_links_and_shared_targets_are_rejected_before_writing(self):
        for kind, other in (("coding", DOCUMENT), ("security", CODING),
                            ("coding", CUSTOM), ("security", CUSTOM), ("custom", DOCUMENT), ("custom", CODING)):
            self.assertIn("独立", self.cli("--write", {"standards": other}, kind=kind, exit_code=2))
        shared = self.root / "team.md"
        shared.write_text("# Team rules\n")
        for entry in ("[Security Standards](rules/coding-standards.md)\n",
                      "[Coding Standards](team.md)\n[安全规范](team.md)\n"):
            self.agents.write_text(entry)
            for kind in ("coding", "security"):
                self.assertIn("独立", self.cli("--write", kind=kind, exit_code=2))
            self.assertEqual(self.agents.read_text(), entry)
            self.assertEqual(shared.read_text(), "# Team rules\n")
        self.assertFalse(self.doc.exists())
        self.assertFalse((self.root / CODING).exists())

    def test_unrelated_sensitive_files_are_never_loaded_as_rules_or_imports(self):
        for name in (".env", "credentials.json", ".env.local.md", "credentials.md"):
            (self.root / name).write_bytes(b"\xff")
        draft = self.cli("--preview")
        self.assertFalse(set(draft["versions"]) & {".env", "credentials.json", ".env.local.md", "credentials.md"})
        for name in (".env", "credentials.json", ".env.local.md", "credentials.md"):
            for kind in ("coding", "security"):
                error = self.cli("--write", {"standards": name}, kind=kind, exit_code=2)
                self.assertIn("Markdown", error)
        self.agents.write_text("[安全规范](.env)\n")
        self.assertIn("规范链接", self.cli("--write", exit_code=2))
        self.claude.write_text("@credentials.md\n")
        self.assertIn("非敏感", self.cli("--write", {"tools": ["claude"]}, exit_code=2))
        self.assertFalse(self.doc.exists())

    def test_cannot_omit_rules_or_redirect_to_a_guide_or_symlink(self):
        for data in ({"omit": []}, {"standards": "AGENTS.md"}, {"standards": "../other.md"},
                     {"conventions": ["Read rules.\n@other.md"]}):
            self.cli("--write", data, exit_code=2)
        self.doc.parent.mkdir()
        self.doc.symlink_to(self.root / ".env")
        self.assertIn("符号链接", self.cli("--write", exit_code=2))
        self.assertFalse(self.agents.exists())
