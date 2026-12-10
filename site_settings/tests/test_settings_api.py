from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from catalog.tests.utils import make_bracelet, make_image
from orders.tests.utils import make_address, make_window
from site_settings.models import SiteSettings

User = get_user_model()


class SiteSettingsApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="owner-passphrase-1",
            role=Role.ADMIN,
        )
        self.customer = User.objects.create_user(
            email="shopper@example.com", password="shopper-passphrase-1"
        )
        self.url = reverse("site-settings")

    # ------------------------------------------------------------------
    # Singleton
    # ------------------------------------------------------------------
    def test_get_solo_creates_exactly_one_row(self):
        self.assertEqual(SiteSettings.objects.count(), 0)
        first = SiteSettings.get_solo()
        second = SiteSettings.get_solo()
        self.assertEqual(first.pk, 1)
        self.assertEqual(second.pk, 1)
        self.assertEqual(SiteSettings.objects.count(), 1)

    def test_a_second_row_cannot_be_created(self):
        SiteSettings.get_solo()
        extra = SiteSettings(shop_name="Impostor")
        extra.save()
        self.assertEqual(SiteSettings.objects.count(), 1)
        self.assertEqual(SiteSettings.get_solo().shop_name, "Impostor")

    # ------------------------------------------------------------------
    # Public read
    # ------------------------------------------------------------------
    def test_public_read_shape_and_defaults(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(response.data),
            {
                "shop_name",
                "tagline",
                "logo",
                "splash_video",
                "contact_email",
                "contact_phone",
                "instagram_url",
                "whatsapp_url",
                "default_locale",
                "delivery_fee",
                "currency",
                "announcement",
                "is_maintenance",
                "updated_at",
            },
        )
        self.assertEqual(response.data["shop_name"], "made by youana")
        self.assertEqual(response.data["default_locale"], "en")
        self.assertEqual(response.data["currency"], "EUR")
        self.assertEqual(response.data["delivery_fee"], "0.00")
        self.assertIsNone(response.data["logo"])
        self.assertIsNone(response.data["splash_video"])

    # ------------------------------------------------------------------
    # Owner write
    # ------------------------------------------------------------------
    def test_anonymous_cannot_patch(self):
        response = self.client.patch(self.url, {"shop_name": "Nope"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_cannot_patch(self):
        self.client.force_authenticate(self.customer)
        response = self.client.patch(self.url, {"shop_name": "Nope"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(SiteSettings.get_solo().shop_name, "made by youana")

    def test_owner_can_update_branding_and_contacts(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(
            self.url,
            {
                "shop_name": "Atelier Youana",
                "tagline": "Beaded in Utrecht",
                "contact_email": "hello@example.com",
                "contact_phone": "+31 6 0000 0000",
                "instagram_url": "https://instagram.com/atelier",
                "whatsapp_url": "https://wa.me/31600000000",
                "default_locale": "nl",
                "announcement": "Free delivery this week",
                "is_maintenance": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["shop_name"], "Atelier Youana")
        self.assertEqual(response.data["default_locale"], "nl")
        self.assertTrue(response.data["is_maintenance"])
        self.assertTrue(SiteSettings.get_solo().is_maintenance)

    def test_currency_must_be_three_letters(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(self.url, {"currency": "Euro"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("currency", response.data)

    def test_currency_is_normalised_to_uppercase(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(self.url, {"currency": "usd"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["currency"], "USD")

    # ------------------------------------------------------------------
    # Uploads
    # ------------------------------------------------------------------
    def test_logo_upload_is_validated(self):
        self.client.force_authenticate(self.owner)
        bad = self.client.patch(
            self.url,
            {
                "logo": SimpleUploadedFile(
                    "brand.txt", b"not an image", content_type="text/plain"
                )
            },
            format="multipart",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("logo", bad.data)

        good = self.client.patch(
            self.url, {"logo": make_image("logo.png")}, format="multipart"
        )
        self.assertEqual(good.status_code, status.HTTP_200_OK)
        self.assertTrue(good.data["logo"].endswith(".png"))

    def test_splash_video_upload_is_validated(self):
        self.client.force_authenticate(self.owner)
        bad = self.client.patch(
            self.url,
            {
                "splash_video": SimpleUploadedFile(
                    "clip.avi", b"video", content_type="video/x-msvideo"
                )
            },
            format="multipart",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splash_video", bad.data)

        good = self.client.patch(
            self.url,
            {
                "splash_video": SimpleUploadedFile(
                    "intro.mp4", b"fake-video-bytes", content_type="video/mp4"
                )
            },
            format="multipart",
        )
        self.assertEqual(good.status_code, status.HTTP_200_OK)
        self.assertTrue(good.data["splash_video"].endswith(".mp4"))

    @override_settings(CATALOG_MAX_VIDEO_MB=0.000001)
    def test_splash_video_size_is_validated(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(
            self.url,
            {
                "splash_video": SimpleUploadedFile(
                    "big.mp4", b"x" * 2048, content_type="video/mp4"
                )
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("splash_video", response.data)

    # ------------------------------------------------------------------
    # Cache
    # ------------------------------------------------------------------
    def test_read_is_cached_and_busted_on_write(self):
        first = self.client.get(self.url)
        self.assertEqual(first.data["shop_name"], "made by youana")

        SiteSettings.get_solo()  # cached instance must not be the source after write
        self.client.force_authenticate(self.owner)
        self.client.patch(self.url, {"shop_name": "Fresh name"}, format="json")
        self.client.force_authenticate(None)

        second = self.client.get(self.url)
        self.assertEqual(second.data["shop_name"], "Fresh name")

    # ------------------------------------------------------------------
    # Order placement reads the settings
    # ------------------------------------------------------------------
    def test_delivery_fee_and_currency_flow_into_the_order(self):
        self.client.force_authenticate(self.owner)
        self.client.patch(
            self.url,
            {"delivery_fee": "4.50", "currency": "usd"},
            format="json",
        )

        bracelet = make_bracelet(name="Fee piece", price=Decimal("20.00"), stock=5)
        window = make_window()
        address = make_address(self.customer)

        self.client.force_authenticate(self.customer)
        cart = self.client.post(
            reverse("cart-items"),
            {"bracelet": bracelet.pk, "quantity": 2},
            format="json",
        )
        self.assertEqual(cart.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cart.data["cart"]["delivery_fee"], "4.50")
        self.assertEqual(cart.data["cart"]["currency"], "USD")
        self.assertEqual(cart.data["cart"]["total"], "44.50")

        response = self.client.post(
            reverse("order-list"),
            {"address": address.pk, "delivery_window": window.pk, "notes": ""},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["delivery_fee"], "4.50")
        self.assertEqual(response.data["currency"], "USD")
        self.assertEqual(response.data["total"], "44.50")

    def test_existing_orders_keep_their_snapshot(self):
        bracelet = make_bracelet(name="Snapshot", price=Decimal("10.00"), stock=5)
        window = make_window()
        address = make_address(self.customer)

        self.client.force_authenticate(self.customer)
        self.client.post(
            reverse("cart-items"),
            {"bracelet": bracelet.pk, "quantity": 1},
            format="json",
        )
        placed = self.client.post(
            reverse("order-list"),
            {"address": address.pk, "delivery_window": window.pk},
            format="json",
        )
        number = placed.data["number"]

        self.client.force_authenticate(self.owner)
        self.client.patch(self.url, {"delivery_fee": "9.99"}, format="json")

        self.client.force_authenticate(self.customer)
        detail = self.client.get(reverse("order-detail", args=[number]))
        self.assertEqual(detail.data["delivery_fee"], "0.00")
