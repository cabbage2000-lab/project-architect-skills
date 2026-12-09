import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_governance_report import candidate, check, report_record


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/project-architect-skills/scripts"
SAMPLE = ROOT / "docs/examples/order-handover/project"
REPORT = Path("docs/project-architect-report.md")
INPUTS = ["orders.py", "reconcile.py", "order_csv.py"]


def unit(name):
    return {"check": "行为验证", "unit": name}


def case(target, entry, result, observed):
    return {**unit(entry), "target": target, "operation": f"python3 -B {entry}",
            "expected": target, "observed": observed, "result": result}


class RoundRecheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        shutil.copytree(SAMPLE, self.root, dirs_exist_ok=True)
        self.reconcile = self.root / "reconcile.py"
        self.correct = self.reconcile.read_text(encoding="utf-8")
        self.broken = self.correct.replace('== "settled"', '!= "settled"')

    def cli(self, script, *args, record=None, ok=True):
        output = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *args], cwd=self.root,
                                input=json.dumps(record), text=True, capture_output=True)
        if ok:
            self.assertEqual(output.returncode, 0, output.stderr)
            return output.stdout
        self.assertEqual((output.returncode, output.stdout), (2, ""), output.stderr)
        return output.stderr

    def workspace(self):
        return self.cli("governance_plan.py", "--workspace", *INPUTS).strip()

    def measure(self):
        cases = []
        for entry, target, expected in (("orders.py", "下载含全部订单", ["A1", "A2"]),
                                        ("reconcile.py", "对账只含已结算订单", ["A1"])):
            stdout = subprocess.check_output([sys.executable, "-B", entry], cwd=self.root, text=True)
            actual = [row["order_id"] for row in csv.DictReader(io.StringIO(stdout))]
            cases.append(case(target, entry, "通过" if actual == expected else "未通过", str(actual)))
        return cases

    def plan(self, cases, candidates=(), **kwargs):
        units = list(dict.fromkeys(row["unit"] for row in cases))
        results = []
        for entry in units:
            seen = {row["result"] for row in cases if row["unit"] == entry}
            verdict = "未通过" if "未通过" in seen else ("待确认" if "待验证" in seen else "通过")
            results.append({**unit(entry), "status": "部分已查" if "待验证" in seen else "已查",
                            "verdict": verdict, "reason": "有用例缺少验证条件"})
        raw = {"coverage": {"selected": [unit(entry) for entry in units], "results": results},
               "mode": "execute", "candidates": list(candidates),
               "inspection": {**json.loads(self.cli("governance_plan.py", "--workspace", *INPUTS, "--json")),
                              "cases": cases}, **kwargs}
        return json.loads(self.cli("governance_plan.py", "--preview", "--json", record=raw))

    def fix(self, cases, extras=()):
        item = candidate(cases[1]["target"], "修正对账筛选")
        item["evidence"] = ["reconcile.py"]
        return self.plan(cases, [item, *extras])["plan"]

    def record(self, plan, reviews=(), final=None):
        record = report_record(reviews=reviews, entries=[])
        record.update(plan=plan, guide_limit="从公开的 CLI 入口验收。", audit=["## 订单导出检查"],
                      summary=[{"check": "行为验证", "detail": "已核对订单编号。"}])
        if final is not None:
            record["final_check"] = {"workspace": self.workspace(), "cases": final}
        return record

    def review(self, target, observed):
        return {"target": target, "kind": "code", "status": "通过", "changes": "恢复已结算订单筛选。",
                "checks": [check("structure", "读取 reconcile.py", "仅保留 settled", self.correct.splitlines()[-2]),
                           check("behavior", "运行对账导出", "仅 A1", observed)]}

    def report(self, record, *args, ok=True):
        return self.cli("governance_report.py", *args, record=record, ok=ok)

    def first_round(self, extras=()):
        self.reconcile.write_text(self.broken, encoding="utf-8")
        before = self.measure()
        plan = self.fix(before, extras)
        self.reconcile.write_text(self.correct, encoding="utf-8")
        after = self.measure()
        self.assertEqual((before[1]["result"], after[1]["result"]), ("未通过", "通过"))
        return self.record(plan, [self.review(after[1]["target"], after[1]["observed"])], after)

    def test_real_entry_fix_repeat_save_and_reintroduce_on_same_sample(self):
        record = self.first_round()
        summary = self.report(record, "--summary")
        self.assertIn("已修复 1 项", summary.splitlines()[0])
        self.assertNotIn("需修复表中问题", summary)
        initial = self.report(record).split("## 初检结果")[1]
        self.assertIn("❌ 未通过", initial)
        self.assertEqual(self.report(record, "--write").strip(), str(REPORT))
        self.assertEqual(self.report(record, "--summary"), summary)
        state = json.loads(self.cli("governance_plan.py", "--previous"))
        self.assertNotEqual(state["workspace"], state["initial_workspace"])
        self.assertEqual(self.cli("governance_plan.py", "--workspace", *state["files"]).strip(), state["workspace"])
        self.assertEqual([row["verdict"] for row in state["coverage"]["results"]], ["通过", "通过"])
        self.assertEqual(state["cases"][1]["decision"], "已修复")
        self.assertEqual(json.loads(self.report(record, "--state")), state)

        unchanged = (self.root / REPORT).read_bytes()
        stale_item = record["plan"]["candidates"][0]
        packet = self.plan(self.measure(), [stale_item])
        self.assertEqual(packet["plan"]["candidates"], [])
        self.assertNotIn("同意治理", packet["markdown"])
        repeat = self.record(packet["plan"])
        self.assertIn("上轮修复仍通过", self.report(repeat, "--summary"))
        self.assertEqual((self.root / REPORT).read_bytes(), unchanged)
        self.report(repeat, "--write")
        self.reconcile.write_text(self.broken, encoding="utf-8")
        reopened = self.plan(self.measure(), [stale_item])
        self.assertEqual([item["target"] for item in reopened["plan"]["candidates"]], [stale_item["target"]])
        self.assertIn("旧问题复发，原项重开", self.report(self.record(reopened["plan"]), "--summary"))

    def test_final_failure_or_missing_replay_cannot_be_closed_by_an_earlier_pass(self):
        record = self.first_round()
        self.reconcile.write_text(self.broken, encoding="utf-8")
        record["final_check"] = {"workspace": self.workspace(), "cases": self.measure()}
        state = json.loads(self.report(record, "--state"))
        self.assertEqual(state["cases"][1]["decision"], "未修好")
        self.assertIn("未修好 1 项", self.report(record, "--summary").splitlines()[0])
        record["guide"] = [{"target": state["cases"][1]["target"]}]
        self.assertIn("guide[0].target", self.report(record, "--write", ok=False))
        record["guide"] = []
        record["final_check"]["cases"].pop(0)
        self.assertIn("缺少初检用例", self.report(record, "--write", ok=False))
        record.pop("final_check")
        self.assertIn("final_check", self.report(record, "--summary", ok=False))
        self.assertFalse((self.root / REPORT).exists())

    def test_evidence_distinguishes_miss_regression_new_scope_and_unknown(self):
        old = self.first_round()
        self.report(old, "--write")
        prior = json.loads(self.report(old, "--state"))
        before = {"workspace": prior["initial_workspace"], "result": "未通过", "observed": "旧副本缺列"}
        after = {"workspace": prior["workspace"], "result": "未通过", "observed": "交付副本缺列"}
        base = self.measure()
        cases = [*base,
                 {**case("核对币种", "orders.py", "未通过", "缺列"), "comparison": {"initial": before}},
                 {**case("核对逗号", "orders.py", "未通过", "拆列"),
                  "repair_evidence": "在隔离副本仅撤回修复的 CSV 写入改动后，列数恢复。",
                  "comparison": {"initial": {**before, "result": "通过", "observed": "原副本列数正确"}, "delivered": after}},
                 case("核对小数", "orders.py", "未通过", "精度变化"),
                 case("历史协议", "archive.py", "未通过", "旧表头缺列")]
        record = self.record(self.plan(cases, mode="inspect")["plan"])
        summary = self.report(record, "--summary")
        for target, source in (("核对币种", "上轮漏检"), ("核对逗号", "修复引入回归"),
                               ("历史协议", "本次首次覆盖该入口"), ("核对小数", "来源待确认")):
            self.assertIn(f"{target} | 需修复 | {source}", summary)
        self.assertIn("旧副本缺列", summary)
        record["plan"]["inspection"]["cases"][2]["comparison"]["initial"]["workspace"] = "不同的快照"
        self.assertIn("comparison.workspace", self.report(record, "--summary", ok=False))

    def test_partial_approval_deferred_optional_and_unknown_survive_a_read_only_round(self):
        self.reconcile.write_text(self.broken, encoding="utf-8")
        cases = self.measure()
        blocked = case("退款回放", "orders.py", "待验证", "还没有退款样本。")
        optional = {**candidate("简化函数名", "缩短函数名"), "status": "可选优化"}
        pending = {**candidate(blocked["target"], "定义退款样本"), "status": "待确认"}
        plan = self.fix([*cases, blocked], [optional, pending])
        saved = self.record(plan, [{"target": cases[1]["target"], "status": "暂缓", "reason": "用户本轮暂缓。"}],
                            [*cases, blocked])
        self.report(saved, "--write")
        repeated_plan = self.fix([*cases, blocked], [optional, pending])
        self.assertEqual(repeated_plan["candidates"][0]["status"], "暂缓")
        preview = self.report(self.record(repeated_plan), "--summary")
        for label in ("上轮暂缓", "暂缓 1 项", "待确认 1 项", "可选优化 1 项"):
            self.assertIn(label, preview)
        partial = self.record(self.plan([cases[0]], mode="inspect")["plan"])
        summary = self.report(partial, "--summary")
        self.assertIn("本次范围外", summary)
        self.assertIn("上次记录为暂缓", summary)
        self.report(partial, "--write")
        resumed = {**plan["candidates"][0], "resume": True}
        packet = self.plan([*cases, blocked], [resumed])
        self.assertEqual(packet["plan"]["candidates"][0]["status"], "可执行")

    def test_newly_unblocked_case_runs_before_delivery_and_regression_is_visible(self):
        record = self.first_round()
        plan = record["plan"]
        delayed = case("空单仍有表头", "orders.py", "待验证", "初检时依赖阻塞")
        plan["inspection"]["cases"].append(delayed)
        plan["coverage"]["results"][0].update(status="部分已查", verdict="待确认", reason="空单未运行")
        final = record["final_check"]
        final["cases"].append({"target": delayed["target"], "result": "未通过", "observed": "空单输出零字节"})
        final["cases"][0].update(result="未通过", observed="第二笔下载订单消失",
                                 repair_evidence="在隔离副本撤回本项筛选后，下载恢复第二笔。")
        final["results"] = [{**unit("orders.py"), "status": "已查", "verdict": "未通过"},
                            {**unit("reconcile.py"), "status": "已查", "verdict": "通过"}]
        state = json.loads(self.report(record, "--state"))
        self.assertEqual([row["decision"] for row in state["cases"]], ["需修复", "已修复", "需修复"])
        summary = self.report(record, "--summary")
        self.assertIn("修复引入回归", summary)
        self.assertIn("原先受阻，本次确认", summary)
        self.assertNotIn("覆盖尚不完整", summary)
        del final["cases"][0]["repair_evidence"]
        self.assertIn("收尾发现差异，来源待确认", self.report(record, "--summary"))

    def test_guide_replay_limits_clean_conclusion_in_current_round(self):
        record = self.record(self.plan(self.measure(), mode="inspect")["plan"])
        record["guide"] = [{"task": "调整客户列", "entry": "orders.py", "callers": "订单下载",
                            "evidence": ["orders.py"], "checks": ["运行下载并核对表头。"]}]
        replay = {"task": "调整金额列", "guide_task": "调整客户列", "status": "待确认",
                  "reason": "接手者尚未重放"}
        record["guide_replay"] = replay
        for status in ("待确认", "未通过"):
            if status == "未通过":
                replay.update(status=status, reason="误改归档表头", reviewer="独立接手者", independent=True,
                              operation="执行归档命令", observed="旧表头有变化", evidence=["archive.py"])
            for final in (False, True):
                with self.subTest(status=status, final=final):
                    if final:
                        record["final_check"] = {"workspace": self.workspace(), "cases": self.measure()}
                    else:
                        record.pop("final_check", None)
                    summary = self.report(record, "--summary")
                    self.assertIn("维护导读独立复验" + status, summary)
                    self.assertIn(replay["reason"], summary)
                    self.assertNotIn("暂无需要修复的问题", summary)
        del record["guide_replay"]
        self.assertIn("本轮暂无需要修复的问题", self.report(record, "--summary"))

    def test_legacy_and_manual_history_never_claims_a_verified_final_state(self):
        record = self.first_round()
        del record["plan"]["inspection"], record["final_check"]
        self.assertIn("交付状态待验证", self.report(record, "--summary"))
        self.assertNotIn("需修复表中问题", self.report(record, "--summary"))
        self.report(record, "--write")
        self.assertIsNone(json.loads(self.cli("governance_plan.py", "--previous")))
        path = self.root / REPORT
        path.write_text("手工报告\n", encoding="utf-8")
        new = self.first_round()
        self.assertEqual(self.report(new, "--write"), self.report(new))
        self.assertIn("本轮建立基线", self.report(new, "--summary"))
        self.assertEqual(path.read_text(encoding="utf-8"), "手工报告\n")
        self.assertIsNone(json.loads(self.cli("governance_plan.py", "--previous")))

    def test_previous_version_is_pinned_before_approval_and_retry_is_idempotent(self):
        record = self.first_round()
        competing = self.record(self.plan(self.measure(), mode="inspect")["plan"])
        self.report(record, "--write")
        path = self.root / REPORT
        published = path.read_bytes()
        self.assertEqual(self.report(record, "--write").strip(), str(REPORT))
        self.assertEqual(self.report(competing, "--write"), self.report(competing))
        self.assertEqual(path.read_bytes(), published)

    def test_edit_between_final_replay_and_delivery_requires_a_current_observation(self):
        record = self.first_round()
        self.reconcile.write_text(self.broken, encoding="utf-8")
        for output in ("--summary", "--write", "--state"):
            self.assertIn("验收文件在取证后已变化", self.report(record, output, ok=False))
        self.assertFalse((self.root / REPORT).exists())

    def test_final_snapshot_keeps_initial_files_and_allows_new_consumers(self):
        record = self.first_round()
        final = record["final_check"]
        def snapshot(files):
            return json.loads(self.cli("governance_plan.py", "--workspace", *files, "--json"))

        final.update(snapshot(["orders.py"]))
        self.reconcile.write_text(self.broken, encoding="utf-8")
        self.assertEqual(self.measure()[1]["result"], "未通过")
        for mode in ("--summary", "--state", "--write"):
            self.assertIn("reconcile.py", self.report(record, mode, ok=False))
        self.assertFalse((self.root / REPORT).exists())
        self.reconcile.write_text(self.correct, encoding="utf-8")
        final.update(snapshot([*INPUTS, "archive.py"]))
        state = json.loads(self.report(record, "--state"))
        self.assertEqual(set(state["files"]), {*INPUTS, "archive.py"})
        final["workspace"] = "工作区说明"
        self.assertIn("签名", self.report(record, "--write", ok=False))

    def test_deferred_decision_survives_an_intervening_unavailable_sample(self):
        self.reconcile.write_text(self.broken, encoding="utf-8")
        cases = self.measure()
        item = {**candidate(cases[1]["target"], "修正筛选"), "status": "暂缓", "evidence": ["reconcile.py"]}
        self.report(self.record(self.plan(cases, [item], mode="inspect")["plan"]), "--write")
        blocked = [cases[0], {**cases[1], "result": "待验证", "observed": "本轮没有样本"}]
        self.report(self.record(self.plan(blocked, mode="inspect")["plan"]), "--write")
        plan = self.fix(cases)
        self.assertEqual(plan["candidates"][0]["status"], "暂缓")
        self.assertIn("上轮暂缓", self.report(self.record(plan), "--summary"))

    def test_workspace_includes_contents_of_new_files_independent_of_argument_order(self):
        files = ["untracked.txt", "reconcile.py"]
        first = self.cli("governance_plan.py", "--workspace", *files)
        path = self.root / files[0]
        path.write_text("a", encoding="utf-8")
        second = self.cli("governance_plan.py", "--workspace", *files)
        self.assertNotEqual(first, second)
        self.assertEqual(second, self.cli("governance_plan.py", "--workspace", *reversed(files)))
        path.write_text("b", encoding="utf-8")
        self.assertNotEqual(second, self.cli("governance_plan.py", "--workspace", *files))

    def test_new_caller_can_be_reported_at_closeout_without_extending_write_scope(self):
        record = self.first_round()
        final = record["final_check"]
        final["added"] = [{**unit("archive.py"), "reason": "修改共享写入器时发现历史消费者"}]
        final["cases"].append(case("归档保留原表头", "archive.py", "未通过", "金额列改名"))
        final["results"] = [{**unit(entry), "status": "已查", "verdict": verdict}
                            for entry, verdict in (("orders.py", "通过"), ("reconcile.py", "通过"), ("archive.py", "未通过"))]
        state = json.loads(self.report(record, "--state"))
        self.assertEqual(state["cases"][-1]["decision"], "需修复")
        self.assertEqual(len(record["plan"]["candidates"]), 1)
        self.assertIn("归档保留原表头", self.report(record, "--summary"))

    def test_rerun_of_delivered_version_can_reopen_an_incorrect_closure(self):
        first = self.first_round()
        self.report(first, "--write")
        previous = json.loads(self.cli("governance_plan.py", "--previous"))
        self.reconcile.write_text(self.broken, encoding="utf-8")
        now = self.measure()
        now[1]["comparison"] = {"delivered": {"workspace": previous["workspace"], "result": "未通过",
                                              "observed": "在保存的交付副本重放相同样例，仍含 A2"}}
        summary = self.report(self.record(self.plan(now, mode="inspect")["plan"]), "--summary")
        self.assertIn("上轮未修好，原项重开", summary)
        self.assertIn("仍含 A2", summary)
