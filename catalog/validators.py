"""Upload and field validators for the catalog.

The size limits live in settings (`CATALOG_MAX_IMAGE_MB`,
`CATALOG_MAX_VIDEO_MB`) so they can be tuned per environment without touching
code.
"""
import os
import re

from django.conf import settings
from django.core.exceptions import ValidationError

ALLOWED_IMAGE_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

ALLOWED_VIDEO_CONTENT_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}

COLOR_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate_color_hex(value: str) -> None:
    if not COLOR_HEX_RE.match(value or ""):
        raise ValidationError("Use a colour like #a3502f (6 hex digits).")


def max_image_mb() -> float:
    return float(getattr(settings, "CATALOG_MAX_IMAGE_MB", 5))


def max_video_mb() -> float:
    return float(getattr(settings, "CATALOG_MAX_VIDEO_MB", 25))


def validate_image_upload(file) -> None:
    """Type and size check shared by beads, covers and gallery images."""
    limit_mb = max_image_mb()
    size = getattr(file, "size", None)
    if size is not None and size > limit_mb * 1024 * 1024:
        raise ValidationError(f"Images must be smaller than {limit_mb:g} MB.")

    name = getattr(file, "name", "") or ""
    extension = os.path.splitext(name)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Upload a JPEG, PNG or WebP image.")

    content_type = getattr(file, "content_type", "") or ""
    if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise ValidationError("Upload a JPEG, PNG or WebP image.")


def validate_video_upload(file) -> None:
    """Type and size check for the splash video."""
    limit_mb = max_video_mb()
    size = getattr(file, "size", None)
    if size is not None and size > limit_mb * 1024 * 1024:
        raise ValidationError(f"Videos must be smaller than {limit_mb:g} MB.")

    name = getattr(file, "name", "") or ""
    extension = os.path.splitext(name)[1].lower()
    if extension not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValidationError("Upload an MP4, WebM or MOV video.")

    content_type = getattr(file, "content_type", "") or ""
    if content_type and content_type not in ALLOWED_VIDEO_CONTENT_TYPES:
        raise ValidationError("Upload an MP4, WebM or MOV video.")
