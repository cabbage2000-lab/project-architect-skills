import json

from test_code_review import ReviewFixture, advice, issue, quality_checks


def replay(**updates):
    return {"target": issue()["target"], "status": "已解决", "mode": "run", "expected": "只导出 A1",
            "operation": "运行 orders.py", "observed": "只导出 A1", **updates}


class RecheckTests(ReviewFixture):
    def test_saved_advice_never_becomes_an_unresolved_defect(self):
        path = self.root.parent / "advice.json"
        self.run_review(self.record(quality_checks=quality_checks(), suggestions=[advice()]), "--save", path)
        saved = json.loads(path.read_text())
        self.assertEqual(saved["suggestions"][0]["target"], advice()["target"])
        self.orders.write_text(self.correct + "# local change\n")
        record = self.record(findings=[], rechecks=[replay()], quality_checks=quality_checks())
        report = self.run_review(record, "--previous", path)
        self.assertIn("已解决", report)
        self.assertNotIn(advice()["target"], report)
        self.assertNotIn("未复审", report)
        state = json.loads(self.run_review(record, "--previous", path, "--state"))
        self.assertEqual((state["open"], state["suggestions"]), ([], []))
        record["rechecks"] = [replay(target=advice()["target"])]
        self.run_review(record, "--previous", path, error="未知")

    def previous(self):
        return json.loads(self.run_review(self.record(), "--state"))

    def test_saved_state_round_trip_replays_clean_worktree_and_prevents_overwrite(self):
        path = self.root.parent / "review.json"
        initial = self.record()
        self.run_review(initial, "--save", path)
        original = path.read_bytes()
        self.run_review(initial, "--save", path, error="无法交付")
        self.assertEqual(path.read_bytes(), original)
        self.run_review(initial, "--save", self.root / "bad.json", error="目标仓库外")
        self.assertFalse((self.root / "bad.json").exists())
        self.orders.write_text(self.correct)
        result = self.record(findings=[], rechecks=[replay()])
        report = self.run_review(result, "--previous", path)
        self.assertIn("独立复审", report)
        self.assertIn("已解决", report)
        self.assertIn("运行 orders.py", report)
        state = self.run_review(result, "--previous", path, "--state")
        self.assertEqual(json.loads(state)["open"], [])

    def test_same_version_static_or_modified_expectation_cannot_close(self):
        prior = self.previous()
        record = self.record(findings=[], previous=prior, rechecks=[replay()])
        self.run_review(record, error="版本与上轮相同")
        self.orders.write_text(self.correct)
        record = self.record(findings=[], previous=prior)
        for check, reason in [(replay(mode="static"), "实跑"), (replay(expected="允许 A2"), "预期"),
                              (replay(observed=""), "observed"), (replay(target="其他"), "未知"),
                              (replay(status="通过"), "状态")]:
            with self.subTest(check=check):
                self.run_review(dict(record, rechecks=[check]), error=reason)
        self.run_review(dict(record, rechecks=[replay(), replay()]), error="重复")

    def test_omitted_issues_stay_open_and_new_findings_are_distinct(self):
        prior = self.previous()
        record = self.record(previous=prior, findings=[issue(target="格式变化", level="P2")])
        report = self.run_review(record)
        self.assertIn("未复审", report)
        self.assertIn("新增问题", report)
        state = json.loads(self.run_review(record, "--state"))
        self.assertEqual(len(state["open"]), 2)
        self.run_review(dict(record, findings=[issue()]), error="重复")
        self.orders.write_text(self.correct)
        followup = self.record(previous=state, findings=[], rechecks=[replay()])
        again = json.loads(self.run_review(followup, "--state"))
        self.assertEqual([row["target"] for row in again["open"]], ["格式变化"])

    def test_incomplete_rechecks_never_claim_independence_or_resolution(self):
        prior = self.previous()
        for status in ("部分解决", "仍存在", "待确认", "未复审"):
            with self.subTest(status=status):
                check = replay(status=status, observed="仍有 A2")
                record = self.record(previous=prior, findings=[], independent=False, rechecks=[check])
                report = self.run_review(record)
                self.assertIn("普通复核，独立复审待确认", report)
                self.assertIn(status, report)
                self.assertIn("未关闭", report)
                self.assertNotIn("已逐项验证", report)

    def test_independent_replay_can_close_after_an_intermediate_self_check(self):
        prior = self.previous()
        self.orders.write_text(self.correct)
        record = self.record(previous=prior, independent=False, findings=[], rechecks=[replay()])
        state = json.loads(self.run_review(record, "--state"))
        self.assertEqual(len(state["open"]), 1)
        self.assertEqual(state["rechecks"][issue()["target"]]["status"], "待确认")
        verified = dict(record, previous=state, independent=True, rechecks=[replay(operation="重新运行。")])
        self.assertNotIn("。。", self.run_review(verified))
        self.assertEqual(json.loads(self.run_review(verified, "--state"))["open"], [])

    def test_unreviewed_path_cannot_be_closed(self):
        prior = self.previous()
        self.orders.write_text(self.correct + "# edited\n")
        record = self.record(previous=prior, findings=[], rechecks=[replay()], checked=[],
                             unreviewed={"orders.py": "未打开"})
        self.run_review(record, error="路径未查")

    def test_head_range_cannot_recheck_another_branch(self):
        self.git("checkout", "-qb", "feature")
        self.git("commit", "-qam", "change")
        args = ("--range", "main...HEAD")
        prior = json.loads(self.run_review(self.record(*args), "--state"))
        self.git("checkout", "-qb", "other")
        self.run_review(self.record(*args, previous=prior, findings=[]), error="不匹配")

    def test_rejects_unrelated_scopes_and_invalid_history_before_writing(self):
        prior = self.previous()
        path = self.root.parent / "result.json"
        issue_list = prior["open"]
        for value, reason in [(None, "为空"), ({}, "格式"), (dict(prior, open=issue_list * 2), "重复"),
                              (dict(prior, scope=dict(prior["scope"], repository="other")), "不匹配")]:
            with self.subTest(reason=reason):
                self.run_review(self.record(previous=value), "--save", path, error=reason)
                self.assertFalse(path.exists())
        self.run_review(self.record("--staged", previous=prior, findings=[]), error="不匹配")
        self.git("checkout", "-qb", "different")
        self.run_review(self.record(previous=prior, findings=[]), error="不匹配")
