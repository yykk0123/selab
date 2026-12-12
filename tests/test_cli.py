"""Simulated terminal users exercise commands through authentication."""

from unittest.mock import patch

from hezhang.cli import Console
from hezhang.common import AccessDenied
from tests.support import ServiceCase


class ConsoleTests(ServiceCase):
    def test_user_login_search_payment_and_logout(self):
        self.submit()
        console = Console(self.repo)
        with patch("hezhang.cli.getpass", return_value="password-b"):
            self.assertEqual(console.dispatch("login member"), "登录成功")
        console.dispatch(f"use {self.ledger}")
        self.assertEqual(len(console.dispatch("expenses")), 1)
        debt = console.dispatch("debts")[0]
        payment_id = console.dispatch(f"retry cli-pay pay {debt['id']} 10")
        self.assertEqual(console.dispatch(f"retry cli-pay pay {debt['id']} 10"), payment_id)
        self.assertEqual(console.dispatch("statement")["payable"], 5000)
        console.dispatch("logout")
        with self.assertRaises(AccessDenied):
            console.dispatch("debts")

    def test_reader_command_enforces_service_permissions(self):
        console = Console(self.repo)
        with patch("hezhang.cli.getpass", return_value="password-c"):
            console.dispatch("login reader")
        console.dispatch(f"use {self.ledger}")
        self.assertEqual(console.dispatch("expenses"), [])
        with patch("builtins.input", return_value="{}"), self.assertRaises(AccessDenied):
            console.dispatch("submit")
