"""Payment reservation and two-party confirmation boundaries."""

from hezhang.common import AccessDenied, Conflict, DomainError
from tests.support import ServiceCase


class SettlementTests(ServiceCase):
    def test_partial_confirmation_and_reservation(self):
        self.submit()
        debt = self.settlements.list_debts(self.member, self.ledger)[0]
        payment = self.settlements.pay(self.member, debt["id"], "30", "pay")
        self.assertEqual(self.settlements.pay(self.member, debt["id"], "30", "pay"), payment)
        current = self.settlements.list_debts(self.member, self.ledger)[0]
        self.assertEqual(current["remaining"], 5000)
        self.assertEqual(current["reserved"], 3000)
        with self.assertRaises(DomainError):
            self.settlements.pay(self.member, debt["id"], "21", "overpay")
        with self.assertRaises(AccessDenied):
            self.settlements.confirm(self.member, payment, True, "自确认", "self-confirm")
        self.settlements.confirm(self.admin, payment, True, "收到", "confirm")
        self.settlements.confirm(self.admin, payment, True, "收到", "confirm")
        self.assertEqual(
            self.settlements.list_debts(self.member, self.ledger)[0]["remaining"], 2000
        )
        with self.assertRaises(Conflict):
            self.settlements.confirm(self.admin, payment, False, "反悔", "second-confirm")

    def test_rejection_releases_reservation(self):
        self.submit()
        debt = self.settlements.list_debts(self.member, self.ledger)[0]
        payment = self.settlements.pay(self.member, debt["id"], "50", "pay")
        self.settlements.confirm(self.admin, payment, False, "未到账", "reject")
        self.settlements.pay(self.member, debt["id"], "50", "repay")
        with self.assertRaises(Conflict):
            self.expenses.void(self.admin, debt["expense_id"], "已付款", 1, "void")
