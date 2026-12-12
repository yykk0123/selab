"""Real independent connections exercise critical SQLite write races."""

from concurrent.futures import ThreadPoolExecutor

from hezhang.common import Conflict
from hezhang.database import Repository
from hezhang.expense_service import ExpenseService
from tests.support import ServiceCase


class ConcurrencyTests(ServiceCase):
    def concurrent_submit(self, request):
        with Repository(self.path) as repository:
            return ExpenseService(repository).submit(
                self.admin, self.ledger, self.data("60"), request
            )

    def test_budget_boundary_serialized(self):
        self.ledgers.category(self.admin, self.ledger, "餐饮", "100", None, "budget")
        with ThreadPoolExecutor(max_workers=2) as pool:
            identifiers = list(pool.map(self.concurrent_submit, ["a", "b"]))
        statuses = [self.expenses.get_data(value)["status"] for value in identifiers]
        self.assertCountEqual(statuses, ["APPROVED", "PENDING"])
        pending = [
            self.expenses.get_data(value)
            for value in identifiers
            if self.expenses.get_data(value)["status"] == "PENDING"
        ][0]
        self.assertIn("OVER_BUDGET", pending["reasons"])

    def test_concurrent_retry_has_one_result(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            identifiers = list(pool.map(self.concurrent_submit, ["same"] * 4))
        self.assertEqual(len(set(identifiers)), 1)
        self.assertEqual(len(self.queries.expenses(self.admin, self.ledger)), 1)
        self.assertEqual(len(self.settlements.list_debts(self.admin, self.ledger)), 1)

    def test_competing_reviews_have_one_winner(self):
        expense = self.submit("600")

        def review(approve):
            try:
                with Repository(self.path) as repository:
                    ExpenseService(repository).review(
                        self.admin, expense, approve, "并发审核", 1, str(approve)
                    )
                return "success"
            except Conflict:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(review, [True, False]))
        self.assertCountEqual(results, ["success", "conflict"])
