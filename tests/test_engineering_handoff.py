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

    def previous(self):
        output = subprocess.check_output(
            [sys.executable, "-B", str(SCRIPT.with_name("governance_plan.py")), "--previous-handoff"],
            cwd=self.project, text=True,
        )
        return json.loads(output)

    def test_product_authority_is_separate_from_observed_behavior(self):
        handoff = self.record["handoff"]
        handoff["run"]["evidence"] = ["reconcile.py"]
        handoff["rules"] = [{"rule": "对账只含已结算订单"}]
        result = self.render("--handoff")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("| 对账只含已结算订单 | 待确认 |", result.stdout)
        self.assertIn(handoff["run"]["observed"], result.stdout)
        self.assertIn("### 复现原型\n\n**通过**", result.stdout)
        handoff["rules"][0]["basis"] = {"kind": "产品约定", "source": "README.md:8"}
        self.assertIn("| 对账只含已结算订单 | 已确认 | 产品约定 · README.md:8 |", self.render("--handoff").stdout)
        handoff["rules"].append({"rule": "真实订单可导出", "basis": {"kind": "产品约定", "source": "private.md"}})
        result = self.render("--handoff")
        self.assertIn("| 对账只含已结算订单 | 已确认 |", result.stdout)
        self.assertIn("| 真实订单可导出 | 待确认 | private.md", result.stdout)
        self.assertIn("| 可测试性 | 未通过 |", result.stdout)
        handoff["rules"][0]["basis"] = {"kind": "产品确认", "source": "命令观察：输出 A1"}
        self.invalid("basis.source")
        del handoff["rules"], handoff["goal"]
        legacy = self.render("--handoff")
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertIn("产品预期待确认", legacy.stdout)
        self.assertIn("交付目标待确认", legacy.stdout)

    def test_goal_selects_necessary_conditions_and_names_the_actual_blockers(self):
        handoff = self.record["handoff"]
        local = self.render("--handoff").stdout
        self.assertLess(local.index("**可以交付**"), local.index("### 复现原型"))
        self.assertIn("### 本次目标 · 向真实订单用户分发\n\n**受阻**", local)
        self.assertIn("| 可测试性 | 未通过 |", local)
        handoff["goal"] = {"name": "向真实用户分发", "requires": ["run", "security", "deployment"]}
        release = self.render("--handoff").stdout.split("**取证版本**")[0]
        self.assertIn("**待确认**", release)
        for key in ("security", "deployment"):
            self.assertIn(handoff["quality"][key]["next"], release)
        handoff["goal"]["requires"].append("testing")
        blocked = self.render("--handoff").stdout.split("**取证版本**")[0]
        self.assertIn("**受阻**", blocked)
        self.assertIn(handoff["quality"]["testing"]["next"], blocked)
        for key in ("operations", "guide_replay"):
            handoff["goal"]["requires"] = [key]
            self.assertIn("**待确认**", self.render("--handoff").stdout)
        handoff["goal"]["requires"] = ["unknown"]
        self.invalid("goal.requires")

    def test_saved_handoff_rechecks_one_real_fix_without_resetting_other_findings(self):
        state = json.loads(self.render("--state").stdout)
        self.assertEqual(set(state["items"]), {"testing", "security", "deployment"})
        self.assertIsNone(self.previous())
        saved = self.render("--handoff", "--write")
        self.assertEqual(saved.stdout.strip(), "docs/project-architect-handoff.md", saved.stderr)
        path = self.project / saved.stdout.strip()
        initial = path.read_bytes()
        prior = self.previous()
        self.assertEqual(prior["items"], state["items"])
        self.assertIn("unittest discover", prior["items"]["testing"]["check"])
        shutil.copy(EXAMPLE / "regression/test_reconcile.py", self.project)
        command = [sys.executable, "-B", "-m", "unittest", "discover", "-v"]
        correct = subprocess.run(command, cwd=self.project, text=True, capture_output=True)
        self.assertEqual(correct.returncode, 0, correct.stderr)
        self.assertIn("Ran 1 test", correct.stderr)
        source = self.project / "reconcile.py"
        original = source.read_text()
        source.write_text(original.replace('== "settled"', '!= "settled"'))
        wrong = subprocess.run(command, cwd=self.project, text=True, capture_output=True)
        self.assertEqual(wrong.returncode, 1, wrong.stderr)
        self.assertIn("A2", wrong.stderr)
        source.write_text(original)
        self.record = {"base": prior["base"], "updates": [{
            "target": "testing", "status": "通过", "operation": prior["items"]["testing"]["check"],
            "observed": "发现一条测试并通过，错误筛选时断言显示 A2。",
            "evidence": ["test_reconcile.py"],
        }]}
        preview = self.render("--recheck-handoff")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("可测试性 · 已解决", preview.stdout)
        self.assertIn("安全（待确认）", preview.stdout)
        self.assertIn("向真实订单用户分发 · 待确认", preview.stdout)
        self.assertNotIn("核实时缺失", preview.stdout)
        self.assertEqual(path.read_bytes(), initial)
        saved = self.render("--recheck-handoff", "--write")
        self.assertEqual(saved.stdout.strip(), str(path.relative_to(self.project)), saved.stderr)
        latest = self.previous()
        self.assertEqual(latest["items"]["testing"]["original_status"], "未通过")
        self.assertEqual(latest["items"]["testing"]["status"], "通过")
        self.assertEqual(latest["items"]["security"], prior["items"]["security"])
        self.assertEqual(latest["items"]["deployment"], prior["items"]["deployment"])
        self.assertIn("## 维护导读", path.read_text())
        self.assertIn("初次交接记录（历史版本）", path.read_text())
        before = path.read_bytes()
        stale = self.render("--recheck-handoff", "--write")
        self.assertEqual((stale.returncode, stale.stdout), (2, ""))
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.project / "docs/project-architect-report.md").exists())

    def test_invalid_rechecks_cannot_partially_close_a_rule_or_overwrite_a_manual_report(self):
        self.record["handoff"]["rules"] = [{"rule": "对账排除已取消订单"}]
        path = self.project / self.render("--write").stdout.strip()
        initial = path.read_bytes()
        pending = self.previous()
        update = {"target": "rule:对账排除已取消订单", "status": "通过", "operation": "核对验收约定",
                  "observed": "已定位产品预期", "evidence": ["README.md:8"]}
        self.record = {"base": pending["base"], "updates": [update]}
        for basis in (None, {"kind": "产品约定", "source": "missing.md"}):
            update["basis"] = basis
            result = self.render("--recheck-handoff", "--write")
            self.assertEqual((result.returncode, result.stdout), (2, ""))
            self.assertEqual(path.read_bytes(), initial)
        update["basis"] = {"kind": "产品确认", "source": "观察：产品负责人确认对账排除已取消订单。"}
        self.record["updates"].append({**update, "target": "typo"})
        self.assertEqual(self.render("--recheck-handoff", "--write").returncode, 2)
        self.assertEqual(path.read_bytes(), initial)
        self.record["updates"].pop()
        self.assertEqual(self.render("--recheck-handoff", "--write").returncode, 0)
        self.assertEqual(self.previous()["items"][update["target"]]["basis"], update["basis"])
        path.write_text("团队手写交接记录")
        self.assertIsNone(self.previous())
        self.assertEqual(self.render("--recheck-handoff", "--write").returncode, 2)
        self.assertEqual(path.read_text(), "团队手写交接记录")

    def test_rechecking_one_of_two_deployment_gaps_keeps_the_other_open(self):
        handoff = self.record["handoff"]
        handoff["goal"] = {"name": "分发", "requires": ["deployment"]}
        deployment = handoff["quality"]["deployment"]
        deployment["gaps"] = [
            {"target": "交付方式", "status": "待确认", "detail": "尚未约定如何分发。", "next": "与接收方确认。"},
            {"target": "目标环境", "status": "待确认", "detail": "接手环境未知。", "next": "在约定环境实跑。"},
        ]
        deployment["status"] = "通过"
        self.invalid("gaps")
        deployment["status"] = "待确认"
        saved = self.render("--handoff", "--write")
        self.assertEqual(saved.stdout.strip(), "docs/project-architect-handoff.md", saved.stderr)
        baseline = self.previous()
        self.record = {"base": baseline["base"], "updates": [{
            "target": "deployment:交付方式", "status": "通过", "operation": "核对接手者约定",
            "observed": "接收方确认以源码交付。", "evidence": ["观察：接收方选择源码。"],
        }]}
        self.assertEqual(self.render("--recheck-handoff", "--write").returncode, 0)
        state = self.previous()
        self.assertEqual(state["conditions"]["deployment"]["status"], "待确认")
        self.assertEqual(state["items"]["deployment:目标环境"], baseline["items"]["deployment:目标环境"])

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
