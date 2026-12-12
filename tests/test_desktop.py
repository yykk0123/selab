"""Native desktop presentation and authenticated GUI service regression tests."""

import unittest
from unittest.mock import patch

from hezhang.application import Application
from hezhang.common import AccessDenied, DomainError
from hezhang.desktop import NAVIGATION, Desktop, display_money, review_reasons, tk
from tests.support import ServiceCase


class PresentationTests(unittest.TestCase):
    def test_currency_and_review_labels(self):
        self.assertEqual(display_money(1234), "¥ 12.34")
        self.assertIn("超出分类预算", review_reasons('["OVER_BUDGET", "LARGE_AMOUNT"]'))
        self.assertEqual(review_reasons([]), "无需人工审核")


class GuiServiceTests(ServiceCase):
    def test_authenticated_submit_and_state(self):
        app = Application(self.repo)
        token = self.auth.login("admin", "password-a")
        state = app.state(token, self.ledger)
        self.assertEqual(state["user"]["id"], self.admin)
        self.assertNotIn("password_hash", str(state))
        expense = app.mutate(
            token,
            "submit",
            {"ledger_id": self.ledger, "expense": self.data(), "request_id": "gui-submit"},
        )
        self.assertEqual(app.state(token, self.ledger)["expenses"][0]["id"], expense)
        self.assertEqual(
            app.mutate(
                token,
                "submit",
                {"ledger_id": self.ledger, "expense": self.data(), "request_id": "gui-submit"},
            ),
            expense,
        )

    def test_gui_reader_and_removed_access(self):
        app = Application(self.repo)
        token = self.auth.login("reader", "password-c")
        with self.assertRaises(AccessDenied):
            app.mutate(token, "submit", {"ledger_id": self.ledger, "expense": self.data()})
        self.submit()
        self.ledgers.remove(self.admin, self.ledger, self.member, "移除", "remove")
        member_token = self.auth.login("member", "password-b")
        state = app.state(member_token, self.ledger)
        self.assertNotIn("expenses", state)
        self.assertNotIn("statistics", state)
        self.assertEqual(len(state["debts"]), 1)

    def test_gui_invites_existing_username(self):
        app = Application(self.repo)
        token = self.auth.login("admin", "password-a")
        app.mutate(
            token,
            "invite",
            {
                "ledger_id": self.ledger,
                "username": "stranger",
                "role": "READER",
                "request_id": "gui-invite",
            },
        )
        self.assertEqual(self.ledgers.member(self.stranger, self.ledger)["role"], "READER")
        with self.assertRaises(DomainError):
            app.mutate(
                token,
                "invite",
                {
                    "ledger_id": self.ledger,
                    "username": "missing",
                    "role": "READER",
                    "request_id": "missing",
                },
            )


class NativeWindowTests(ServiceCase):
    """Run with a graphical display; skip explicitly if Tcl/Tk is unavailable."""

    def setUp(self):
        super().setUp()
        if tk is None:
            self.skipTest("Tkinter 未安装")
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"图形显示不可用：{exc}")
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.desktop = Desktop(self.root, self.repo)
        self.desktop.token = self.auth.login("admin", "password-a")
        self.desktop.ledger_id = self.ledger

    def test_all_nine_pages_build_real_widgets(self):
        expense = self.submit()
        self.desktop.refresh()
        for page, _label in NAVIGATION:
            with self.subTest(page=page):
                self.desktop.navigate(page)
                self.root.update_idletasks()
                self.assertTrue(self.desktop.content.winfo_children())
        self.desktop.current_detail = self.queries.detail(self.admin, expense)
        self.desktop.page = "detail"
        self.desktop.shell()
        self.root.update_idletasks()
        self.assertTrue(self.desktop.content.winfo_children())

    def test_readonly_and_removed_pages(self):
        self.submit()
        self.desktop.token = self.auth.login("reader", "password-c")
        self.desktop.refresh()
        self.assertFalse(self.desktop.writer())
        self.assertFalse(self.desktop.admin())
        self.ledgers.remove(self.admin, self.ledger, self.member, "移除", "remove")
        self.desktop.token = self.auth.login("member", "password-b")
        self.desktop.refresh()
        self.assertEqual(self.desktop.page, "settlement")
        self.root.update_idletasks()

    def test_modal_failure_preserves_form_and_success_refreshes(self):
        self.desktop.refresh()
        self.desktop.create_ledger()
        dialogs = [child for child in self.root.winfo_children() if isinstance(child, tk.Toplevel)]
        self.assertEqual(len(dialogs), 1)
        dialog = dialogs[0]

        def widgets(widget):
            for child in widget.winfo_children():
                yield child
                yield from widgets(child)

        descendants = list(widgets(dialog))
        entry = next(widget for widget in descendants if widget.winfo_class() == "TEntry")
        save = next(
            widget
            for widget in descendants
            if widget.winfo_class() == "TButton" and widget.cget("text") == "确认"
        )
        with patch("hezhang.desktop.messagebox.showerror") as error:
            save.invoke()
            error.assert_called_once()
        self.assertTrue(dialog.winfo_exists())
        entry.insert(0, "窗口创建的新账本")
        save.invoke()
        self.assertEqual(self.desktop.data["ledger"]["name"], "窗口创建的新账本")

    def test_native_expense_form_validates_and_saves(self):
        self.desktop.refresh()
        self.desktop.navigate("new")

        def widgets(widget):
            for child in widget.winfo_children():
                yield child
                yield from widgets(child)

        descendants = list(widgets(self.desktop.content))

        def labeled_entry(label):
            for widget in descendants:
                children = widget.winfo_children()
                if children and children[0].winfo_class() == "TLabel":
                    if children[0].cget("text") == label:
                        return next(child for child in children if child.winfo_class() == "TEntry")
            self.fail(f"Missing field: {label}")

        title = labeled_entry("账单名称")
        amount = labeled_entry("金额（元）")
        title.insert(0, "原生表单提交")
        amount.insert(0, "0")
        payer_row = next(
            widget
            for widget in descendants
            if widget.winfo_children()
            and widget.winfo_children()[0].winfo_class() == "TLabel"
            and widget.winfo_children()[0].cget("text") == "admin"
        )
        payer = next(
            child for child in payer_row.winfo_children() if child.winfo_class() == "TEntry"
        )
        payer.insert(0, "100")
        save = next(
            widget
            for widget in descendants
            if widget.winfo_class() == "TButton" and widget.cget("text") == "提交账单"
        )
        with patch("hezhang.desktop.messagebox.showerror") as error:
            save.invoke()
            error.assert_called_once()
        self.assertEqual(title.get(), "原生表单提交")
        self.assertEqual(self.queries.expenses(self.admin, self.ledger), [])
        amount.delete(0, "end")
        amount.insert(0, "100")
        save.invoke()
        self.assertEqual(self.desktop.page, "expenses")
        expenses = self.queries.expenses(self.admin, self.ledger)
        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0]["amount"], 10000)
        self.assertEqual(expenses[0]["title"], "原生表单提交")

    def test_sidebar_brand_fits_at_multiple_display_scales(self):
        for scaling in (1.0, 2.0, 2.5):
            with self.subTest(scaling=scaling):
                self.root.tk.call("tk", "scaling", scaling)
                self.root.geometry("1080x720")
                self.root.deiconify()
                self.desktop.refresh()
                self.root.update_idletasks()
                sidebar = self.root.winfo_children()[0]

                def descendants(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from descendants(child)

                labels = [
                    widget
                    for widget in descendants(sidebar)
                    if widget.winfo_class() == "Label"
                    and widget.cget("text") in ("合", "合账", "让每一笔共同开销更清楚")
                ]
                self.assertEqual(len(labels), 3)
                for label in labels:
                    self.assertGreaterEqual(label.winfo_width(), label.winfo_reqwidth())
                    self.assertGreaterEqual(label.winfo_height(), label.winfo_reqheight())
