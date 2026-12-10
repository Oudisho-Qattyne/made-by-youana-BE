import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from catalog.models import Bead

from .utils import make_bead, make_bracelet, make_image

User = get_user_model()


class AdminCatalogTests(APITestCase):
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
        self.bead = make_bead(name="Amber round")
        self.bracelet = make_bracelet(name="Sage garden")

    # ------------------------------------------------------------------
    # Access control
    # ------------------------------------------------------------------
    def test_customer_is_forbidden_on_admin_endpoints(self):
        self.client.force_authenticate(self.customer)
        for url in (
            reverse("admin-bead-list"),
            reverse("admin-bracelet-list"),
        ):
            self.assertEqual(
                self.client.get(url).status_code, status.HTTP_403_FORBIDDEN
            )

    def test_anonymous_is_unauthorized(self):
        response = self.client.get(reverse("admin-bead-list"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_cannot_create_a_bead(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Sneaky bead",
                "bead_type": "round",
                "color_hex": "#112233",
                "size_mm": "6.0",
                "price": "1.00",
                "stock": 1,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Bead.objects.filter(name="Sneaky bead").exists())

    # ------------------------------------------------------------------
    # Beads
    # ------------------------------------------------------------------
    def test_owner_can_create_a_bead(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Gold star",
                "bead_type": "star",
                "color_hex": "#d8b45a",
                "size_mm": "7.0",
                "price": "2.40",
                "stock": 40,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["bead_type"], "star")
        self.assertTrue(Bead.objects.filter(name="Gold star").exists())

    def test_owner_can_create_a_bead_with_an_image(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Pearl round",
                "bead_type": "round",
                "color_hex": "#f0e6d8",
                "size_mm": "8.0",
                "price": "3.20",
                "stock": 70,
                "image": make_image(),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["image"].endswith(".png"))

    def test_image_type_is_validated(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Not an image",
                "bead_type": "round",
                "color_hex": "#f0e6d8",
                "size_mm": "8.0",
                "price": "3.20",
                "stock": 1,
                "image": SimpleUploadedFile(
                    "notes.txt", b"hello", content_type="text/plain"
                ),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)

    @override_settings(CATALOG_MAX_IMAGE_MB=0.00001)
    def test_image_size_is_validated(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Too big",
                "bead_type": "round",
                "color_hex": "#f0e6d8",
                "size_mm": "8.0",
                "price": "3.20",
                "stock": 1,
                "image": make_image("big.png"),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)

    def test_price_must_be_positive(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Free bead",
                "bead_type": "round",
                "color_hex": "#f0e6d8",
                "size_mm": "8.0",
                "price": "0.00",
                "stock": 1,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", response.data)

    def test_bad_colour_is_rejected(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bead-list"),
            {
                "name": "Bad colour",
                "bead_type": "round",
                "color_hex": "orange",
                "size_mm": "8.0",
                "price": "1.00",
                "stock": 1,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("color_hex", response.data)

    def test_owner_can_update_and_delete_a_bead(self):
        self.client.force_authenticate(self.owner)
        url = reverse("admin-bead-detail", args=[self.bead.pk])

        response = self.client.patch(url, {"stock": 3}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["stock"], 3)

        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Bead.objects.filter(pk=self.bead.pk).exists())

    def test_bead_used_in_a_composition_cannot_be_deleted(self):
        self.client.force_authenticate(self.owner)
        bracelet = make_bracelet(name="Uses amber")
        bracelet.composition.create(bead=self.bead, position=0, quantity=1)

        response = self.client.delete(
            reverse("admin-bead-detail", args=[self.bead.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Bead.objects.filter(pk=self.bead.pk).exists())

    # ------------------------------------------------------------------
    # Bracelets
    # ------------------------------------------------------------------
    def test_owner_creates_bracelet_with_composition_and_images(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            reverse("admin-bracelet-list"),
            {
                "name": "Night market",
                "description": "Lapis and smoky quartz.",
                "price": "39.00",
                "stock": 9,
                "is_featured": "true",
                "ordering": 2,
                "composition": json.dumps(
                    [{"bead": self.bead.pk, "position": 0, "quantity": 3}]
                ),
                "images": [make_image("one.png"), make_image("two.png")],
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["slug"], "night-market")
        self.assertEqual(len(response.data["composition"]), 1)
        self.assertEqual(len(response.data["images"]), 2)
        self.assertEqual(response.data["composition"][0]["bead"]["name"], "Amber round")

    def test_bracelet_slugs_get_a_suffix(self):
        self.client.force_authenticate(self.owner)
        payload = {"name": "Twin", "price": "10.00", "stock": 1}
        first = self.client.post(reverse("admin-bracelet-list"), payload, format="json")
        second = self.client.post(reverse("admin-bracelet-list"), payload, format="json")
        self.assertEqual(first.data["slug"], "twin")
        self.assertEqual(second.data["slug"], "twin-2")

    def test_update_replaces_the_composition(self):
        self.client.force_authenticate(self.owner)
        other = make_bead(name="Jade oval")
        self.bracelet.composition.create(bead=self.bead, position=0, quantity=1)

        response = self.client.patch(
            reverse("admin-bracelet-detail", args=[self.bracelet.pk]),
            {
                "composition": json.dumps(
                    [{"bead": other.pk, "position": 1, "quantity": 2}]
                )
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["composition"]), 1)
        self.assertEqual(response.data["composition"][0]["bead"]["name"], "Jade oval")
        self.assertEqual(response.data["composition"][0]["position"], 1)

    def test_duplicate_composition_positions_are_rejected(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(
            reverse("admin-bracelet-detail", args=[self.bracelet.pk]),
            {
                "composition": json.dumps(
                    [
                        {"bead": self.bead.pk, "position": 0, "quantity": 1},
                        {"bead": self.bead.pk, "position": 0, "quantity": 2},
                    ]
                )
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("composition", response.data)

    def test_admin_list_includes_inactive_bracelets(self):
        hidden = make_bracelet(name="Retired", is_active=False)
        self.client.force_authenticate(self.owner)
        response = self.client.get(reverse("admin-bracelet-list"))
        ids = [item["id"] for item in response.data["results"]]
        self.assertIn(hidden.pk, ids)

    def test_bracelet_delete_removes_gallery_files(self):
        self.client.force_authenticate(self.owner)
        bracelet = make_bracelet(name="With gallery")
        image = bracelet.images.create(image=make_image("gallery.png"))
        storage = image.image.storage
        stored_name = image.image.name
        self.assertTrue(storage.exists(stored_name))

        response = self.client.delete(
            reverse("admin-bracelet-detail", args=[bracelet.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(storage.exists(stored_name))

    def test_bead_delete_removes_its_image_file(self):
        self.client.force_authenticate(self.owner)
        bead = make_bead(name="With image")
        bead.image = make_image("bead-file.png")
        bead.save()
        storage = bead.image.storage
        stored_name = bead.image.name
        self.assertTrue(storage.exists(stored_name))

        response = self.client.delete(
            reverse("admin-bead-detail", args=[bead.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(storage.exists(stored_name))
