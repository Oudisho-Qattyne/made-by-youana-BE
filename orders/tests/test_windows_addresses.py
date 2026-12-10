from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from catalog.tests.utils import make_bracelet
from orders.models import Address, DeliveryWindow, Order

from .utils import make_address, make_order, make_window

User = get_user_model()


class DeliveryWindowTests(APITestCase):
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

    def test_public_list_shows_only_pickable_windows(self):
        open_window = make_window(days_ahead=2)
        make_window(days_ahead=2, is_active=False)
        make_window(days_ahead=-9, length=2)
        full = make_window(days_ahead=2, capacity=1)
        make_order(customer=self.customer, window=full, number="BR-2026-5001")

        response = self.client.get(reverse("delivery-window-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [window["id"] for window in response.data]
        self.assertEqual(ids, [open_window.pk])
        full_window = DeliveryWindow.objects.get(pk=full.pk)
        self.assertEqual(full_window.orders.count(), 1)

    def test_public_list_reports_remaining_capacity(self):
        window = make_window(capacity=3)
        make_order(customer=self.customer, window=window, number="BR-2026-5002")

        response = self.client.get(reverse("delivery-window-list"))
        self.assertEqual(response.data[0]["orders_count"], 1)
        self.assertEqual(response.data[0]["remaining"], 2)

    def test_owner_can_manage_windows(self):
        self.client.force_authenticate(self.owner)
        start = "2027-01-04"
        end = "2027-01-10"

        created = self.client.post(
            reverse("admin-window-list"),
            {
                "start_date": start,
                "end_date": end,
                "capacity": 5,
                "is_active": True,
                "note": "January batch",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["remaining"], 5)

        window_id = created.data["id"]
        updated = self.client.patch(
            reverse("admin-window-detail", args=[window_id]),
            {"capacity": 2},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["capacity"], 2)

        deleted = self.client.delete(
            reverse("admin-window-detail", args=[window_id])
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_window_dates_are_validated(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-window-list"),
            {"start_date": "2027-02-10", "end_date": "2027-02-01"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("end_date", response.data)

    def test_customer_cannot_manage_windows(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(
            self.client.get(reverse("admin-window-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )


class AddressTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="customer@example.com", password="customer-passphrase-1"
        )
        self.other = User.objects.create_user(
            email="other@example.com", password="other-passphrase-1"
        )

    def payload(self, **overrides):
        data = {
            "label": "Home",
            "full_name": "Noor Bakker",
            "phone": "+31 6 1234 5678",
            "street": "Prinsengracht 12",
            "city": "Amsterdam",
            "postal_code": "1015 DV",
            "notes": "",
            "is_default": False,
        }
        data.update(overrides)
        return data

    def test_address_crud_and_first_default(self):
        self.client.force_authenticate(self.user)
        created = self.client.post(
            reverse("address-list"), self.payload(), format="json"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertTrue(created.data["is_default"])

        second = self.client.post(
            reverse("address-list"),
            self.payload(label="Studio", city="Utrecht", is_default=True),
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Address.objects.filter(user=self.user, is_default=True).count(), 1)
        self.assertEqual(
            Address.objects.get(pk=created.data["id"]).is_default, False
        )

        updated = self.client.patch(
            reverse("address-detail", args=[created.data["id"]]),
            {"city": "Rotterdam"},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["city"], "Rotterdam")

        deleted = self.client.delete(
            reverse("address-detail", args=[created.data["id"]])
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_addresses_are_owner_scoped(self):
        address = make_address(self.user)
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.get(reverse("address-list")).data, []
        )
        self.assertEqual(
            self.client.patch(
                reverse("address-detail", args=[address.pk]),
                {"city": "Utrecht"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(
                reverse("address-detail", args=[address.pk])
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_addresses_require_authentication(self):
        self.assertEqual(
            self.client.get(reverse("address-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
