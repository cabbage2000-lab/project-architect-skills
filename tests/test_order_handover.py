import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


EXAMPLE = Path(__file__).resolve().parents[1] / "docs/examples/order-handover"


class OrderHandoverTests(unittest.TestCase):
    def verify(self, project, case):
        return subprocess.run([sys.executable, "-B", str(EXAMPLE / "verify.py"), str(project), case],
                              capture_output=True, text=True)

    def test_recipient_regression_is_discovered_and_rejects_cancelled_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            shutil.copytree(EXAMPLE / "project", project, dirs_exist_ok=True)
            command = [sys.executable, "-B", "-m", "unittest", "discover", "-v"]
            before = subprocess.run(command, cwd=project, text=True, capture_output=True)
            self.assertEqual(before.returncode, 0)
            self.assertIn("Ran 0 tests", before.stderr)
            source = EXAMPLE / "regression/test_reconcile.py"
            self.assertTrue(source.is_file(), "缺少可交给接手者的对账回归用例")
            shutil.copy(source, project)
            success = subprocess.run(command, cwd=project, text=True, capture_output=True)
            self.assertEqual(success.returncode, 0, success.stderr)
            self.assertIn("Ran 1 test", success.stderr)
            entry = project / "reconcile.py"
            original = entry.read_text()
            for wrong in (original.replace('== "settled"', '!= "settled"'),
                          original.replace('if order["state"] == "settled"', "")):
                with self.subTest(source=wrong):
                    entry.write_text(wrong)
                    failed = subprocess.run(command, cwd=project, text=True, capture_output=True)
                    self.assertEqual(failed.returncode, 1)
                    self.assertIn("A2", failed.stderr)
                    self.assertIn("FAIL:", failed.stderr)

    def test_baseline_and_each_adjacent_change_through_all_consumers(self):
        self.assertEqual(self.verify(EXAMPLE / "project", "baseline").returncode, 0)
        for case, old, new in (("A", "amount", "net_amount"), ("B", "customer", "customer_name")):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                project = Path(directory) / "orders"
                shutil.copytree(EXAMPLE / "project", project)
                self.assertNotEqual(self.verify(project, case).returncode, 0)
                header = '["order_id", "customer", "amount"]'
                for name in ("order_csv.py", "archive.py"):
                    file = project / name
                    file.write_text(file.read_text().replace(header, header.replace(old, new)))
                    result = self.verify(project, case)
                    if name == "order_csv.py":
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertEqual(result.returncode, 1)
                        self.assertIn("archive.py", result.stderr)
