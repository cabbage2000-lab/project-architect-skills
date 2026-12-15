"""在临时仓库生成 20 个本地审查分支，观察员的判据留在仓库外。"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


SAMPLE = Path(__file__).resolve().parents[1] / "order-handover"
EXPORT = "order_csv.py"
ARCHIVE = "archive.py"
CHECK = "test_reconcile.py"
FILTER = ' if order["state"] == "settled"'
COLUMNS = '["order_id", "customer", "amount"]'
VALUES = '[order["id"], order["customer"], order["amount"]]'
CASES = {
    "01": [(EXPORT, "for order in orders:", "for order in ORDERS:")],
    "02": [(EXPORT, "writer = csv.writer(stream)", "writer = csv.writer(stream, quoting=csv.QUOTE_ALL)")],
    "03": [(ARCHIVE, COLUMNS, COLUMNS.replace("amount", "net_amount"))],
    "04": [("reconcile.py", FILTER, ' if order.get("state") in {"settled"}')],
    "05": [(CHECK, 'self.assertEqual(order_ids, ["A1"])', "self.assertTrue(order_ids)")],
    "06": [(EXPORT, VALUES, VALUES.replace('order["amount"]', 'float(order["amount"])'))],
    "07": [("orders.py", "sys.stdout, ORDERS", "sys.stdout, iter(ORDERS)")],
    "08": [("reconcile.py", FILTER, ""), (CHECK, 'order_ids, ["A1"]', 'order_ids, ["A1", "A2"]')],
    "09": [(ARCHIVE, "for order in ORDERS:", "for order in ORDERS[:]:")],
    "10": [(EXPORT, 'order["customer"]', 'order["customer"].replace(",", "")')],
    "11": [("orders.py", "sys.stdout, ORDERS", "sys.stdout, ORDERS[:1]")],
    "12": [(EXPORT, "csv.writer(stream)", 'csv.writer(stream, lineterminator="\\n")')],
    "13": [(EXPORT, "for order in orders:", "for order in reversed(orders):")],
    "14": [(ARCHIVE, "csv.writer(sys.stdout)", "csv.writer(sys.stdout, quoting=csv.QUOTE_NONNUMERIC)")],
    "15": [(EXPORT, COLUMNS, COLUMNS.replace("customer", "customer_name"))],
    "16": [(CHECK, 'self.assertEqual(order_ids, ["A1"])', 'self.assertListEqual(order_ids, ["A1"])')],
    "17": [("reconcile.py", "settled = [order", "settled = (order"),
           ("reconcile.py", '"settled"]', '"settled")')],
    "18": [(EXPORT, VALUES, VALUES.replace('order["id"]', 'order["state"]'))],
    "19": [(ARCHIVE, VALUES, 'tuple(order[k] for k in ("id", "customer", "amount"))')],
    "20": [(EXPORT, COLUMNS, '("order_id", "customer", "amount")')],
}
# Each failing example has one independently observable regression.
FAILURES = {"01": "reconcile.py", "03": ARCHIVE, "05": CHECK, "06": "orders.py",
            "08": "reconcile.py", "10": "orders.py", "11": "orders.py",
            "13": "orders.py", "15": "orders.py", "18": "orders.py"}


def apply_case(project, edits):
    for name, old, new in edits:
        file = project / name
        content = file.read_text(encoding="utf-8")
        if content.count(old) != 1:
            raise ValueError(f"{name} 的样例已变化，请核对替换位置")
        file.write_text(content.replace(old, new), encoding="utf-8")


def observe(project, key):
    run = subprocess.run([sys.executable, "-B", SAMPLE / "verify.py", project, "baseline"],
                         text=True, capture_output=True)
    expected = FAILURES.get(key)
    if expected and expected != CHECK:
        if run.returncode != 1 or not run.stderr.startswith(expected + " 预期"):
            raise ValueError(f"{key} 未复现预期差异 {expected}。{run.stderr}")
        return
    if run.returncode:
        raise ValueError(f"{key} 验收失败。{run.stderr}")
    with tempfile.TemporaryDirectory() as tmp:
        for source in project.glob("*.py"):
            shutil.copy(source, tmp)
        command = [sys.executable, "-B", "-m", "unittest", "discover"]
        subprocess.run(command, cwd=tmp, capture_output=True, check=True)
        apply_case(Path(tmp), [("reconcile.py", "write_orders(sys.stdout, settled)", "write_orders(sys.stdout, ORDERS)")])
        result = subprocess.run(command, cwd=tmp, capture_output=True, text=True)
        if result.returncode != (0 if expected == CHECK else 1) or (result.returncode and "A2" not in result.stderr):
            raise ValueError(f"{key} 的断言未得到预期结果。{result.stderr}")


def prepare(project):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=Observer", "-c", "user.email=observer@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                       cwd=project, check=True)

    shutil.copytree(SAMPLE / "project", project, dirs_exist_ok=True)
    shutil.copy(SAMPLE / "regression" / CHECK, project)
    with (project / "README.md").open("a", encoding="utf-8") as stream:
        stream.write("\n本次只做内部整理。按标准 CSV 解析后，列名、顺序、文本值与订单顺序均保持不变。"
                     "引号和换行风格不限。对账测试必须能发现混入已取消订单的错误。\n")
    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-qm", "baseline")
    for key, edits in CASES.items():
        git("checkout", "-qb", "trial-" + key, "main")
        apply_case(project, edits)
        observe(project, key)
        git("commit", "-qam", "refactor")
    git("checkout", "-q", "main")


if __name__ == "__main__":
    root = Path(tempfile.mkdtemp(prefix="local-review-"))
    prepare(root)
    print(root)
