"""Permissions, lifecycle and membership restrictions."""

from hezhang.common import AccessDenied, Conflict, DomainError
from tests.support import ServiceCase


class LedgerTests(ServiceCase):
    def test_reader_and_stranger_cannot_write(self):
        for actor in (self.reader, self.stranger):
            with self.assertRaises(AccessDenied):
                self.expenses.submit(actor, self.ledger, self.data(), "forbidden")
        with self.assertRaises(AccessDenied):
            self.queries.statistics(self.stranger, self.ledger)

    def test_closed_ledger_allows_settlement(self):
        self.submit()
        debt = self.settlements.list_debts(self.member, self.ledger)[0]
        self.ledgers.change_status(self.admin, self.ledger, "CLOSED", "旅行结束", "close")
        with self.assertRaises(Conflict):
            self.submit("200", "closed-submit")
        with self.assertRaises(Conflict):
            self.ledgers.invite(self.admin, self.ledger, self.stranger, "MEMBER", "closed-invite")
        payment = self.settlements.pay(self.member, debt["id"], "10", "pay")
        self.settlements.confirm(self.admin, payment, True, "到账", "confirm")
        self.ledgers.change_status(self.admin, self.ledger, "OPEN", "继续", "open")
        self.submit("300", "reopened")

    def test_remove_retains_debt_and_limits_access(self):
        self.submit()
        debt = self.settlements.list_debts(self.member, self.ledger)[0]
        self.ledgers.remove(self.admin, self.ledger, self.member, "离队", "remove")
        with self.assertRaises(AccessDenied):
            self.queries.expenses(self.member, self.ledger)
        self.assertEqual(len(self.settlements.list_debts(self.member, self.ledger)), 1)
        self.settlements.pay(self.member, debt["id"], "50", "removed-pay")

    def test_leave_pending_and_debt_checks(self):
        self.submit()
        with self.assertRaises(Conflict):
            self.ledgers.leave(self.member, self.ledger, "leave-blocked")
        self.ledgers.leave(self.reader, self.ledger, "reader-leave")
        with self.assertRaises(AccessDenied):
            self.queries.members(self.reader, self.ledger)

    def test_only_admin_and_duplicate_invite(self):
        with self.assertRaises(Conflict):
            self.ledgers.leave(self.admin, self.ledger, "leave-admin")
        with self.assertRaises(Conflict):
            self.ledgers.invite(self.admin, self.ledger, self.member, "READER", "duplicate")
        with self.assertRaises(AccessDenied):
            self.ledgers.category(self.member, self.ledger, "test", "1", None, "cat")
        with self.assertRaises(DomainError):
            self.ledgers.category(self.admin, self.ledger, "test", "-1", None, "cat")
