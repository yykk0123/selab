"""Lab four boundary regressions and bottom-up integration."""

import unittest

from hezhang.common import DomainError, money, split_amount, timestamp
from hezhang.export_service import ExportService
from tests.support import ServiceCase


class BoundaryTests(unittest.TestCase):
    def test_timestamp_underflow(self):
        with self.assertRaises(DomainError):
            timestamp("0001-01-01T00:00:00+08:00")

    def test_timestamp_overflow(self):
        with self.assertRaises(DomainError):
            timestamp("9999-12-31T23:59:59-08:00")

    def test_ratio_exponent_overflow(self):
        with self.assertRaises(DomainError):
            split_amount(100, ["a"], "ratio", {"a": "1e1000000"})

    def test_money_boundaries(self):
        for value, expected in [("0.01", 1), ("1", 100), ("999999999.99", 99999999999)]:
            with self.subTest(value=value):
                self.assertEqual(money(value), expected)
        for value in [None, False, "", "-0.01", "0", "1.001", "NaN", "Infinity", "1000000000"]:
            with self.subTest(value=value), self.assertRaises(DomainError):
                money(value)
        self.assertEqual(money("0", True), 0)

    def test_split_modes(self):
        self.assertEqual(split_amount(1, ["a", "b"]), {"a": 1, "b": 0})
        self.assertEqual(split_amount(100, ["a"], "custom", {"a": "1"}), {"a": 100})
        self.assertEqual(split_amount(100, ["a"], "ratio", {"a": 100}), {"a": 100})
        for mode, values in [
            ("ratio", {"a": -1}),
            ("ratio", {"a": "abc"}),
            ("ratio", {"a": "NaN"}),
            ("ratio", {}),
            ("custom", {"a": "0.99"}),
            ("other", {"a": 1}),
        ]:
            with self.subTest(mode=mode, values=values), self.assertRaises(DomainError):
                split_amount(100, ["a"], mode, values)


class WorkflowTests(ServiceCase):
    def test_surrogate_password(self):
        with self.assertRaises(DomainError):
            self.auth.register("unicode", "\ud800" + "password")
        with self.assertRaises(DomainError):
            self.auth.login("admin", "\ud800")

    def test_bottom_up_workflow(self):
        # Real SQLite -> auth -> ledger -> expense -> settlement -> query -> export.
        token = self.auth.login("admin", "password-a")
        self.assertEqual(self.auth.authenticate(token), self.admin)
        expense = self.submit()
        debt = self.settlements.list_debts(self.member, self.ledger)[0]
        self.assertEqual(debt["expense_id"], expense)
        payment = self.settlements.pay(self.member, debt["id"], "50", "integration-pay")
        self.settlements.confirm(self.admin, payment, True, "到账", "integration-confirm")
        self.assertEqual(self.settlements.list_debts(self.member, self.ledger)[0]["remaining"], 0)
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 10000)
        result = ExportService(self.repo).debts(
            self.admin, self.ledger, self.path.parent / "debts.csv"
        )
        self.assertEqual(result["rows"], 1)
        self.assertIn("0.00", (self.path.parent / "debts.csv").read_text(encoding="utf-8-sig"))
