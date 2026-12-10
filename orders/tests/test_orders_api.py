import re
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from cart.models import CartItem
from catalog.tests.utils import make_bracelet
from orders.models import Order

from .utils import make_address, make_window

User = get_user_model()


class OrderApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.customer = User.objects.create_user(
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
        self.address = make_address(self.customer)
        self.window = make_window()
        self.bracelet = make_bracelet(
            name="Sage garden", price=Decimal("28.50"), stock=8
        )
        self.second = make_bracelet(
            name="Night market", price=Decimal("39.00"), stock=4
        )

    def auth(self, user=None):
        self.client.force_authenticate(user or self.customer)

    def add_to_cart(self, bracelet, quantity):
        CartItem.objects.create(
            user=self.customer, bracelet=bracelet, quantity=quantity
        )

    def place(self, **overrides):
        payload = {
            "address": self.address.pk,
            "delivery_window": self.window.pk,
            "notes": "",
        }
        payload.update(overrides)
        return self.client.post(reverse("order-list"), payload, format="json")

    # ------------------------------------------------------------------
    def test_placement_happy_path(self):
        self.auth()
        self.add_to_cart(self.bracelet, 2)
        self.add_to_cart(self.second, 1)

        response = self.place(notes="Please knock twice.")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertRegex(response.data["number"], r"^BR-\d{4}-0001$")
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["payment_method"], "cash_on_delivery")
        self.assertEqual(response.data["subtotal"], "96.00")
        self.assertEqual(response.data["delivery_fee"], "0.00")
        self.assertEqual(response.data["total"], "96.00")
        self.assertEqual(len(response.data["items"]), 2)
        self.assertEqual(response.data["notes"], "Please knock twice.")
        self.assertEqual(response.data["street"], "Prinsengracht 12")

        self.assertEqual(CartItem.objects.filter(user=self.customer).count(), 0)
        # Stock is only taken when the owner confirms.
        self.bracelet.refresh_from_db()
        self.assertEqual(self.bracelet.stock, 8)

    def test_order_items_are_snapshots(self):
        self.auth()
        self.add_to_cart(self.bracelet, 2)
        response = self.place()
        order = Order.objects.get(number=response.data["number"])

        self.bracelet.price = Decimal("99.00")
        self.bracelet.name = "Renamed"
        self.bracelet.save()

        item = order.items.get()
        self.assertEqual(item.unit_price, Decimal("28.50"))
        self.assertEqual(item.name, "Sage garden")
        self.assertEqual(item.line_total, Decimal("57.00"))
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("57.00"))

    def test_empty_cart_is_rejected(self):
        self.auth()
        response = self.place()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "empty_cart")

    def test_out_of_stock_at_placement(self):
        self.auth()
        self.add_to_cart(self.bracelet, 3)
        self.bracelet.stock = 1
        self.bracelet.save()

        response = self.place()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "unavailable")
        self.assertEqual(CartItem.objects.filter(user=self.customer).count(), 1)
        self.assertEqual(Order.objects.count(), 0)

    def test_inactive_at_placement(self):
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        self.bracelet.is_active = False
        self.bracelet.save()

        response = self.place()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "unavailable")

    def test_expired_window_is_rejected(self):
        expired = make_window(days_ahead=-10, length=2)
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        response = self.place(delivery_window=expired.pk)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "window")

    def test_window_capacity_is_enforced(self):
        small = make_window(capacity=1)
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        first = self.place(delivery_window=small.pk)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        other_address = make_address(self.other)
        self.auth(self.other)
        CartItem.objects.create(
            user=self.other, bracelet=self.bracelet, quantity=1
        )
        second = self.client.post(
            reverse("order-list"),
            {
                "address": other_address.pk,
                "delivery_window": small.pk,
            },
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(second.data["code"], "window_full")

    def test_another_persons_address_is_rejected(self):
        other_address = make_address(self.other)
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        response = self.place(address=other_address.pk)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("address", response.data)
        self.assertEqual(Order.objects.count(), 0)

    def test_order_numbers_increment(self):
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        first = self.place()
        self.add_to_cart(self.bracelet, 1)
        second = self.place()
        self.assertTrue(first.data["number"].endswith("-0001"))
        self.assertTrue(second.data["number"].endswith("-0002"))

    # ------------------------------------------------------------------
    # Visibility
    # ------------------------------------------------------------------
    def test_customer_sees_only_their_orders(self):
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        placed = self.place()

        self.auth(self.other)
        listing = self.client.get(reverse("order-list"))
        self.assertEqual(listing.data["count"], 0)
        self.assertEqual(
            self.client.get(reverse("order-detail", args=[placed.data["number"]])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.auth()
        listing = self.client.get(reverse("order-list"))
        self.assertEqual(listing.data["count"], 1)
        detail = self.client.get(
            reverse("order-detail", args=[placed.data["number"]])
        )
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertNotIn("customer", detail.data)
        self.assertIn("items", detail.data)

    def test_owner_sees_everything_and_can_filter_and_search(self):
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        first = self.place()
        self.add_to_cart(self.second, 1)
        second = self.place()

        other_address = make_address(self.other)
        self.auth(self.other)
        CartItem.objects.create(user=self.other, bracelet=self.bracelet, quantity=1)
        third = self.place(address=other_address.pk)
        self.assertEqual(third.status_code, status.HTTP_201_CREATED)

        self.auth(self.owner)
        listing = self.client.get(reverse("order-list"))
        self.assertEqual(listing.data["count"], 3)
        self.assertIn("customer", listing.data["results"][0])

        by_status = self.client.get(reverse("order-list"), {"status": "pending"})
        self.assertEqual(by_status.data["count"], 3)

        search = self.client.get(
            reverse("order-list"), {"search": first.data["number"]}
        )
        self.assertEqual(search.data["count"], 1)

        detail = self.client.get(
            reverse("order-detail", args=[second.data["number"]])
        )
        self.assertEqual(detail.data["customer"]["email"], "shopper@example.com")
        self.assertIn("stock_committed", detail.data)

    def test_customer_cannot_change_status(self):
        self.auth()
        self.add_to_cart(self.bracelet, 1)
        placed = self.place()
        response = self.client.post(
            reverse("order-status", args=[placed.data["number"]]),
            {"status": "confirmed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_orders_require_authentication(self):
        self.assertEqual(
            self.client.get(reverse("order-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
