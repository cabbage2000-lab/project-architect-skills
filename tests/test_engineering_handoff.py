import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/project-architect-skills/scripts/governance_report.py"
EXAMPLE = ROOT / "docs/examples/order-handover"


class EngineeringHandoffTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name) / "project"
        shutil.copytree(EXAMPLE / "project", self.project)
        self.record = json.loads((EXAMPLE / "handoff.json").read_text(encoding="utf-8"))

    def render(self, *args, stdin=True):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args], cwd=self.project, text=True,
            input=json.dumps(self.record) if stdin else None, capture_output=True,
        )

    def invalid(self, field):
        result = self.render("--handoff")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn(field, result.stderr)

    def test_read_only_delivery_reproduces_sample_and_exposes_missing_regressions(self):
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        replay = subprocess.run([sys.executable, "-B", str(EXAMPLE / "verify.py"),
                                 str(self.project), "baseline"], capture_output=True, text=True)
        self.assertEqual(replay.returncode, 0, replay.stderr)
        tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover"],
                               cwd=self.project, text=True, capture_output=True)
        self.assertIn("Ran 0 tests", tests.stderr)
        result = self.render("--handoff", str(EXAMPLE / "handoff.json"), stdin=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.record["handoff"]["run"]["operation"], result.stdout)
        self.assertIn("| 可测试性 | 未通过 |", result.stdout)
        self.assertIn("| 安全 | 待确认 |", result.stdout)
        self.assertIn("| 可运维性 | 不适用 |", result.stdout)
        self.assertIn("order_csv.py::write_orders", result.stdout)
        self.assertNotIn("治理计划", result.stdout)
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})

    def test_blocked_run_and_missing_guide_preserve_independent_findings(self):
        self.record["handoff"]["run"] = {"status": "待确认", "next": "取得试用样例后再运行。"}
        self.record.update(guide=[], guide_limit="当前只能核对运行说明。")
        result = self.render("--handoff")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("取得试用样例后再运行", result.stdout)
        self.assertIn("当前只能核对运行说明", result.stdout)
        self.assertIn("| 可测试性 | 未通过 |", result.stdout)

    def test_signed_handoff_distinguishes_current_and_historical_observations(self):
        inputs = ["orders.py", "reconcile.py", "order_csv.py"]
        snapshot = subprocess.check_output(
            [sys.executable, "-B", str(SCRIPT.with_name("governance_plan.py")), "--workspace", *inputs, "--json"],
            cwd=self.project, text=True,
        )
        handoff = self.record["handoff"]
        handoff["snapshot"] = json.loads(snapshot)
        self.record.update(audit=["## 对账行为"], plan={"mode": "inspect", "candidates": []}, reviews=[])
        self.assertEqual(self.render("--handoff").returncode, 0)
        entry = self.project / "reconcile.py"
        entry.write_text(entry.read_text().replace('== "settled"', '!= "settled"'))
        observed = subprocess.check_output([sys.executable, "-B", str(entry)], text=True)
        self.assertIn("A2", observed)
        for mode in ("--handoff", "--write"):
            result = self.render(mode)
            self.assertEqual((result.returncode, result.stdout), (2, ""))
            self.assertIn("取证后已变化", result.stderr)
        self.assertFalse((self.project / "docs").exists())
        self.assertIn(handoff["snapshot"]["workspace"], self.render().stdout)
        for invalid_snapshot in ({}, {"workspace": "commit", "files": inputs}, {"files": []}):
            handoff["snapshot"] = invalid_snapshot
            self.invalid("handoff.snapshot")
        del handoff["snapshot"]
        self.assertEqual(self.render("--handoff").returncode, 0)

    def test_handoff_marks_absent_files_without_guessing_historical_state(self):
        result = self.render("--handoff")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("核实时缺失　test_reconcile.py", result.stdout)
        self.assertIn("核实时存在　README.md", result.stdout)
        (self.project / "test_reconcile.py").touch()
        self.invalid("取证后已变化")
        self.record.update(audit=["## 对账行为"], plan={"mode": "inspect", "candidates": []}, reviews=[])
        history = self.render()
        self.assertEqual(history.returncode, 0, history.stderr)
        self.assertIn("签名范围", history.stdout)
        self.assertNotIn("核实时存在", history.stdout)

    def test_failed_run_requires_action_and_reports_its_observations(self):
        run = self.record["handoff"]["run"]
        run.update(status="未通过", observed="入口提前退出 2。")
        self.invalid("handoff.run.next")
        run["next"] = "核对命令参数后重放。"
        result = self.render("--handoff")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(run["observed"], result.stdout)
        self.assertIn(run["next"], result.stdout)
        del run["observed"]
        self.invalid("handoff.run.observed")

    def test_confirmed_results_need_resolvable_sources_and_complete_scope(self):
        quality = self.record["handoff"]["quality"]
        quality["testing"]["evidence"] = ["test_missing.py"]
        self.invalid("handoff.quality.testing.evidence")
        quality["testing"]["evidence"] = ["命令观察："]
        self.invalid("handoff.quality.testing.evidence")
        quality["testing"]["evidence"] = ["README.md"]
        del quality["testing"]["next"]
        self.invalid("handoff.quality.testing.next")
        del quality["testing"]
        self.invalid("handoff.quality")

    def test_before_repair_handoff_can_only_guide_the_current_entry(self):
        self.record["plan"] = {"mode": "execute", "candidates": []}
        result = self.render("--handoff")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("order_csv.py::write_orders", result.stdout)
        self.record["guide"][0]["target"] = "planned-repair"
        self.invalid("guide[0].target")

    def test_combined_report_includes_one_guide_and_honors_legacy_records(self):
        self.record.update(audit=["## 行为验证\n\n对账只输出 A1。"],
                           plan={"mode": "inspect", "candidates": []}, reviews=[])
        result = self.render("--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = (self.project / result.stdout.strip()).read_text(encoding="utf-8")
        self.assertIn("## 工程交接", saved)
        self.assertEqual(saved.count("## 维护导读\n"), 1)
        self.assertIn("## 行为验证", saved)
        projection = self.render("--handoff")
        self.assertEqual(projection.returncode, 0, projection.stderr)
        self.assertNotIn("治理计划", projection.stdout)
        del self.record["handoff"]
        legacy = self.render()
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertNotIn("## 工程交接", legacy.stdout)
        self.assertIn("## 维护导读", legacy.stdout)
        self.invalid("handoff")


if __name__ == "__main__":
    unittest.main()
