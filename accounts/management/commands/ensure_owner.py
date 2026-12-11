"""Create the default shop owner on a fresh deploy.

Safe to run many times: if the account already exists it is left alone
(unless --reset-password is passed).
"""
import os

from django.core.management.base import BaseCommand

from accounts.models import Role, User

DEFAULT_EMAIL = "owner@madebyyouana.com"
DEFAULT_PASSWORD = "Youana-Owner-2026!"
DEFAULT_NAME = "Youana"


def _setting(name: str, default: str) -> str:
    value = os.environ.get(name)
    return value.strip() if value and value.strip() else default


class Command(BaseCommand):
    help = "Create the default shop owner account if it does not exist."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=None)
        parser.add_argument("--password", default=None)
        parser.add_argument("--name", default=None)
        parser.add_argument(
            "--reset-password",
            action="store_true",
            help="Set the password again on an existing owner account.",
        )

    def handle(self, *args, **options):
        email = (
            options["email"] or _setting("DJANGO_SUPERUSER_EMAIL", DEFAULT_EMAIL)
        ).lower()
        password = options["password"] or _setting(
            "DJANGO_SUPERUSER_PASSWORD", DEFAULT_PASSWORD
        )
        name = options["name"] or _setting("DJANGO_SUPERUSER_NAME", DEFAULT_NAME)

        user = User.objects.filter(email=email).first()

        if user and not options["reset_password"]:
            self.stdout.write(f"Owner already exists: {email}")
            return

        if user:
            user.set_password(password)
            user.display_name = user.display_name or name
            user.role = Role.ADMIN
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Owner password reset: {email}"))
            return

        User.objects.create_superuser(
            email=email,
            password=password,
            display_name=name,
        )
        self.stdout.write(self.style.SUCCESS(f"Owner created: {email}"))
