"""放入接手者的订单项目后，由 unittest discover 运行。"""

import csv
import io
import subprocess
import sys
import unittest
from pathlib import Path


class ReconcileTests(unittest.TestCase):
    def test_exports_only_settled_orders(self):
        output = subprocess.check_output(
            [sys.executable, "-B", "reconcile.py"], cwd=Path(__file__).resolve().parent, text=True,
        )
        order_ids = [row["order_id"] for row in csv.DictReader(io.StringIO(output))]
        self.assertEqual(order_ids, ["A1"])
