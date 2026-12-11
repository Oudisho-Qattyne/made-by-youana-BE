from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from accounts.models import Role, User


class EnsureOwnerCommandTests(TestCase):
    def run_command(self, *args, **options):
        out = StringIO()
        call_command("ensure_owner", *args, stdout=out, **options)
        return out.getvalue()

    def test_creates_owner_with_defaults(self):
        self.run_command()

        user = User.objects.get(email="owner@madebyyouana.com")
        self.assertEqual(user.role, Role.ADMIN)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("Youana-Owner-2026!"))

    def test_is_idempotent(self):
        self.run_command()
        output = self.run_command()

        self.assertIn("already exists", output)
        self.assertEqual(User.objects.count(), 1)

    def test_reset_password_updates_existing_owner(self):
        self.run_command("--email", "boss@example.com", "--password", "first-pass-123")
        self.run_command(
            "--email", "boss@example.com",
            "--password", "second-pass-456",
            "--reset-password",
        )

        user = User.objects.get(email="boss@example.com")
        self.assertTrue(user.check_password("second-pass-456"))
