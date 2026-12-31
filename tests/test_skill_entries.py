import unittest
from pathlib import Path


class SkillEntryTests(unittest.TestCase):
    def test_project_skill_entries_resolve_to_the_shared_source(self):
        root = Path(__file__).resolve().parents[1]
        source = root / "skills" / "project-architect-skills"
        for host in (".agents", ".claude", ".workbuddy", ".codebuddy"):
            with self.subTest(host=host):
                entry = root / host / "skills" / source.name
                self.assertFalse(entry.readlink().is_absolute())
                self.assertEqual(entry.resolve(strict=True), source)

    def test_standards_routes_and_files_are_in_the_skill_package(self):
        source = Path(__file__).resolve().parents[1] / "skills" / "project-architect-skills"
        analysis = "references/standards-analysis.md"
        entry = (source / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"]({analysis})", entry)
        self.assertTrue((source / analysis).is_file())
        self.assertIn("不扫描项目上下文", entry)
        self.assertIn("只问一次", entry)
        workflow = (source / analysis).read_text(encoding="utf-8")
        for path in ("scripts/custom_standards.py", "templates/custom-standards.md"):
            self.assertTrue((source / path).is_file(), path)
            self.assertIn(f"](../{path})", workflow)
        for kind in ("coding", "security"):
            route = f"references/{kind}-standards.md"
            self.assertIn(f"]({route})", entry)
            self.assertIn("](standards-analysis.md)", (source / route).read_text(encoding="utf-8"))
            for path in (route, f"templates/{kind}-standards.md", f"scripts/{kind}_standards.py"):
                self.assertTrue((source / path).is_file(), path)
            for path in ("references/code-review.md", "references/necessary-documents.md"):
                self.assertIn(f"{kind}-standards.md#只读核对", (source / path).read_text(encoding="utf-8"))
        for module in ("coding_references", "standards", "sensitive_paths", "report_publication"):
            self.assertTrue((source / "scripts" / f"{module}.py").is_file(), module)

    def test_local_review_routes_and_dependencies_are_in_the_skill_package(self):
        source = Path(__file__).resolve().parents[1] / "skills/project-architect-skills"
        entry = (source / "SKILL.md").read_text(encoding="utf-8")
        for path in ("agents/code-review-expert.md", "references/code-review.md",
                     "references/code-review-recheck.md"):
            self.assertIn(f"]({path})", entry)
            self.assertTrue((source / path).is_file())
        for name in ("code_review.py", "change_check.py", "git_evidence.py", "report_fields.py"):
            self.assertTrue((source / "scripts" / name).is_file())

    def test_security_check_is_discoverable_separately_from_standards_maintenance(self):
        source = Path(__file__).resolve().parents[1] / "skills/project-architect-skills"
        entry = (source / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("安全检查", entry.split("---", 2)[1])
        for path in ("agents/security-check-expert.md", "references/security-check.md",
                     "references/security-standards.md"):
            self.assertIn(f"]({path})", entry)
            self.assertTrue((source / path).is_file())
        self.assertIn("](../scripts/security_check.py)", (source / "references/security-check.md").read_text())
        self.assertTrue((source / "scripts/security_check.py").is_file())


if __name__ == "__main__":
    unittest.main()
