from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role

User = get_user_model()

# Throttling is exercised in its own test; everything else should not trip it.
TEST_REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ),
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 24,
    "DEFAULT_THROTTLE_RATES": {
        "anon": "10000/min",
        "user": "10000/min",
        "login": "10000/min",
        "register": "10000/min",
        "refresh": "10000/min",
    },
}


@override_settings(REST_FRAMEWORK=TEST_REST_FRAMEWORK)
class AuthFlowTests(APITestCase):
    register_url = reverse("auth-register")
    login_url = reverse("auth-login")
    me_url = reverse("auth-me")
    refresh_url = reverse("auth-refresh")

    def setUp(self):
        cache.clear()

    def register(self, **overrides):
        payload = {
            "email": "lina@example.com",
            "password": "a-strong-passphrase",
            "display_name": "Lina",
            "phone": "+31 6 1234 5678",
        }
        payload.update(overrides)
        return self.client.post(self.register_url, payload, format="json")

    def test_register_creates_customer_and_returns_tokens(self):
        response = self.register()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "lina@example.com")
        self.assertEqual(response.data["user"]["role"], Role.CUSTOMER)

        user = User.objects.get(email="lina@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)
        self.assertTrue(user.check_password("a-strong-passphrase"))
        self.assertNotEqual(user.password, "a-strong-passphrase")

    def test_register_is_case_insensitive_for_email(self):
        self.register()
        response = self.register(email="LINA@example.com")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_rejects_short_password(self):
        response = self.register(password="short")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_register_does_not_allow_picking_the_admin_role(self):
        response = self.register(role="admin")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="lina@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)

    def test_login_returns_tokens_and_user(self):
        self.register()
        response = self.client.post(
            self.login_url,
            {"email": "LINA@example.com", "password": "a-strong-passphrase"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["display_name"], "Lina")

    def test_login_with_wrong_password_is_rejected(self):
        self.register()
        response = self.client.post(
            self.login_url,
            {"email": "lina@example.com", "password": "not-the-password"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_authentication(self):
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_the_signed_in_user(self):
        token = self.register().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "lina@example.com")
        self.assertEqual(response.data["phone"], "+31 6 1234 5678")
        self.assertNotIn("password", response.data)

    def test_me_patch_updates_profile_but_not_role(self):
        token = self.register().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.patch(
            self.me_url,
            {"display_name": "  Lina B  ", "phone": "", "role": "admin"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["display_name"], "Lina B")
        self.assertEqual(response.data["phone"], "")
        self.assertEqual(response.data["role"], Role.CUSTOMER)

        user = User.objects.get(email="lina@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)

    def test_refresh_returns_a_new_access_token(self):
        refresh = self.register().data["refresh"]
        response = self.client.post(
            self.refresh_url, {"refresh": refresh}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_expired_or_garbage_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_owner_account_is_created_by_createsuperuser_path(self):
        owner = User.objects.create_superuser(
            email="owner@example.com", password="owner-passphrase-1"
        )
        self.assertEqual(owner.role, Role.ADMIN)
        self.assertTrue(owner.is_staff)
        self.assertTrue(owner.is_superuser)

    def test_auth_views_are_throttled_by_scope(self):
        from accounts.views import LoginView, RefreshView, RegisterView

        self.assertEqual(RegisterView.throttle_scope, "register")
        self.assertEqual(LoginView.throttle_scope, "login")
        self.assertEqual(RefreshView.throttle_scope, "refresh")
