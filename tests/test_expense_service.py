"""Expense review, immutable corrections and report correctness."""

from hezhang.common import AccessDenied, Conflict, DomainError
from tests.support import ServiceCase


class ExpenseTests(ServiceCase):
    def test_submit_replay_and_changed_payload(self):
        expense = self.submit()
        self.assertEqual(self.submit(), expense)
        with self.assertRaises(Conflict):
            self.submit("101")
        self.assertEqual(len(self.queries.expenses(self.admin, self.ledger)), 1)
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 10000)

    def test_all_review_reasons_once(self):
        self.ledgers.category(self.admin, self.ledger, "餐饮", None, "10", "unset")
        self.submit()
        expense = self.submit("110", "duplicate")
        detail = self.expenses.get_data(expense)
        self.assertEqual(detail["status"], "PENDING")
        self.assertIn("POTENTIAL_DUPLICATE", detail["reasons"])
        self.assertIn("LARGE_AMOUNT", detail["reasons"])
        self.assertIn("NO_BUDGET", detail["reasons"])
        self.expenses.review(self.admin, expense, True, "核实", 1, "approve")
        self.assertEqual(
            self.expenses.review(self.admin, expense, True, "核实", 1, "approve"), expense
        )
        with self.assertRaises(Conflict):
            self.expenses.review(self.admin, expense, False, "冲突", 1, "reject")

    def test_duplicate_time_boundary(self):
        expense = self.submit()
        self.repo.execute(
            "UPDATE expenses SET created_at = '2026-01-01T00:00:00+00:00' WHERE id = ?",
            (expense,),
        )
        data = self.expenses.validate(self.ledger, self.data("110"))
        at_boundary = self.expenses.reasons(self.ledger, data, "2026-01-01T00:05:00+00:00")
        outside = self.expenses.reasons(self.ledger, data, "2026-01-01T00:05:00.000001+00:00")
        self.assertIn("POTENTIAL_DUPLICATE", at_boundary)
        self.assertNotIn("POTENTIAL_DUPLICATE", outside)

    def test_reject_excluded_and_reader_review_denied(self):
        expense = self.submit("600")
        with self.assertRaises(AccessDenied):
            self.expenses.review(self.reader, expense, True, "越权", 1, "reader-review")
        self.expenses.review(self.admin, expense, False, "拒绝", 1, "reject")
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 0)
        self.assertEqual(self.settlements.list_debts(self.admin, self.ledger), [])

    def test_unpaid_amend_and_void_preserve_history(self):
        original = self.submit()
        replacement = self.expenses.amend(
            self.admin, original, self.data("200"), "金额错误", 1, "amend"
        )
        self.assertEqual(self.expenses.get_data(original)["status"], "CORRECTED")
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 20000)
        self.expenses.void(self.admin, replacement, "取消", 1, "void")
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 0)
        self.assertEqual(len(self.queries.detail(self.admin, original)["history"]), 1)

    def test_settled_adjustment_retains_payment_and_updates_statistics(self):
        original = self.submit()
        debt = self.settlements.list_debts(self.member, self.ledger)[0]
        payment = self.settlements.pay(self.member, debt["id"], "50", "pay")
        self.settlements.confirm(self.admin, payment, True, "收到", "confirm")
        adjustment = self.expenses.amend(self.admin, original, self.data("80"), "退款", 1, "adjust")
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 10000)
        self.expenses.review_adjustment(self.admin, adjustment, True, "核实退款", "review-adjust")
        self.assertEqual(self.queries.statistics(self.admin, self.ledger)["expense"], 8000)
        original_debt = self.repo.one("SELECT * FROM debts WHERE id = ?", (debt["id"],))
        self.assertEqual(original_debt["paid"], 5000)
        reverse = [
            row
            for row in self.settlements.list_debts(self.admin, self.ledger)
            if row["adjustment_id"] == adjustment
        ]
        self.assertEqual(reverse[0]["amount"], 1000)
        self.assertEqual(reverse[0]["debtor"], self.admin)
        with self.assertRaises(Conflict):
            self.expenses.review_adjustment(self.admin, adjustment, True, "重复", "again")

    def test_query_filters_and_foreign_category(self):
        self.submit()
        rows = self.queries.expenses(
            self.member, self.ledger, user_id=self.member, minimum="100", maximum="100"
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(self.queries.expenses(self.admin, self.ledger, minimum="101"), [])
        with self.assertRaises(DomainError):
            self.queries.expenses(self.admin, self.ledger, minimum="200", maximum="100")
        with self.assertRaises(DomainError):
            self.submit("200", "bad-category", category_id="nonexistent")

    def test_income_reports_and_reversed_obligation(self):
        self.submit("100", kind="INCOME")
        stats = self.queries.statistics(self.admin, self.ledger)
        self.assertEqual(stats["expense"], 0)
        self.assertEqual(stats["income"], 10000)
        debt = self.settlements.list_debts(self.admin, self.ledger)[0]
        self.assertEqual(debt["debtor"], self.admin)
        self.assertEqual(debt["creditor"], self.member)
