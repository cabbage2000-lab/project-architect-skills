import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "skills/project-architect-skills/scripts"


def issue(**updates):
    return {"target": "对账混入未结算订单", "level": "P1", "path": "orders.py", "line": 2,
            "trigger": "订单含未结算的 A2", "before": "只导出 A1", "basis": "README.md 第 8 行",
            "expected": "只导出 A1", "observed": "导出 A1 和 A2", "impact": "对账金额偏高",
            "mode": "static", "operation": "核对 orders.py 的筛选条件", **updates}


def quality_checks():
    return {"comments": "对照订单规则与入口说明", "conventions": "核对模块路径与贡献指南",
            "maintainability": "对照共享导出函数与两个调用方"}


def advice(**updates):
    return {"category": "comments", "target": "说明取消订单为何仍须下载", "path": "orders.py",
            "line": 2, "basis": "README.md 第 7 行要求下载保留已取消订单",
            "impact": "后续维护容易误用对账筛选", "suggestion": "在导出前注明下载需保留取消记录", **updates}


@unittest.skipUnless(shutil.which("git"), "需要 Git")
class ReviewFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.orders = self.root / "orders.py"
        self.correct = "import sys\nprint('A1')\n"
        self.broken = "import sys\nprint('A1', 'A2')\n"
        self.orders.write_text(self.correct)
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.orders.write_text(self.broken)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def record(self, *args, findings=None, **fields):
        scope = subprocess.check_output([sys.executable, "-B", str(SCRIPTS / "change_check.py"),
                                         "--review", *args], cwd=self.root)
        scope = json.loads(scope)
        return {"scope": scope, "reviewer": "另一个会话", "independent": True,
                "checked": [change["path"] for change in scope["changes"]],
                "checks": ["核对对账入口和原始需求"], "findings": findings if findings is not None else [issue()],
                **fields}

    def run_review(self, record, *args, error=None):
        run = subprocess.run([sys.executable, "-B", str(SCRIPTS / "code_review.py"), *args],
                             cwd=self.root, input=json.dumps(record), text=True, capture_output=True)
        if error is None:
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stderr, "")
            return run.stdout
        self.assertEqual((run.returncode, run.stdout), (1, ""), run)
        self.assertIn(error, run.stderr)
        self.assertNotIn("Traceback", run.stderr)


class ReviewTests(ReviewFixture):
    def test_sensitive_config_stays_unreviewed_while_other_findings_are_verified(self):
        for name in (".env", "local.yml", ".env.example"):
            (self.root / name).write_text("placeholder")
        record = self.record("--sensitive", "local.yml", "--sanitized-example", ".env.example")
        self.run_review(record, error="敏感")
        record.update(checked=["orders.py", ".env.example"],
                      unreviewed={".env": "敏感配置", "local.yml": "可能含凭据"})
        report = self.run_review(record)
        self.assertIn("orders.py:2", report)
        self.assertIn("已查 2/4 个路径", report)
        self.assertIn("可能含凭据", report)
        self.assertIn("无法判定全部通过", self.run_review(dict(record, findings=[])))

    def test_all_quality_categories_are_advisory_and_saved_separately(self):
        suggestions = [
            advice(),
            advice(category="conventions", target="测试位置与项目规范不符",
                   basis="CONTRIBUTING.md 第 8 行", impact="同类测试分散", suggestion="移到 tests/orders/"),
            advice(category="maintainability", target="重复的订单格式化规则",
                   basis="order_csv.py:10 有相同逻辑", impact="金额变更需要改两处", suggestion="复用 write_orders"),
        ]
        record = self.record(findings=[], quality_checks=quality_checks(), suggestions=suggestions)
        report = self.run_review(record)
        for text in ("工程质量建议", "注释质量", "项目结构与编码规范", "复杂度、复用与可维护性",
                     "orders.py:2", "CONTRIBUTING.md", "金额变更需要改两处", "复用 write_orders",
                     "已查范围内未发现本次引入的缺陷"):
            self.assertIn(text, report)
        for text in ("[P", "未关闭", "建议提交前", "待确认事项"):
            self.assertNotIn(text, report)
        state = json.loads(self.run_review(record, "--state"))
        self.assertEqual(state["open"], [])
        self.assertEqual(state["quality_checks"], quality_checks())
        self.assertEqual([row["target"] for row in state["suggestions"]], [row["target"] for row in suggestions])

    def test_defects_advice_and_pending_have_distinct_sections(self):
        record = self.record(quality_checks=quality_checks(), suggestions=[advice()],
                             pending=["手册不可读，无法核实归档命名规则"])
        report = self.run_review(record)
        self.assertLess(report.index("缺陷与风险"), report.index("[P1]"))
        self.assertLess(report.index("[P1]"), report.index("工程质量建议"))
        self.assertLess(report.index("工程质量建议"), report.index("待确认事项"))
        self.assertIn("手册不可读", report)
        self.assertIn("未关闭　P1 1 项", report)
        self.assertEqual(len(json.loads(self.run_review(record, "--state"))["open"]), 1)

    def test_suggestions_need_distinct_evidence_and_valid_changed_lines(self):
        record = self.record(quality_checks=quality_checks())
        for change, message in [
                ({"category": "formatting"}, "category"), ({"level": "P2"}, "level"),
                ({"basis": " "}, "basis"), ({"impact": ""}, "impact"), ({"suggestion": ""}, "suggestion"),
                ({"path": "README.md"}, "已查差异"), ({"line": 1}, "差异行"),
                ({"target": issue()["target"]}, "重复")]:
            with self.subTest(change=change):
                self.run_review(dict(record, suggestions=[advice(**change)]), error=message)
        self.run_review(dict(record, suggestions=[advice(), advice()]), error="重复")
        self.run_review(dict(record, quality_checks={"comments": ""}), error="comments")
        self.run_review(dict(record, quality_checks={"other": "ok"}), error="quality_checks")

    def test_quality_coverage_is_visible_without_inventing_suggestions(self):
        record = self.record(findings=[], quality_checks=quality_checks())
        report = self.run_review(record)
        self.assertIn("对照共享导出函数与两个调用方", report)
        self.assertNotIn("工程质量建议", report)
        legacy = self.run_review(self.record(findings=[]))
        self.assertIn("未记录", legacy)
        self.assertNotIn("工程质量建议", legacy)

    def test_pending_convention_keeps_other_advice_and_unreadable_path_is_excluded(self):
        (self.root / "guidelines").symlink_to("unavailable")
        record = self.record(findings=[], suggestions=[advice()], checked=["orders.py"],
                             quality_checks={"comments": "对照 README.md 第 7 行"},
                             unreviewed={"guidelines": "规范文件不可读"},
                             pending=["现有目录布局只是惯例，需确认模块归属"])
        report = self.run_review(record)
        self.assertIn("说明取消订单为何仍须下载", report)
        self.assertIn("需确认模块归属", report)
        self.assertIn("未记录专项核对　项目结构与编码规范", report)
        self.assertIn("无法判定全部通过", report)
        invalid = dict(record, suggestions=[advice(path="guidelines", line=0)])
        self.run_review(invalid, error="已查差异")

    def test_quality_advice_uses_the_right_layer_and_pinned_branch(self):
        self.git("add", "orders.py")
        self.orders.write_text("import os\nprint('A1', 'A2')\n")
        record = self.record(quality_checks=quality_checks(), findings=[], suggestions=[advice()])
        self.run_review(record, error="layer")
        self.run_review(dict(record, suggestions=[advice(layer="worktree")]), error="差异行")
        self.assertIn("暂存区", self.run_review(dict(record, suggestions=[advice(layer="staged")])))
        self.git("checkout", "-qb", "feature")
        self.git("commit", "-qm", "change")
        branch = self.record("--range", "main...feature", findings=[], suggestions=[advice()],
                             quality_checks=quality_checks())
        self.assertIn("提交范围", self.run_review(branch))
        self.run_review(dict(branch, suggestions=[advice(line=1)]), error="差异行")

    def test_orders_priorities_and_preserves_target_workspace(self):
        before = self.git("status", "--porcelain=v2")
        index = (self.root / ".git/index").read_bytes()
        problems = [issue(target="缺少字段校验", level="P3"),
                    issue(suggestion="恢复筛选", trigger="同时有 A1 和 A2。", operation="检查筛选。")]
        report = self.run_review(self.record(findings=problems))
        self.assertNotIn("。。", report)
        self.assertLess(report.index("[P1]"), report.index("[P3]"))
        for text in ("orders.py:2", "对账金额偏高", "静态核对", "恢复筛选", "提交前", "已查 1/1"):
            self.assertIn(text, report)
        self.assertEqual(self.orders.read_text(), self.broken)
        self.assertEqual((self.root / ".git/index").read_bytes(), index)
        self.assertEqual(before, self.git("status", "--porcelain=v2"))

    def test_refuses_invalid_findings_and_incomplete_coverage(self):
        record = self.record()
        for change, message in [
                ({"level": "P5"}, "level"), ({"mode": []}, "mode"), ({"before": ""}, "before"),
                ({"basis": None}, "basis"), ({"impact": " "}, "impact"), ({"line": True}, "行号"),
                ({"path": "../other"}, "路径"), ({"line": 1}, "差异行"), ({"line": 0}, "差异行")]:
            with self.subTest(change=change):
                self.run_review(dict(record, findings=[issue(**change)]), error=message)
        self.run_review(dict(record, findings=[issue(), issue()]), error="重复")
        self.run_review(dict(record, checked=[]), error="覆盖")
        self.run_review(dict(record, checked=[], unreviewed={"orders.py": "中断"}), error="已查差异")
        self.run_review(dict(record, checks=[]), error="checks")
        self.run_review(dict(record, independent="yes"), error="independent")
        self.run_review([], error="记录对象")

    def test_missing_manual_keeps_confirmed_problem_and_blocks_all_clear(self):
        (self.root / "manual").symlink_to("not-readable")
        record = self.record(checked=["orders.py"], unreviewed={"manual": "手册不可读"},
                             pending=["唯一验证方法来自不可读手册"], independent=False)
        report = self.run_review(record)
        for text in ("[P1]", "独立审查待确认", "手册不可读", "唯一验证方法", "已查 1/2"):
            self.assertIn(text, report)
        partial = self.run_review(dict(record, findings=[]))
        self.assertIn("无法判定全部通过", partial)
        self.assertNotIn("未发现", partial)

    def test_no_changes_and_no_findings_are_different(self):
        empty = self.run_review(self.record("--staged", findings=[], checks=[]))
        self.assertIn("范围内没有改动", empty)
        self.assertNotIn("未发现", empty)
        clean = self.run_review(self.record(findings=[]))
        self.assertIn("已查范围内未发现", clean)

    def test_staged_and_worktree_findings_must_match_the_selected_layer(self):
        self.git("add", "orders.py")
        self.orders.write_text("import os\nprint('A1', 'A2')\n")
        staged = self.record("--staged")
        both = self.record()
        self.run_review(both, error="layer")
        self.run_review(dict(both, findings=[issue(layer="worktree")]), error="差异行")
        self.assertIn("暂存区", self.run_review(dict(both, findings=[issue(layer="staged")])))
        self.orders.write_text(self.correct)
        self.assertIn("暂存区", self.run_review(staged))
        self.run_review(both, error="版本已变化")
        self.git("add", "orders.py")
        self.run_review(staged, error="版本已变化")

    def test_branch_review_uses_selected_tree_and_refuses_moved_refs(self):
        self.git("checkout", "-qb", "feature")
        self.git("commit", "-qam", "change")
        self.git("checkout", "-q", "main")
        record = self.record("--range", "main...feature")
        self.orders.write_text("different\n")
        self.assertIn("main...feature", self.run_review(record))
        self.assertEqual(self.git("branch", "--show-current"), b"main\n")
        self.git("commit", "-qam", "advance main")
        self.run_review(record, error="版本已变化")

    def test_deleted_untracked_and_rename_only_anchors(self):
        self.orders.unlink()
        new = "new[1].py"
        (self.root / new).write_text("print(1)\n")
        record = self.record(findings=[issue(side="old"), issue(path=new, target="新入口", line=1)])
        report = self.run_review(record)
        self.assertIn("旧侧", report)
        self.assertIn(new + ":1", report)
        self.run_review(dict(record, findings=[issue(path=new, line=2)]), error="差异行")
        self.orders.write_text(self.correct)
        self.git("mv", "orders.py", "new.py")
        rename = self.record("--staged", findings=[issue(path="new.py", line=0, side="old")])
        self.assertIn("orders.py", self.run_review(rename))

    def test_staged_deletion_and_untracked_replacement_share_one_path(self):
        self.git("rm", "--cached", "orders.py")
        record = self.record(checked=["orders.py"],
                             findings=[issue(layer="staged", side="old"),
                                       issue(layer="worktree", target="工作区替代文件")])
        report = self.run_review(record)
        self.assertIn("已查 1/1", report)
        self.assertIn("暂存区，旧侧", report)
        self.assertIn("工作区，新侧", report)
        self.run_review(dict(record, findings=[issue()]), error="layer")

    def test_malformed_json_never_outputs_a_report(self):
        path = self.root.parent / "bad.json"
        path.write_text("{")
        self.run_review({}, path, error="无法交付")
