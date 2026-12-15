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

    def test_local_review_routes_and_dependencies_are_in_the_skill_package(self):
        source = Path(__file__).resolve().parents[1] / "skills/project-architect-skills"
        entry = (source / "SKILL.md").read_text(encoding="utf-8")
        for path in ("agents/code-review-expert.md", "references/code-review.md",
                     "references/code-review-recheck.md"):
            self.assertIn(f"]({path})", entry)
            self.assertTrue((source / path).is_file())
        for name in ("code_review.py", "change_check.py", "git_evidence.py", "report_fields.py"):
            self.assertTrue((source / "scripts" / name).is_file())


if __name__ == "__main__":
    unittest.main()
