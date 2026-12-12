"""Identity and session lifecycle acceptance tests."""

from hezhang.common import AccessDenied, DomainError
from tests.support import ServiceCase


class AuthTests(ServiceCase):
    def test_login_logout_and_storage(self):
        token = self.auth.login("admin", "password-a")
        self.assertEqual(self.auth.authenticate(token), self.admin)
        user = self.repo.one("SELECT * FROM users WHERE id = ?", (self.admin,))
        self.assertNotEqual(user["password_hash"], "password-a")
        self.assertNotIn(token, str(self.repo.all("SELECT * FROM sessions")))
        self.auth.logout(token)
        with self.assertRaises(AccessDenied):
            self.auth.authenticate(token)

    def test_bad_password_unknown_user_and_policy(self):
        for username in ("admin", "missing"):
            with self.assertRaises(AccessDenied):
                self.auth.login(username, "wrong")
        with self.assertRaises(DomainError):
            self.auth.register("weak", "123")
        with self.assertRaises(DomainError):
            self.auth.register("admin", "password-e")

    def test_expired_session(self):
        token = self.auth.login("admin", "password-a")
        self.repo.execute("UPDATE sessions SET expires_at = '2000-01-01'")
        with self.assertRaises(AccessDenied):
            self.auth.authenticate(token)
