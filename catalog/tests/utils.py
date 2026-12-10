import base64

from django.core.files.uploadedfile import SimpleUploadedFile

# A real 1×1 transparent PNG, so Pillow/DRF accept the upload.
PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8"
    "z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def make_image(name: str = "bead.png", content_type: str = "image/png"):
    return SimpleUploadedFile(name, PNG_BYTES, content_type=content_type)


def make_bead(**overrides):
    from decimal import Decimal

    from catalog.models import Bead, BeadType

    payload = {
        "name": "Test bead",
        "bead_type": BeadType.ROUND,
        "color_hex": "#c98a3c",
        "size_mm": Decimal("8.0"),
        "price": Decimal("1.20"),
        "stock": 10,
    }
    payload.update(overrides)
    return Bead.objects.create(**payload)


def make_bracelet(**overrides):
    from decimal import Decimal

    from catalog.models import Bracelet

    payload = {
        "name": "Test bracelet",
        "price": Decimal("25.00"),
        "stock": 5,
    }
    payload.update(overrides)
    return Bracelet.objects.create(**payload)
