"""Branding, contact details and shop defaults.

There is exactly one row (`pk=1`). `get_solo()` creates it on demand, so every
read and the order services can rely on it existing.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from catalog.validators import validate_image_upload, validate_video_upload


class SiteSettings(models.Model):
    class Locale(models.TextChoices):
        EN = "en", "English"
        AR = "ar", "العربية"
        NL = "nl", "Nederlands"

    # The primary key is pinned to 1 so a second row is impossible by accident.
    singleton_id = models.PositiveSmallIntegerField(
        primary_key=True, default=1, editable=False
    )

    shop_name = models.CharField(max_length=120, default="made by youana")
    tagline = models.CharField(
        max_length=160, default="Handmade bracelets, one bead at a time"
    )
    logo = models.ImageField(
        upload_to="site/logo/",
        blank=True,
        validators=[validate_image_upload],
    )
    splash_video = models.FileField(
        upload_to="site/splash/",
        blank=True,
        validators=[validate_video_upload],
    )

    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=32, blank=True)
    instagram_url = models.URLField(blank=True)
    whatsapp_url = models.URLField(blank=True)

    default_locale = models.CharField(
        max_length=2, choices=Locale.choices, default=Locale.EN
    )
    delivery_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=3, default=settings.DEFAULT_CURRENCY)
    announcement = models.CharField(max_length=200, blank=True)
    is_maintenance = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "site settings"
        verbose_name_plural = "site settings"

    def __str__(self) -> str:
        return self.shop_name

    def save(self, *args, **kwargs):
        self.singleton_id = 1
        # A hand-built second instance updates the singleton instead of
        # tripping the primary key.
        if self._state.adding and type(self).objects.filter(pk=1).exists():
            # Keep the original creation stamp: auto_now_add is skipped on
            # updates, and the column is NOT NULL.
            if not self.created_at:
                self.created_at = (
                    type(self).objects.filter(pk=1).values_list(
                        "created_at", flat=True
                    )[0]
                )
            self._state.adding = False
            kwargs["force_update"] = True
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls) -> "SiteSettings":
        instance = cls.objects.filter(pk=1).first()
        if instance is None:
            instance = cls.objects.create(pk=1)
        return instance
