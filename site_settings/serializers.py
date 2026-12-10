"""Public and owner write shapes for the branding singleton."""
from django.conf import settings
from rest_framework import serializers

from catalog.validators import validate_image_upload, validate_video_upload

from .models import SiteSettings


def _file_url(serializer, field) -> str | None:
    if not field:
        return None
    request = serializer.context.get("request")
    url = field.url
    return request.build_absolute_uri(url) if request else url


class PublicSiteSettingsSerializer(serializers.ModelSerializer):
    logo = serializers.SerializerMethodField()
    splash_video = serializers.SerializerMethodField()

    class Meta:
        model = SiteSettings
        fields = (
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
        )

    def get_logo(self, obj) -> str | None:
        return _file_url(self, obj.logo)

    def get_splash_video(self, obj) -> str | None:
        return _file_url(self, obj.splash_video)


class SiteSettingsWriteSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(
        required=False,
        allow_null=True,
        validators=[validate_image_upload],
    )
    splash_video = serializers.FileField(
        required=False,
        allow_null=True,
        validators=[validate_video_upload],
    )

    class Meta:
        model = SiteSettings
        fields = (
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
        )

    def validate_delivery_fee(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError(
                "The delivery fee cannot be negative."
            )
        return value

    def validate_currency(self, value: str) -> str:
        cleaned = (value or "").strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise serializers.ValidationError("Use a 3-letter currency code, e.g. EUR.")
        return cleaned

    def validate_shop_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("The shop needs a name.")
        return cleaned
