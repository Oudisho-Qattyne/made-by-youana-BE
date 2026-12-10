from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from cart.models import CartItem
from catalog.tests.utils import make_bracelet

User = get_user_model()


class CartApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="shopper@example.com", password="shopper-passphrase-1"
        )
        self.other = User.objects.create_user(
            email="other@example.com", password="other-passphrase-1"
        )
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="owner-passphrase-1",
            role=Role.ADMIN,
        )
        self.bracelet = make_bracelet(
            name="Sage garden", price=Decimal("28.50"), stock=5
        )
        self.second = make_bracelet(
            name="Night market", price=Decimal("39.00"), stock=2
        )
        self.empty = make_bracelet(name="Sold out", stock=0)
        self.retired = make_bracelet(name="Retired", stock=4, is_active=False)

    def auth(self, user=None):
        self.client.force_authenticate(user or self.user)

    # ------------------------------------------------------------------
    def test_cart_requires_authentication(self):
        self.assertEqual(
            self.client.get(reverse("cart")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_empty_cart_shape(self):
        self.auth()
        response = self.client.get(reverse("cart"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["items"], [])
        self.assertEqual(response.data["subtotal"], "0")
        self.assertEqual(response.data["item_count"], 0)
        self.assertEqual(response.data["issues"], [])

    def test_add_item_and_totals(self):
        self.auth()
        response = self.client.post(
            reverse("cart-items"),
            {"bracelet": self.bracelet.pk, "quantity": 2},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["item"]["quantity"], 2)
        cart = response.data["cart"]
        self.assertEqual(cart["item_count"], 2)
        self.assertEqual(cart["subtotal"], "57.00")
        self.assertEqual(cart["delivery_fee"], "0.00")
        self.assertEqual(cart["total"], "57.00")
        self.assertEqual(cart["items"][0]["bracelet"]["name"], "Sage garden")

    def test_adding_the_same_bracelet_increments(self):
        self.auth()
        url = reverse("cart-items")
        self.client.post(url, {"bracelet": self.bracelet.pk, "quantity": 1}, format="json")
        response = self.client.post(
            url, {"bracelet": self.bracelet.pk, "quantity": 2}, format="json"
        )
        self.assertEqual(response.data["item"]["quantity"], 3)
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 1)

    def test_add_is_clamped_to_stock(self):
        self.auth()
        response = self.client.post(
            reverse("cart-items"),
            {"bracelet": self.bracelet.pk, "quantity": 99},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["clamped"])
        self.assertEqual(response.data["item"]["quantity"], 5)

    def test_add_rejects_out_of_stock(self):
        self.auth()
        response = self.client.post(
            reverse("cart-items"),
            {"bracelet": self.empty.pk, "quantity": 1},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "out_of_stock")

    def test_add_rejects_inactive_bracelet(self):
        self.auth()
        response = self.client.post(
            reverse("cart-items"),
            {"bracelet": self.retired.pk, "quantity": 1},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "inactive")

    def test_add_rejects_unknown_or_bad_quantity(self):
        self.auth()
        unknown = self.client.post(
            reverse("cart-items"), {"bracelet": 9999}, format="json"
        )
        self.assertEqual(unknown.status_code, status.HTTP_400_BAD_REQUEST)
        bad = self.client.post(
            reverse("cart-items"),
            {"bracelet": self.bracelet.pk, "quantity": 0},
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_quantity_and_clamp(self):
        self.auth()
        item = CartItem.objects.create(
            user=self.user, bracelet=self.bracelet, quantity=1
        )
        url = reverse("cart-item", args=[item.pk])
        response = self.client.patch(url, {"quantity": 4}, format="json")
        self.assertEqual(response.data["item"]["quantity"], 4)

        response = self.client.patch(url, {"quantity": 999}, format="json")
        self.assertEqual(response.data["item"]["quantity"], 5)
        self.assertTrue(response.data["clamped"])

    def test_patch_rejects_zero(self):
        self.auth()
        item = CartItem.objects.create(
            user=self.user, bracelet=self.bracelet, quantity=1
        )
        response = self.client.patch(
            reverse("cart-item", args=[item.pk]), {"quantity": 0}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_rejects_out_of_stock_bracelet(self):
        self.auth()
        item = CartItem.objects.create(
            user=self.user, bracelet=self.empty, quantity=1
        )
        response = self.client.patch(
            reverse("cart-item", args=[item.pk]), {"quantity": 2}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "out_of_stock")

    def test_items_are_owner_scoped(self):
        self.auth()
        item = CartItem.objects.create(
            user=self.user, bracelet=self.bracelet, quantity=1
        )
        self.auth(self.other)
        self.assertEqual(
            self.client.patch(
                reverse("cart-item", args=[item.pk]),
                {"quantity": 2},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(reverse("cart-item", args=[item.pk])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_delete_item_and_clear_cart(self):
        self.auth()
        first = CartItem.objects.create(
            user=self.user, bracelet=self.bracelet, quantity=1
        )
        CartItem.objects.create(user=self.user, bracelet=self.second, quantity=1)

        response = self.client.delete(reverse("cart-item", args=[first.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(CartItem.objects.filter(pk=first.pk).exists())

        response = self.client.delete(reverse("cart"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 0)

    def test_issues_flag_stock_and_inactive_problems(self):
        self.auth()
        CartItem.objects.create(user=self.user, bracelet=self.bracelet, quantity=2)
        CartItem.objects.create(user=self.user, bracelet=self.empty, quantity=1)
        response = self.client.get(reverse("cart"))
        reasons = {issue["bracelet"]: issue["reason"] for issue in response.data["issues"]}
        self.assertEqual(reasons["Sold out"], "out_of_stock")

        self.bracelet.stock = 1
        self.bracelet.save()
        response = self.client.get(reverse("cart"))
        reasons = {issue["bracelet"]: issue["reason"] for issue in response.data["issues"]}
        self.assertEqual(reasons["Sage garden"], "quantity")

    # ------------------------------------------------------------------
    # Merge
    # ------------------------------------------------------------------
    def test_merge_adds_and_clamps_without_duplicates(self):
        self.auth()
        CartItem.objects.create(user=self.user, bracelet=self.bracelet, quantity=4)

        response = self.client.post(
            reverse("cart-merge"),
            {
                "items": [
                    {"bracelet": self.bracelet.pk, "quantity": 4},
                    {"bracelet": self.second.pk, "quantity": 1},
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["skipped"], [])
        item = CartItem.objects.get(user=self.user, bracelet=self.bracelet)
        self.assertEqual(item.quantity, 5)
        self.assertEqual(CartItem.objects.get(user=self.user, bracelet=self.second).quantity, 1)
        self.assertTrue(response.data["added"][0]["clamped"])

    def test_merge_reports_skipped_items(self):
        self.auth()
        response = self.client.post(
            reverse("cart-merge"),
            {
                "items": [
                    {"bracelet": self.empty.pk, "quantity": 1, "name": "Sold out"},
                    {"bracelet": self.retired.pk, "quantity": 1},
                    {"bracelet": 9999, "quantity": 1, "name": "Ghost"},
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["added"]), 0)
        reasons = sorted(skipped["reason"] for skipped in response.data["skipped"])
        self.assertEqual(reasons, ["inactive", "not_found", "out_of_stock"])
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 0)

    def test_merge_requires_authentication(self):
        response = self.client.post(reverse("cart-merge"), {"items": []}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
