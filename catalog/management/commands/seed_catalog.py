"""Create a small, realistic starting catalog.

Idempotent: running it again never duplicates rows and never overwrites edits
the owner made in the back office.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Bead, BeadType, Bracelet, BraceletBead

BEADS = [
    # name, type, colour, size_mm, price, stock
    ("Amber round", BeadType.ROUND, "#c98a3c", "8.0", "1.20", 120),
    ("Rose quartz round", BeadType.ROUND, "#e7b2b8", "6.0", "0.90", 200),
    ("Lapis faceted", BeadType.FACETED, "#2a4b8d", "8.0", "1.80", 60),
    ("Smoky quartz faceted", BeadType.FACETED, "#6b5b53", "6.0", "1.40", 90),
    ("Jade oval", BeadType.OVAL, "#6d8f5a", "10.0", "2.10", 45),
    ("Sage oval", BeadType.OVAL, "#a3b78d", "12.0", "1.95", 55),
    ("Brass cube", BeadType.CUBE, "#b08d57", "5.0", "0.75", 300),
    ("Hematite cube", BeadType.CUBE, "#3f3b3a", "4.0", "0.65", 250),
    ("Gold star", BeadType.STAR, "#d8b45a", "7.0", "2.40", 40),
    ("Oxblood heart", BeadType.HEART, "#7c2d2d", "9.0", "2.60", 25),
    ("Terracotta heart", BeadType.HEART, "#a3502f", "10.0", "1.75", 38),
    ("Pearl round", BeadType.ROUND, "#f0e6d8", "8.0", "3.20", 70),
    ("Sodalite round", BeadType.ROUND, "#2f4f6f", "6.0", "1.10", 140),
]

BRACELETS = [
    {
        "name": "Amber & pearl stack",
        "price": "34.00",
        "stock": 12,
        "is_featured": True,
        "ordering": 0,
        "description": (
            "Three warm amber rounds over a pearl core, closed with a small "
            "brass cube. Strung on elastic, made to sit snug on most wrists."
        ),
        "composition": [
            ("Amber round", 0, 3),
            ("Pearl round", 1, 2),
            ("Brass cube", 2, 2),
        ],
    },
    {
        "name": "Sage garden",
        "price": "28.50",
        "stock": 18,
        "is_featured": True,
        "ordering": 1,
        "description": (
            "Jade and sage ovals with hematite between them — quiet, green and "
            "the one people reach for every day."
        ),
        "composition": [
            ("Jade oval", 0, 2),
            ("Sage oval", 1, 2),
            ("Hematite cube", 2, 3),
        ],
    },
    {
        "name": "Night market",
        "price": "39.00",
        "stock": 9,
        "is_featured": True,
        "ordering": 2,
        "description": (
            "Lapis and smoky quartz with a single gold star set off-centre. "
            "Darker in person than in photographs, as lapis always is."
        ),
        "composition": [
            ("Lapis faceted", 0, 3),
            ("Smoky quartz faceted", 1, 2),
            ("Gold star", 2, 1),
        ],
    },
    {
        "name": "Oxblood heart charm",
        "price": "42.00",
        "stock": 6,
        "is_featured": False,
        "ordering": 3,
        "description": (
            "One oxblood glass heart, rose quartz rounds and brass cubes. A "
            "small number are made each season."
        ),
        "composition": [
            ("Oxblood heart", 0, 1),
            ("Rose quartz round", 1, 4),
            ("Brass cube", 2, 3),
        ],
    },
    {
        "name": "Quiet morning",
        "price": "24.00",
        "stock": 0,
        "is_featured": False,
        "ordering": 4,
        "description": (
            "Pale rose quartz and pearls with hematite spacers. Currently "
            "resting until the next batch of pearls arrives."
        ),
        "composition": [
            ("Rose quartz round", 0, 5),
            ("Pearl round", 1, 2),
            ("Hematite cube", 2, 2),
        ],
    },
]


class Command(BaseCommand):
    help = "Seed the catalog with a small set of beads and bracelets (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        beads = {}
        beads_created = 0
        for name, bead_type, color, size, price, stock in BEADS:
            bead, created = Bead.objects.get_or_create(
                name=name,
                defaults={
                    "bead_type": bead_type,
                    "color_hex": color,
                    "size_mm": Decimal(size),
                    "price": Decimal(price),
                    "stock": stock,
                    "is_active": True,
                },
            )
            beads[name] = bead
            beads_created += int(created)

        bracelets_created = 0
        for data in BRACELETS:
            bracelet, created = Bracelet.objects.get_or_create(
                name=data["name"],
                defaults={
                    "price": Decimal(data["price"]),
                    "stock": data["stock"],
                    "is_featured": data["is_featured"],
                    "ordering": data["ordering"],
                    "description": data["description"],
                    "is_active": True,
                },
            )
            bracelets_created += int(created)

            if not bracelet.composition.exists():
                BraceletBead.objects.bulk_create(
                    [
                        BraceletBead(
                            bracelet=bracelet,
                            bead=beads[bead_name],
                            position=position,
                            quantity=quantity,
                        )
                        for bead_name, position, quantity in data["composition"]
                    ]
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Catalog ready: {beads_created} new bead(s), "
                f"{bracelets_created} new bracelet(s), "
                f"{Bead.objects.count()} beads and {Bracelet.objects.count()} "
                "bracelets in total."
            )
        )
