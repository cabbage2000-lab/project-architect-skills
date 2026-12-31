import codecs
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/project-architect-skills"
SCRIPT = SKILL / "scripts/coding_standards.py"
DOCUMENT = "rules/coding-standards.md"
LINK = "Before coding or reviewing changes, read and follow the [Coding Standards](rules/coding-standards.md)."
DUAL = {"tools": ["codex", "claude"]}
PRINCIPLES = """## Principles

- Follow SOLID, KISS, DRY, and YAGNI.
- Respect the existing architecture and coding style. Make only necessary changes.
- Once requirements and engineering constraints are met, prioritize:
  Readability > Testability > Simplicity > Deduplication > Performance optimization.
- Avoid overengineering, premature abstraction, and premature optimization."""
NAMING = "Use precise, domain-specific names."
LEGACY_NAMING = NAMING + " Comment on intent and non-obvious constraints."
TEMPLATE = (SKILL / "templates/coding-standards.md").read_text(encoding="utf-8")
COMMENTS = TEMPLATE[TEMPLATE.index("## Comments\n"):TEMPLATE.index("## Changes and Verification\n")].rstrip()


class CodingStandardsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.doc = self.root / DOCUMENT
        self.agents = self.root / "AGENTS.md"
        self.claude = self.root / "CLAUDE.md"

    def run_cli(self, *args, data=None, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args], cwd=self.root,
            input=json.dumps(data) if data is not None else "", text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, exit_code, result.stderr or result.stdout)
        if exit_code == 2:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def write(self, data=None):
        return json.loads(self.run_cli("--write", "--json", data=data))

    def test_new_project_preview_check_write_and_repeat(self):
        self.assertIn("待新建", self.run_cli("--check", exit_code=1))
        draft = json.loads(self.run_cli("--json"))
        self.assertIn("+" + LINK, draft["diff"])
        self.assertEqual(list(self.root.iterdir()), [])
        receipt = self.write({"versions": draft["versions"]})
        self.assertEqual(receipt["files"], {DOCUMENT: "create", "AGENTS.md": "create"})
        self.assertEqual(self.agents.read_text(), LINK + "\n")
        self.assertEqual(self.doc.read_bytes(), (SKILL / "templates/coding-standards.md").read_bytes())
        self.assertIn(PRINCIPLES, self.doc.read_text())
        self.assertIn(COMMENTS, self.doc.read_text())
        for requirement in ("same change", "public APIs and core business functions", "non-obvious business rules",
                            "verified facts", "Default to Chinese", "redundant comments", "review the diff"):
            self.assertIn(requirement, COMMENTS)
        self.assertNotIn(LEGACY_NAMING, self.doc.read_text())
        self.assertNotIn("Project Conventions", self.doc.read_text())
        previous = {p: p.stat().st_mtime_ns for p in (self.doc, self.agents)}
        self.assertEqual(set(self.write()["files"].values()), {"unchanged"})
        self.assertEqual(previous, {p: p.stat().st_mtime_ns for p in previous})
        self.run_cli("--check")

    def test_inserts_one_line_in_section_without_reformatting(self):
        original = codecs.BOM_UTF8 + "# Repo\r\n\r\n## 编码风格与命名\r\n\r\n约定\r\n## Next".encode()
        self.agents.write_bytes(original)
        self.agents.chmod(0o640)
        self.write()
        self.assertEqual(self.agents.read_bytes().replace((LINK + "\r\n").encode(), b""), original)
        self.assertIn((LINK + "\r\n约定").encode(), self.agents.read_bytes())
        self.assertEqual(stat.S_IMODE(self.agents.stat().st_mode), 0o640)

    def test_only_claude(self):
        self.write({"tools": ["claude"]})
        self.assertFalse(self.agents.exists())
        self.assertEqual(self.claude.read_text(), "@" + DOCUMENT + "\n")
        self.run_cli("--check")

    def test_two_new_tools_share_one_entry(self):
        self.write(DUAL)
        self.assertEqual(self.claude.read_text(), "@AGENTS.md\n")
        self.assertEqual(self.agents.read_text(), LINK + "\n")
        self.assertEqual(set(self.write(DUAL)["files"].values()), {"unchanged"})

    def test_independent_entries_and_effective_override(self):
        override = self.root / "AGENTS.override.md"
        override.write_text("Team overrides\n")
        self.agents.write_text("Keep this file")
        self.claude.write_text("Claude only")
        self.write()
        self.assertEqual(self.agents.read_text(), "Keep this file")
        self.assertEqual(override.read_text(), "Team overrides\n" + LINK + "\n")
        self.assertEqual(self.claude.read_text(), "Claude only\n@" + DOCUMENT + "\n")

    def test_hidden_claude_uses_import_relative_to_file(self):
        hidden = self.root / ".claude/CLAUDE.md"
        hidden.parent.mkdir()
        hidden.write_text("Team rules\n")
        self.write()
        self.assertTrue(hidden.read_text().endswith("@../rules/coding-standards.md\n"))
        self.assertFalse(self.claude.exists())
        self.run_cli("--check")

    def test_existing_shared_import_preserves_claude_instructions(self):
        original = "Shared instructions\n@./AGENTS.md\n\nLocal details\n"
        self.claude.write_text(original)
        self.write()
        self.assertEqual(self.claude.read_text(), original)
        self.assertEqual(self.agents.read_text(), LINK + "\n")

    def test_shared_import_through_an_intermediate_file_and_cycle(self):
        self.claude.write_text("@team.md\n")
        middle = self.root / "team.md"
        middle.write_text("@AGENTS.md\n")
        self.write(DUAL)
        self.assertEqual(self.claude.read_text(), "@team.md\n")
        self.assertEqual(self.agents.read_text(), LINK + "\n")
        self.agents.write_text("@team.md\n")
        self.assertIn("循环", self.run_cli("--write", exit_code=2))
        self.assertEqual(self.agents.read_text(), "@team.md\n")

    def test_examples_and_comments_are_not_live_references(self):
        original = "```md\n@AGENTS.md\n```\n`@rules/coding-standards.md`\n<!--\n@AGENTS.md\n-->\n"
        self.claude.write_text(original)
        self.write()
        self.assertEqual(self.claude.read_text(), original + "@" + DOCUMENT + "\n")
        self.assertFalse(self.agents.exists())

    def test_repairs_broken_reference_without_replacing_link_text(self):
        self.agents.write_text("See [Coding Standards](old.md) before editing.")
        self.claude.write_text("@old/coding-standards.md\n")
        self.write()
        self.assertEqual(self.agents.read_text(), "See [Coding Standards](rules/coding-standards.md) before editing.")
        self.assertEqual(self.claude.read_text(), "@" + DOCUMENT + "\n")

    def test_reuses_existing_manual_document_and_custom_link(self):
        rules = self.root / "team guide.md"
        rules.write_text("# House rules\n\n- Use the queue.\n")
        self.agents.write_text("[Coding Standards](team%20guide.md)\n")
        self.claude.write_text("Existing\n")
        self.write()
        self.assertEqual(self.agents.read_text(), "[Coding Standards](team%20guide.md)\n")
        self.assertEqual(self.claude.read_text(), "Existing\n@team\\ guide.md\n")
        self.assertFalse(self.doc.exists())
        self.assertEqual(rules.read_text(), "# House rules\n\n- Use the queue.\n")
        self.run_cli("--check")

    def test_conventions_are_updated_independently_of_handwritten_content(self):
        self.doc.parent.mkdir()
        original = b"# Our rules\r\n\r\n- Use the queue.\r\n"
        self.doc.write_bytes(original)
        data = {"conventions": ["Use the queue.", "Keep legacy IDs.", "Keep legacy IDs."]}
        self.write(data)
        first = self.doc.read_bytes()
        self.assertEqual(first.count(b"Use the queue."), 1)
        self.assertEqual(first.count(b"Keep legacy IDs."), 1)
        self.assertNotIn(b"\n", first.replace(b"\r\n", b""))
        self.assertIn("unchanged", self.write(data)["files"].values())
        self.doc.write_bytes(first + b"\r\n## Manual note\r\n")
        self.write({"conventions": ["Use the new adapter."]})
        current = self.doc.read_bytes()
        self.assertTrue(current.startswith(original))
        self.assertIn(b"Use the new adapter.", current)
        self.assertNotIn(b"legacy", current)
        self.write({"conventions": []})
        self.assertEqual(self.doc.read_bytes(), original + b"\r\n## Manual note\r\n")

    def test_human_edit_of_generated_rules_is_preserved(self):
        self.write({"conventions": ["Keep the API."]})
        manual = self.doc.read_text().replace("Keep the API.", "Keep the API stable.")
        self.doc.write_text(manual)
        error = self.run_cli("--write", data={"conventions": []}, exit_code=2)
        self.assertIn("人工修改", error)
        self.assertEqual(self.doc.read_text(), manual)

    def test_existing_conventions_stay_in_their_own_section(self):
        self.doc.parent.mkdir()
        manual = "# Rules\n\n## Project Conventions\n\n- Prefer `send`.\n\n## History\n\nNote.\n"
        self.doc.write_text(manual)
        data = {"conventions": ["Prefer `send`.", "Call the adapter."]}
        self.write(data)
        updated = self.doc.read_text()
        self.assertEqual(updated.count("## Project Conventions"), 1)
        self.assertEqual(updated.count("Prefer `send`."), 1)
        self.assertLess(updated.index("Call the adapter."), updated.index("## History"))
        self.run_cli("--check", data=data)
        self.write({"conventions": []})
        self.assertEqual(self.doc.read_text(), manual)

    def test_omit_covered_rules_and_scope_to_one_module(self):
        module = self.root / "apps/orders"
        module.mkdir(parents=True)
        self.agents.write_text("Project")
        rule = "Make contracts, error handling, and side effects explicit."
        omit = [line[2:] for section in (PRINCIPLES, COMMENTS) for line in section.splitlines()
                if line.startswith("- ")]
        data = {"scope": "apps/orders", "omit": omit + [rule, LEGACY_NAMING],
                "conventions": ["Use the CSV writer."]}
        self.write(data)
        self.assertEqual(self.agents.read_text(), "Project")
        self.assertFalse(self.doc.exists())
        body = (module / DOCUMENT).read_text()
        self.assertIn(PRINCIPLES, body)
        self.assertIn(COMMENTS, body)
        self.assertNotIn(NAMING, body)
        self.assertNotIn(rule, body)
        self.assertIn("Use the CSV writer.", body)
        self.assertEqual((module / "AGENTS.md").read_text(), LINK + "\n")
        self.run_cli("--check", data=data)

    def test_missing_principles_are_reported_and_restored_without_changing_project_rules(self):
        self.write({"conventions": ["Preserve manual edits on retries."]})
        expected = self.doc.read_text()
        original = expected.replace(PRINCIPLES + "\n\n", "")
        self.doc.write_text(original)
        self.agents.write_text("[编码规范](rules/coding-standards.md)\n")
        check = json.loads(self.run_cli("--check", "--json", exit_code=1))
        self.assertEqual(check["files"], {DOCUMENT: "update", "AGENTS.md": "unchanged"})
        draft = json.loads(self.run_cli("--preview", "--json"))
        self.assertIn("+## Principles", draft["diff"])
        self.assertEqual(self.doc.read_text(), original)
        self.write({"versions": draft["versions"]})
        self.assertEqual(self.doc.read_text(), expected)
        self.run_cli("--check")
        self.assertEqual(set(self.write()["files"].values()), {"unchanged"})

    def test_each_missing_principle_line_is_repaired_including_the_priority_order(self):
        self.write()
        expected = self.doc.read_text()
        for line in PRINCIPLES.splitlines()[2:]:
            with self.subTest(line=line):
                self.doc.write_text(expected.replace(line + "\n", ""))
                self.run_cli("--check", exit_code=1)
                self.write()
                self.assertEqual(self.doc.read_text(), expected)

    def test_priority_order_stays_with_its_introduction(self):
        self.write()
        expected = self.doc.read_text()
        lead, order = PRINCIPLES.splitlines()[4:6]
        note = "- Keep tenant boundaries. <!-- team rule -->"
        for before, after in (
            (lead + " " + order.strip(), lead + "\n" + order),
            (lead + "\n" + order.split(" > Deduplication")[0], lead + "\n" + order),
            (lead + "\n" + note, lead + "\n" + order + "\n" + note),
            (lead + "\n" + note + "\n" + order, lead + "\n" + order + "\n" + note),
        ):
            with self.subTest(before=before):
                self.doc.write_text(expected.replace(lead + "\n" + order, before))
                self.write()
                self.assertEqual(self.doc.read_text(), expected.replace(lead + "\n" + order, after))
                self.run_cli("--check")

    def test_ambiguous_principles_sections_are_not_overwritten(self):
        self.doc.parent.mkdir()
        original = "# Coding Standards\n\n## Principles\n\n- Custom.\n\n## Principles\n"
        self.doc.write_text(original)
        self.assertIn("多个", self.run_cli("--write", exit_code=2))
        self.assertEqual(self.doc.read_text(), original)
        self.assertFalse(self.agents.exists())

    def test_partial_principles_preserve_manual_notes_and_ignore_examples(self):
        self.doc.parent.mkdir()
        note = "- Keep tenant boundaries.\n"
        examples = f"## Examples\n\n```md\n{PRINCIPLES}\n{COMMENTS}\n```\n<!--\n{PRINCIPLES}\n{COMMENTS}\n-->\n"
        prefix = "# Coding Standards\n\n"
        partial = "\n".join(PRINCIPLES.splitlines()[:3])
        original = prefix + partial + "\n" + note + "\n" + examples
        self.doc.write_bytes(codecs.BOM_UTF8 + original.replace("\n", "\r\n").encode())
        self.write()
        expected = prefix + PRINCIPLES + "\n" + note + "\n" + COMMENTS + "\n\n" + examples
        self.assertEqual(self.doc.read_bytes(), codecs.BOM_UTF8 + expected.replace("\n", "\r\n").encode())
        self.run_cli("--check")

    def test_upgrade_legacy_comments_preserves_project_rules_and_repeats_cleanly(self):
        self.write({"conventions": ["Preserve the legacy CSV header."]})
        expected = self.doc.read_text()
        old = expected.replace(COMMENTS + "\n\n", "").replace(NAMING, LEGACY_NAMING)
        self.doc.write_text(old)
        self.run_cli("--check", exit_code=1)
        draft = json.loads(self.run_cli("--preview", "--json"))
        self.assertIn("+## Comments", draft["diff"])
        self.assertEqual(self.doc.read_text(), old)
        self.write({"versions": draft["versions"]})
        self.assertEqual(self.doc.read_text(), expected)
        self.run_cli("--check")
        self.assertEqual(set(self.write()["files"].values()), {"unchanged"})

    def test_missing_comment_heading_or_rule_is_restored_once(self):
        self.write()
        for line in COMMENTS.splitlines():
            if not line:
                continue
            with self.subTest(line=line):
                removed = line + ("\n\n" if line.startswith("#") else "\n")
                self.doc.write_text(TEMPLATE.replace(removed, ""))
                self.run_cli("--check", exit_code=1)
                self.write()
                self.assertEqual(self.doc.read_text(), TEMPLATE)

    def test_comments_follow_the_last_required_section_when_optional_rules_are_omitted(self):
        omit = [line[2:] for line in TEMPLATE.splitlines() if line.startswith("- ")]
        self.write({"omit": omit})
        base = "# Coding Standards\n\n" + PRINCIPLES
        self.assertEqual(self.doc.read_text(), base + "\n\n" + COMMENTS + "\n")
        self.doc.write_text(base)
        self.write()
        self.assertEqual(self.doc.read_text(), base + "\n\n" + COMMENTS + "\n")
        self.run_cli("--check")

    def test_upgrading_does_not_move_manual_subsections_under_comments(self):
        self.doc.parent.mkdir()
        note = f"### Team notes\n\n- {LEGACY_NAMING}\n\n"
        original = TEMPLATE.replace(NAMING, LEGACY_NAMING).replace(COMMENTS + "\n\n", note)
        self.doc.write_text(original)
        self.write()
        self.assertEqual(self.doc.read_text(), TEMPLATE.replace(COMMENTS, note + COMMENTS))
        self.run_cli("--check")

    def test_partial_comments_preserve_manual_notes_and_ignore_examples(self):
        self.doc.parent.mkdir()
        note = "- Document timeouts in milliseconds."
        lead, second, *rest = COMMENTS.splitlines()[2:]
        examples = f"\n## Examples\n\n```md\n{COMMENTS}\n```\n<!--\n{COMMENTS}\n-->\n"
        manual = TEMPLATE.replace(NAMING, LEGACY_NAMING + " <!-- team rule -->")
        partial = f"## Comments\n\n{lead} <!-- kept -->\n{note}\n{second}"
        original = manual.replace(COMMENTS, partial) + examples
        expected = manual.replace(COMMENTS, "\n".join([partial, *rest])) + examples
        self.doc.write_bytes(codecs.BOM_UTF8 + original.replace("\n", "\r\n").encode())
        self.write()
        self.assertEqual(self.doc.read_bytes(), codecs.BOM_UTF8 + expected.replace("\n", "\r\n").encode())
        self.run_cli("--check")

    def test_comments_heading_in_a_handwritten_guide_does_not_trigger_migration(self):
        self.doc.parent.mkdir()
        manual = "# House rules\n\n## Comments\n\n- Document timeouts in milliseconds.\n"
        self.doc.write_text(manual)
        self.write()
        self.assertEqual(self.doc.read_text(), manual)
        self.run_cli("--check")

    def test_ambiguous_comments_sections_stop_before_updating_guides(self):
        self.doc.parent.mkdir()
        original = TEMPLATE + "\n## Comments\n\n- Additional instructions.\n"
        self.doc.write_text(original)
        self.assertIn("多个 ## Comments", self.run_cli("--write", exit_code=2))
        self.assertEqual(self.doc.read_text(), original)
        self.assertFalse(self.agents.exists())

    def test_version_mismatch_stops_before_writing_any_file(self):
        self.agents.write_text("Original")
        draft = json.loads(self.run_cli("--preview", "--json"))
        self.agents.write_text("Concurrent change")
        error = self.run_cli("--write", data={"versions": draft["versions"]}, exit_code=2)
        self.assertIn("版本", error)
        self.assertEqual(self.agents.read_text(), "Concurrent change")
        self.assertFalse(self.doc.exists())

    def test_late_failure_rolls_back_our_writes_and_preserves_concurrent_save(self):
        self.agents.write_text("Manual instructions\n")
        self.claude.write_text("Original\n")
        runner = """
import sys
sys.path.insert(0, sys.argv[1])
import coding_standards
import standards
publish = standards.publish_file
def concurrent_save(path, before, after):
    if path.name == 'CLAUDE.md':
        path.write_text('Newer version')
    return publish(path, before, after)
standards.publish_file = concurrent_save
sys.argv = ['coding_standards.py', '--write']
sys.exit(coding_standards.main())
"""
        result = subprocess.run([sys.executable, "-B", "-c", runner, str(SCRIPT.parent)],
                                cwd=self.root, input="{}", capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("并发", result.stderr)
        self.assertFalse(self.doc.exists())
        self.assertEqual(self.agents.read_text(), "Manual instructions\n")
        self.assertEqual(self.claude.read_text(), "Newer version")

    def test_external_reference_and_duplicate_links_do_not_change_existing_files(self):
        self.claude.write_text("@../../rules/coding-standards.md\n")
        self.run_cli("--write", exit_code=2)
        self.assertFalse(self.doc.exists())
        duplicate = (LINK + "\n") * 2
        self.agents.write_text(duplicate)
        self.run_cli("--write", data={"tools": ["codex"]}, exit_code=2)
        self.assertEqual(self.agents.read_text(), duplicate)
        self.assertFalse(self.doc.exists())

    def test_invalid_input_produces_no_partial_files(self):
        for data in ([], {"conventions": ["未知规则"]}, {"conventions": ["Use X.\n@README.md"]},
                     {"omit": ["Unknown principle."]},
                     {"scope": ".."}, {"standards": "AGENTS.md"}, {"standards": "../escape.md"},
                     {"standards": "/tmp/out.md"}, {"tools": ["other"]}, {"conventons": []}):
            with self.subTest(data=data):
                self.run_cli("--write", data=data, exit_code=2)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_refuses_symlink_directory_and_guide(self):
        actual = self.root / "manual"
        actual.mkdir()
        self.doc.parent.symlink_to(actual, target_is_directory=True)
        self.run_cli("--write", exit_code=2)
        self.assertEqual(list(actual.iterdir()), [])
        self.doc.parent.unlink()
        self.agents.symlink_to(actual / "absent")
        self.run_cli("--write", exit_code=2)
        self.assertFalse(self.doc.exists())

    def test_cycle_and_conflicting_existing_documents_stop_before_writing(self):
        self.claude.write_text("@CLAUDE.md\n")
        self.run_cli("--write", exit_code=2)
        self.assertFalse(self.doc.exists())
        self.doc.parent.mkdir()
        self.doc.write_text("Team A")
        (self.root / "other.md").write_text("Team B")
        self.agents.write_text("[Coding Standards](other.md)\n")
        self.claude.write_text("@" + DOCUMENT + "\n")
        self.run_cli("--write", exit_code=2)
        self.assertEqual(self.doc.read_text(), "Team A")

    def test_order_fixture_guidance_is_standalone(self):
        project = ROOT / "docs/examples/order-handover/project"
        shutil.copytree(project, self.root, dirs_exist_ok=True)
        self.assertIn("analysis", self.run_cli("--write", data=DUAL, exit_code=2))
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.doc.exists())
        data = {**DUAL, "analysis": {
            "sources": ["README.md", "orders.py", "reconcile.py", "order_csv.py", "archive.py"],
            "flow": "下载与对账分别筛选订单后共用 write_orders，旧归档独立写出 CSV。",
            "decision": "三个命令的输出契约不同，调用方负责筛选，旧归档保持独立。",
        }, "conventions": [
            "Keep order selection in the callers of `write_orders`.",
            "Preserve the independent legacy archive schema.",
        ]}
        self.write(data)
        self.run_cli("--check", data=data)
        self.assertIn("legacy archive", self.doc.read_text())
        self.assertNotIn(data["analysis"]["flow"], self.doc.read_text())
        self.assertNotIn(str(SKILL), self.doc.read_text())
        for source in project.iterdir():
            if source.is_file():
                self.assertEqual(source.read_bytes(), (self.root / source.name).read_bytes())


if __name__ == "__main__":
    unittest.main()
