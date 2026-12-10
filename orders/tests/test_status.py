from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from catalog.tests.utils import make_bracelet
from orders.models import Order
from orders.services import OrderError, change_status

from .utils import make_order

User = get_user_model()


class StatusTransitionTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="owner-passphrase-1",
            role=Role.ADMIN,
        )
        self.customer = User.objects.create_user(
            email="customer@example.com", password="customer-passphrase-1"
        )
        self.bracelet = make_bracelet(
            name="Sage garden", price=Decimal("28.50"), stock=10
        )
        self.order = make_order(
            customer=self.customer, bracelet=self.bracelet, quantity=2
        )

    def stock(self):
        self.bracelet.refresh_from_db()
        return self.bracelet.stock

    def test_confirm_takes_stock_once(self):
        change_status(self.order, Order.Status.CONFIRMED)
        self.assertEqual(self.stock(), 8)

        self.order.refresh_from_db()
        self.assertTrue(self.order.stock_committed)

        # Repeating the status must not decrement again.
        change_status(self.order, Order.Status.CONFIRMED)
        self.assertEqual(self.stock(), 8)

    def test_full_chain_commits_stock_once(self):
        for target in (
            Order.Status.CONFIRMED,
            Order.Status.IN_PRODUCTION,
            Order.Status.READY,
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
        ):
            change_status(self.order, target)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DELIVERED)
        self.assertEqual(self.stock(), 8)
        self.assertTrue(self.order.stock_committed)

    def test_skipping_a_step_is_rejected(self):
        with self.assertRaises(OrderError) as caught:
            change_status(self.order, Order.Status.SHIPPED)
        self.assertEqual(caught.exception.code, "invalid_transition")

    def test_cancel_before_confirmation_leaves_stock(self):
        change_status(self.order, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 10)
        self.order.refresh_from_db()
        self.assertFalse(self.order.stock_committed)

    def test_cancel_after_confirmation_returns_stock(self):
        change_status(self.order, Order.Status.CONFIRMED)
        self.assertEqual(self.stock(), 8)
        change_status(self.order, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 10)

        self.order.refresh_from_db()
        self.assertFalse(self.order.stock_committed)
        self.assertEqual(self.order.status, Order.Status.CANCELLED)

    def test_delivered_orders_cannot_be_cancelled_or_moved(self):
        for target in (
            Order.Status.CONFIRMED,
            Order.Status.IN_PRODUCTION,
            Order.Status.READY,
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
        ):
            change_status(self.order, target)

        for target in (Order.Status.CANCELLED, Order.Status.READY):
            with self.assertRaises(OrderError):
                change_status(self.order, target)
        self.assertEqual(self.stock(), 8)

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(OrderError) as caught:
            change_status(self.order, "teleported")
        self.assertEqual(caught.exception.code, "invalid_status")


class StatusApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="owner-passphrase-1",
            role=Role.ADMIN,
        )
        self.customer = User.objects.create_user(
            email="customer@example.com", password="customer-passphrase-1"
        )
        self.bracelet = make_bracelet(name="Sage garden", stock=10)
        self.order = make_order(
            customer=self.customer, bracelet=self.bracelet, quantity=1
        )

    def test_owner_confirms_and_sees_detail(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("order-status", args=[self.order.number]),
            {"status": "confirmed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "confirmed")
        self.assertTrue(response.data["stock_committed"])
        self.bracelet.refresh_from_db()
        self.assertEqual(self.bracelet.stock, 9)

    def test_invalid_transition_returns_allowed_list(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("order-status", args=[self.order.number]),
            {"status": "delivered"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], "invalid_transition")
        self.assertEqual(response.data["allowed"], ["cancelled", "confirmed"])

    def test_customer_cannot_change_status(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            reverse("order-status", args=[self.order.number]),
            {"status": "confirmed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_missing_order_returns_404(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("order-status", args=["BR-2026-0000"]),
            {"status": "confirmed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
