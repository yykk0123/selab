"""Online backup and actual restore with persistent request results."""

from hezhang.backup import BackupService
from hezhang.common import DomainError
from hezhang.database import Repository
from hezhang.expense_service import ExpenseService
from tests.support import ServiceCase


class BackupTests(ServiceCase):
    def test_backup_restore_and_restart_idempotency(self):
        expense = self.submit()
        backup = self.path.parent / "backup.db"
        restored = self.path.parent / "restored.db"
        counts = BackupService.create(self.repo, backup)
        self.assertEqual(counts["expenses"], 1)
        self.assertEqual(BackupService.restore(backup, restored), counts)
        with Repository(restored) as repository:
            service = ExpenseService(repository)
            self.assertEqual(
                service.submit(self.admin, self.ledger, self.data(), "submit"), expense
            )
            self.assertEqual(service.get_data(expense)["amount"], 10000)
        with self.assertRaises(DomainError):
            BackupService.restore(backup, restored)
        with self.assertRaises(DomainError):
            BackupService.create(self.repo, backup)
