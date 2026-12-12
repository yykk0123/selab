"""Reusable persistent-database fixture for integration tests."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hezhang.auth import AuthService
from hezhang.database import Repository
from hezhang.expense_service import ExpenseService
from hezhang.ledger_service import LedgerService
from hezhang.query_service import QueryService
from hezhang.settlement_service import SettlementService


class ServiceCase(unittest.TestCase):
    """Create four roles and a category in a real temporary SQLite file."""

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "test.db"
        self.repo = Repository(self.path)
        self.addCleanup(self.repo.close)
        self.auth = AuthService(self.repo)
        self.admin = self.auth.register("admin", "password-a")
        self.member = self.auth.register("member", "password-b")
        self.reader = self.auth.register("reader", "password-c")
        self.stranger = self.auth.register("stranger", "password-d")
        self.ledgers = LedgerService(self.repo)
        self.expenses = ExpenseService(self.repo)
        self.queries = QueryService(self.repo)
        self.settlements = SettlementService(self.repo)
        self.ledger = self.ledgers.create(self.admin, "旅行账本", "create")
        self.ledgers.invite(self.admin, self.ledger, self.member, "MEMBER", "invite-m")
        self.ledgers.invite(self.admin, self.ledger, self.reader, "READER", "invite-r")
        self.category = self.ledgers.category(
            self.admin, self.ledger, "餐饮", "1000", "500", "category"
        )

    def data(self, amount="100", **changes):
        """Return a complete expense paid by admin and shared with one member."""
        result = {
            "title": "午餐",
            "category_id": self.category,
            "amount": amount,
            "contributions": {self.admin: amount},
            "participants": [self.admin, self.member],
        }
        result.update(changes)
        return result

    def submit(self, amount="100", request="submit", **changes):
        return self.expenses.submit(self.admin, self.ledger, self.data(amount, **changes), request)
