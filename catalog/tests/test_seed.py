from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase

from catalog.models import Bead, Bracelet


class SeedCatalogCommandTests(TestCase):
    def test_seed_creates_beads_and_bracelets(self):
        call_command("seed_catalog")
        self.assertEqual(Bead.objects.count(), 13)
        self.assertEqual(Bracelet.objects.count(), 5)
        self.assertTrue(Bracelet.objects.filter(is_featured=True).exists())
        self.assertTrue(
            all(bracelet.composition.exists() for bracelet in Bracelet.objects.all())
        )

    def test_seed_is_idempotent(self):
        call_command("seed_catalog")
        call_command("seed_catalog")
        self.assertEqual(Bead.objects.count(), 13)
        self.assertEqual(Bracelet.objects.count(), 5)

    def test_seed_does_not_overwrite_owner_edits(self):
        call_command("seed_catalog")
        bead = Bead.objects.get(name="Amber round")
        bead.price = Decimal("9.99")
        bead.save()

        call_command("seed_catalog")

        bead.refresh_from_db()
        self.assertEqual(bead.price, Decimal("9.99"))

    def test_seeded_beads_cover_every_type(self):
        call_command("seed_catalog")
        types = set(Bead.objects.values_list("bead_type", flat=True))
        self.assertEqual(
            types,
            {"round", "faceted", "oval", "cube", "star", "heart"},
        )
