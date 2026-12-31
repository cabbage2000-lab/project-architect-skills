import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "skills/project-architect-skills"
SCRIPT = SKILL / "scripts/security_check.py"
AREAS = ("access", "input", "data", "secrets", "dependencies", "deployment", "tests")


def api_record():
    reference = (SKILL / "references/security-check.md").read_text(encoding="utf-8")
    return json.loads(reference.split("```json\n", 1)[1].split("\n```", 1)[0])


def offline_record():
    return {
        "selected": [{"check": "安全检查", "unit": "本地工具"}],
        "api": {"inventory": [], "complete": True, "detail": "仅提供本地命令。", "evidence": ["cli.py"]},
        "checks": {area: [{"status": "不适用", "detail": "仅打印固定文本。", "evidence": ["cli.py"]}]
                   for area in AREAS},
    }


class SecurityCheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def run_cli(self, data, *args, script=SCRIPT, error=None):
        result = subprocess.run([sys.executable, "-B", str(script), *args], cwd=self.root,
                                input=json.dumps(data, ensure_ascii=False), text=True, capture_output=True)
        if error is not None:
            self.assertEqual((result.returncode, result.stdout), (2, ""))
            self.assertIn(error, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
        return result.stdout

    def packet(self, record, verdict, coverage="已查"):
        result = json.loads(self.run_cli(record, "--json"))
        row, = result["results"]
        self.assertEqual((row["status"], row["verdict"]), (coverage, verdict))
        return result

    def test_documented_example_distinguishes_an_exemption_from_a_required_signature(self):
        record = api_record()
        report = self.packet(record, "未通过")["markdown"]
        self.assertEqual(report, self.run_cli(record))
        self.assertEqual(report.count("缺少请求验签"), 1)
        self.assertIn("| GET /info | 外部 → 外部 | 按约定豁免", report)
        self.assertIn("contract.md:2", report)
        self.assertIn("acceptance.md:3", report)
        self.assertIn("复核方法", report)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_common_control_and_exemption_can_cover_multiple_methods(self):
        record = api_record()
        api = record["api"]
        group = api["reviews"][1]
        group["actual"]["signature"] = "已落实"
        group["detail"] = "两个方法由同一网关按约定验签。"
        for field in ("impact", "level", "next", "verify"):
            del group[field]
        api["inventory"].append("PUT /notice")
        group["entries"].append("PUT /notice")
        report = self.packet(record, "通过")["markdown"]
        self.assertIn("四项均已核实 3 个", report)
        self.assertNotIn("缺少请求验签", report)

    def test_each_control_is_checked_independently(self):
        for field, issue in (("exposure", "超出约定开放范围"), ("authn", "缺少身份认证"),
                             ("authz", "缺少资源授权")):
            with self.subTest(field=field):
                record = api_record()
                review = record["api"]["reviews"][1]
                review["actual"]["signature"] = "已落实"
                if field == "exposure":
                    review["expected"][field] = "内部"
                else:
                    review["actual"][field] = "未落实"
                report = self.packet(record, "未通过")["markdown"]
                self.assertIn(issue, report)
                self.assertNotIn("缺少请求验签", report)

    def test_missing_contract_or_gateway_evidence_cannot_prove_a_signature_gap(self):
        for field in ("expected", "actual"):
            with self.subTest(field=field):
                record = api_record()
                review = record["api"]["reviews"][1]
                review[field]["signature"] = "待确认"
                review["next"] = "核对同版网关规则和契约"
                result = self.packet(record, "待确认", "部分已查")
                self.assertIn("请求验签待确认", result["results"][0]["reason"])
                self.assertNotIn("缺少请求验签", result["markdown"])

    def test_unknown_exposure_retains_an_independent_signature_finding(self):
        record = api_record()
        record["api"]["reviews"][1]["actual"]["exposure"] = "待确认"
        result = self.packet(record, "未通过", "部分已查")
        self.assertEqual(result["api_coverage"], {"complete": True, "total": 2, "verified": 1,
                                                  "pending": 1, "unchecked": 0, "failed": 1})
        self.assertIn("缺少请求验签", result["markdown"])
        self.assertIn("开放范围待确认", result["results"][0]["reason"])
        self.assertIn("四项均已核实 1 个，待确认 1 个", result["markdown"])

    def test_unchecked_entry_and_incomplete_inventory_both_limit_coverage(self):
        record = api_record()
        api = record["api"]
        api["reviews"].pop()
        missing = self.packet(record, "待确认", "部分已查")
        self.assertEqual(missing["api_coverage"]["unchecked"], 1)
        self.assertIn("POST /notice", missing["results"][0]["reason"])
        api["inventory"].pop()
        api.update(complete=False, next="补齐动态注册清单")
        self.assertIn("清单待补齐", self.packet(record, "待确认", "部分已查")["markdown"])
        api["inventory"].clear()
        api["reviews"].clear()
        self.packet(record, "待确认", "部分已查")
        del api["next"]
        self.run_cli(record, error="api.next")

    def test_offline_unit_still_checks_non_api_findings_and_missing_areas(self):
        record = offline_record()
        self.packet(record, "不适用")
        record["checks"]["input"] = [{"status": "范围内未发现", "detail": "使用固定文本。", "evidence": ["cli.py"]}]
        self.packet(record, "通过")
        del record["checks"]["tests"]
        pending = self.packet(record, "待确认", "部分已查")
        self.assertIn("安全回归验证未查", pending["results"][0]["reason"])
        record["checks"]["data"] = [{
            "status": "发现问题", "detail": "演示输出超出约定字段。", "level": "中",
            "evidence": ["cli.py:3"], "impact": "导出多余字段", "next": "仅保留所需列", "verify": "核对列名",
        }]
        self.assertIn("导出多余字段", self.packet(record, "未通过", "部分已查")["markdown"])

    def test_full_check_includes_api_even_when_all_other_areas_are_accounted_for(self):
        record = offline_record()
        del record["api"]
        self.packet(record, "待确认", "部分已查")
        record["api"] = api_record()["api"]
        self.packet(record, "未通过")
        self.packet({"selected": record["selected"]}, "未查", "未查")

    def test_invalid_entries_or_evidence_produce_no_partial_report(self):
        for field in ("basis", "detail", "evidence", "expected", "actual", "level", "impact", "next", "verify"):
            with self.subTest(field=field):
                record = api_record()
                del record["api"]["reviews"][1][field]
                self.run_cli(record, error=field)
        for entry in ("GET /info", "POST /unknown"):
            record = api_record()
            record["api"]["reviews"][1]["entries"].append(entry)
            self.run_cli(record, error="entries")
        record = api_record()
        record["api"]["inventory"].append("GET /info")
        self.run_cli(record, error="inventory")
        record = api_record()
        record["api"]["reviews"][1]["actual"]["signature"] = "大概有"
        self.run_cli(record, error="signature")
        record["api"]["reviews"][1]["actual"]["signature"] = "不适用"
        self.run_cli(record, error="signature")
        record = offline_record()
        record["checks"]["access"][0].update(status="待确认")
        self.run_cli(record, error="next")
        record["checks"]["access"][0].update(status="通过")
        self.run_cli(record, error="status")

    def test_sensitive_record_path_and_its_alias_are_rejected(self):
        private = self.root / ".env"
        private.write_text("placeholder")
        (self.root / "record.json").symlink_to(private)
        for name in (".env", "record.json"):
            self.run_cli({}, name, error="敏感配置")

    def test_governance_summary_combines_units_and_preserves_the_api_label(self):
        records = [offline_record(), api_record()]
        selected = [row for record in records for row in record["selected"]]
        selected.append({"check": "安全检查", "unit": "尚未交回的工具"})
        results = [json.loads(self.run_cli(record, "--json"))["results"][0] for record in records]
        data = {
            "plan": {"mode": "inspect", "candidates": [], "coverage": {"selected": selected, "results": results}},
            "summary": [{"check": "安全检查", "detail": "本地工具已查。"},
                        {"check": "api_security", "detail": "通知验签与约定不符。"}],
        }
        report = self.run_cli(data, "--summary", script=SCRIPT.with_name("governance_report.py"))
        self.assertIn("| 安全检查 | 待确认 |", report)
        self.assertIn("尚未交回的工具（未查）", report)
        self.assertIn("| API 暴露与访问控制 | ❌ 未通过 |", report)


if __name__ == "__main__":
    unittest.main()
