from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import BraceletBead

from .utils import make_bead, make_bracelet


class PublicCatalogTests(APITestCase):
    def setUp(self):
        self.bead = make_bead(name="Amber round", price=Decimal("1.20"))
        self.hidden_bead = make_bead(name="Hidden bead", is_active=False)

        self.featured = make_bracelet(
            name="Amber & pearl stack", price=Decimal("34.00"), is_featured=True
        )
        self.regular = make_bracelet(name="Sage garden", price=Decimal("28.50"))
        self.hidden = make_bracelet(name="Retired piece", is_active=False)
        BraceletBead.objects.create(
            bracelet=self.featured, bead=self.bead, position=0, quantity=3
        )

    def test_bracelet_list_is_public(self):
        response = self.client.get(reverse("bracelet-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)

    def test_bracelet_list_hides_inactive_pieces(self):
        response = self.client.get(reverse("bracelet-list"))
        slugs = [item["slug"] for item in response.data["results"]]
        self.assertIn(self.featured.slug, slugs)
        self.assertNotIn(self.hidden.slug, slugs)

    def test_summary_has_storefront_fields(self):
        response = self.client.get(reverse("bracelet-list"))
        item = next(
            entry
            for entry in response.data["results"]
            if entry["slug"] == self.featured.slug
        )
        self.assertEqual(
            set(item),
            {
                "id",
                "name",
                "slug",
                "price",
                "stock",
                "cover_image",
                "is_featured",
                "ordering",
                "bead_count",
            },
        )
        self.assertEqual(item["bead_count"], 1)

    def test_detail_by_slug_returns_gallery_and_composition(self):
        response = self.client.get(
            reverse("bracelet-detail", kwargs={"slug": self.featured.slug})
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Amber & pearl stack")
        self.assertEqual(len(response.data["composition"]), 1)
        self.assertEqual(response.data["composition"][0]["bead"]["name"], "Amber round")
        self.assertEqual(response.data["images"], [])

    def test_inactive_bracelet_detail_is_not_found(self):
        response = self.client.get(
            reverse("bracelet-detail", kwargs={"slug": self.hidden.slug})
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_featured_filter(self):
        response = self.client.get(reverse("bracelet-list"), {"is_featured": "true"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["slug"], self.featured.slug)

    def test_search_matches_name(self):
        response = self.client.get(reverse("bracelet-list"), {"search": "sage"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["slug"], self.regular.slug)

    def test_ordering_by_price(self):
        response = self.client.get(reverse("bracelet-list"), {"ordering": "price"})
        prices = [Decimal(item["price"]) for item in response.data["results"]]
        self.assertEqual(prices, sorted(prices))

    def test_bead_palette_lists_only_active_beads(self):
        response = self.client.get(reverse("bead-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [item["name"] for item in response.data["results"]]
        self.assertIn("Amber round", names)
        self.assertNotIn("Hidden bead", names)

    def test_bead_palette_has_designer_fields(self):
        response = self.client.get(reverse("bead-list"))
        bead = response.data["results"][0]
        for field in ("bead_type", "color_hex", "size_mm", "price", "stock"):
            self.assertIn(field, bead)

    def test_bead_type_filter(self):
        response = self.client.get(reverse("bead-list"), {"bead_type": "round"})
        self.assertEqual(response.data["count"], 1)
        response = self.client.get(reverse("bead-list"), {"bead_type": "star"})
        self.assertEqual(response.data["count"], 0)

    def test_public_endpoints_are_read_only(self):
        response = self.client.post(reverse("bracelet-list"), {"name": "Nope"})
        self.assertIn(
            response.status_code,
            (status.HTTP_405_METHOD_NOT_ALLOWED, status.HTTP_401_UNAUTHORIZED),
        )
