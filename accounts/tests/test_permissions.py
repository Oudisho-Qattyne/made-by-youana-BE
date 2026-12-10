from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import Role
from accounts.permissions import IsAdminRole, IsOwner, IsOwnerOrReadOnly, is_admin_user

User = get_user_model()


class FakeRequest:
    """Minimal stand-in; permission classes only read `.user` and `.method`."""

    def __init__(self, user, method="GET"):
        self.user = user
        self.method = method


class OwnedRecord:
    def __init__(self, customer):
        self.customer = customer


class PermissionTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com", password="a-strong-passphrase"
        )
        self.other = User.objects.create_user(
            email="other@example.com", password="a-strong-passphrase"
        )
        self.admin = User.objects.create_user(
            email="owner@example.com",
            password="a-strong-passphrase",
            role=Role.ADMIN,
        )
        self.record = OwnedRecord(self.customer)

    def test_is_admin_role_allows_only_the_owner(self):
        permission = IsAdminRole()
        self.assertTrue(
            permission.has_permission(FakeRequest(self.admin), None)
        )
        self.assertFalse(
            permission.has_permission(FakeRequest(self.customer), None)
        )
        self.assertFalse(permission.has_permission(FakeRequest(None), None))

    def test_is_admin_user_treats_staff_as_owner(self):
        staff = User.objects.create_user(
            email="staff@example.com",
            password="a-strong-passphrase",
            is_staff=True,
        )
        self.assertTrue(is_admin_user(staff))
        self.assertFalse(is_admin_user(self.customer))

    def test_is_owner_checks_the_record_owner(self):
        permission = IsOwner()
        self.assertTrue(
            permission.has_object_permission(
                FakeRequest(self.customer, "PATCH"), None, self.record
            )
        )
        self.assertFalse(
            permission.has_object_permission(
                FakeRequest(self.other, "PATCH"), None, self.record
            )
        )
        self.assertFalse(
            permission.has_object_permission(FakeRequest(None), None, self.record)
        )

    def test_is_owner_requires_authentication(self):
        permission = IsOwner()
        self.assertFalse(permission.has_permission(FakeRequest(None), None))
        self.assertTrue(permission.has_permission(FakeRequest(self.customer), None))

    def test_is_owner_or_read_only_lets_everyone_read(self):
        permission = IsOwnerOrReadOnly()
        self.assertTrue(
            permission.has_object_permission(
                FakeRequest(self.other, "GET"), None, self.record
            )
        )
        self.assertFalse(
            permission.has_object_permission(
                FakeRequest(self.other, "PATCH"), None, self.record
            )
        )
