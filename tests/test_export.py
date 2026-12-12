"""CSV exports preserve authorization and do not overwrite user files."""

import csv

from hezhang.common import AccessDenied, DomainError
from hezhang.export_service import ExportService
from tests.support import ServiceCase


class ExportTests(ServiceCase):
    def test_csv_escaping_and_overwrite(self):
        self.submit(title="=SUM(1,2)")
        exporter = ExportService(self.repo)
        path = self.path.parent / "expenses.csv"
        result = exporter.expenses(self.admin, self.ledger, path)
        self.assertEqual(result["rows"], 1)
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[1][1], "'=SUM(1,2)")
        with self.assertRaises(DomainError):
            exporter.expenses(self.admin, self.ledger, path)
        with self.assertRaises(AccessDenied):
            exporter.expenses(self.stranger, self.ledger, self.path.parent / "secret.csv")

    def test_removed_statement_is_personal(self):
        self.submit()
        self.ledgers.remove(self.admin, self.ledger, self.member, "移除", "remove")
        exporter = ExportService(self.repo)
        result = exporter.statement(self.member, self.ledger)
        self.assertEqual(result["payable"], 5000)
        self.assertEqual(result["receivable"], 0)
        with self.assertRaises(AccessDenied):
            exporter.statement(self.member, self.ledger, self.admin)
