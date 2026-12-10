from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from catalog.models import Bead, BeadType, BraceletBead

from .utils import make_bead, make_bracelet


class BeadModelTests(TestCase):
    def test_str_includes_type_and_size(self):
        bead = make_bead(name="Amber round", size_mm=Decimal("8.0"))
        self.assertEqual(str(bead), "Amber round — Round 8.0 mm")

    def test_default_bead_type_is_round(self):
        bead = make_bead()
        self.assertEqual(bead.bead_type, BeadType.ROUND)

    def test_colour_must_be_six_hex_digits(self):
        bead = make_bead(color_hex="not-a-colour")
        with self.assertRaises(ValidationError):
            bead.full_clean()

    def test_price_must_be_positive(self):
        bead = make_bead(price=Decimal("0.00"))
        with self.assertRaises(ValidationError):
            bead.full_clean()

    def test_size_must_be_positive(self):
        bead = make_bead(size_mm=Decimal("0.0"))
        with self.assertRaises(ValidationError):
            bead.full_clean()

    def test_beads_are_ordered_by_name(self):
        make_bead(name="Zircon")
        make_bead(name="Amber")
        self.assertEqual(
            list(Bead.objects.values_list("name", flat=True)),
            ["Amber", "Zircon"],
        )


class BraceletModelTests(TestCase):
    def test_slug_is_generated_from_name(self):
        bracelet = make_bracelet(name="Amber & Pearl Stack")
        self.assertEqual(bracelet.slug, "amber-pearl-stack")

    def test_slug_collisions_get_a_suffix(self):
        first = make_bracelet(name="Sage garden")
        second = make_bracelet(name="Sage garden")
        self.assertEqual(first.slug, "sage-garden")
        self.assertEqual(second.slug, "sage-garden-2")

    def test_slug_is_stable_after_a_rename(self):
        bracelet = make_bracelet(name="Night market")
        bracelet.name = "Night market II"
        bracelet.save()
        bracelet.refresh_from_db()
        self.assertEqual(bracelet.slug, "night-market")

    def test_composition_is_ordered_by_position(self):
        bead_a = make_bead(name="A")
        bead_b = make_bead(name="B")
        bracelet = make_bracelet()
        BraceletBead.objects.create(bracelet=bracelet, bead=bead_a, position=2, quantity=1)
        BraceletBead.objects.create(bracelet=bracelet, bead=bead_b, position=1, quantity=1)

        positions = list(
            bracelet.composition.values_list("position", flat=True)
        )
        self.assertEqual(positions, [1, 2])

    def test_composition_positions_are_unique_per_bracelet(self):
        bead = make_bead()
        bracelet = make_bracelet()
        BraceletBead.objects.create(bracelet=bracelet, bead=bead, position=1, quantity=1)
        with self.assertRaises(Exception):
            BraceletBead.objects.create(
                bracelet=bracelet, bead=bead, position=1, quantity=2
            )
