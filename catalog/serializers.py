"""Read and write shapes for the catalog.

Public screens get the summary/detail serializers; the back office gets the
write serializers, which also accept multipart uploads and a JSON composition.
"""
import json
from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from .models import Bead, Bracelet, BraceletBead, BraceletImage
from .validators import validate_image_upload

MIN_PRICE = Decimal("0.01")


def image_url(serializer, field) -> str | None:
    if not field:
        return None
    request = serializer.context.get("request")
    url = field.url
    return request.build_absolute_uri(url) if request else url


# ---------------------------------------------------------------------------
# Beads
# ---------------------------------------------------------------------------
class BeadSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Bead
        fields = (
            "id",
            "name",
            "bead_type",
            "color_hex",
            "size_mm",
            "price",
            "stock",
            "image",
            "is_active",
        )

    def get_image(self, obj) -> str | None:
        return image_url(self, obj.image)


class BeadWriteSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(
        required=False, allow_null=True, validators=[validate_image_upload]
    )

    class Meta:
        model = Bead
        fields = (
            "id",
            "name",
            "bead_type",
            "color_hex",
            "size_mm",
            "price",
            "stock",
            "image",
            "is_active",
        )
        read_only_fields = ("id",)

    def validate_price(self, value):
        if value < MIN_PRICE:
            raise serializers.ValidationError("Price must be at least 0.01.")
        return value

    def validate_size_mm(self, value):
        if value <= 0:
            raise serializers.ValidationError("Size must be greater than zero.")
        return value


# ---------------------------------------------------------------------------
# Bracelets — read
# ---------------------------------------------------------------------------
class BraceletImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = BraceletImage
        fields = ("id", "image", "alt_text", "position")

    def get_image(self, obj) -> str | None:
        return image_url(self, obj.image)


class BraceletBeadSerializer(serializers.ModelSerializer):
    bead = BeadSerializer(read_only=True)

    class Meta:
        model = BraceletBead
        fields = ("id", "position", "quantity", "bead")


class BraceletSummarySerializer(serializers.ModelSerializer):
    cover_image = serializers.SerializerMethodField()
    bead_count = serializers.IntegerField(
        source="composition_count", read_only=True, default=0
    )

    class Meta:
        model = Bracelet
        fields = (
            "id",
            "name",
            "slug",
            "price",
            "stock",
            "cover_image",
            "is_featured",
            "ordering",
            "bead_count",
        )

    def get_cover_image(self, obj) -> str | None:
        return image_url(self, obj.cover_image)


class BraceletDetailSerializer(BraceletSummarySerializer):
    images = BraceletImageSerializer(many=True, read_only=True)
    composition = BraceletBeadSerializer(many=True, read_only=True)

    class Meta(BraceletSummarySerializer.Meta):
        fields = (
            *BraceletSummarySerializer.Meta.fields,
            "description",
            "images",
            "composition",
            "is_active",
            "created_at",
        )


# ---------------------------------------------------------------------------
# Bracelets — write
# ---------------------------------------------------------------------------
class CompositionEntrySerializer(serializers.Serializer):
    bead = serializers.PrimaryKeyRelatedField(queryset=Bead.objects.all())
    position = serializers.IntegerField(min_value=0)
    quantity = serializers.IntegerField(min_value=1, max_value=999)


class CompositionField(serializers.ListField):
    """Accepts a JSON string (multipart) or a list (JSON body)."""

    child = CompositionEntrySerializer()

    def to_internal_value(self, data):
        # A multipart form encodes the JSON blob as a one-item list.
        if (
            isinstance(data, list)
            and len(data) == 1
            and isinstance(data[0], str)
        ):
            data = data[0]
        if isinstance(data, str):
            if not data.strip():
                return []
            try:
                data = json.loads(data)
            except ValueError as exc:
                raise serializers.ValidationError(
                    "Composition must be valid JSON."
                ) from exc
        if data is None:
            return []
        if not isinstance(data, list):
            raise serializers.ValidationError("Composition must be a list.")
        return [self.child.run_validation(item) for item in data]


class BraceletWriteSerializer(serializers.ModelSerializer):
    slug = serializers.CharField(read_only=True)
    cover_image = serializers.ImageField(
        required=False, allow_null=True, validators=[validate_image_upload]
    )
    images = serializers.ListField(
        child=serializers.ImageField(validators=[validate_image_upload]),
        required=False,
        write_only=True,
        max_length=12,
    )
    remove_image_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, write_only=True
    )
    composition = CompositionField(required=False)

    class Meta:
        model = Bracelet
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "price",
            "stock",
            "cover_image",
            "images",
            "remove_image_ids",
            "composition",
            "is_featured",
            "is_active",
            "ordering",
        )
        read_only_fields = ("id", "slug")

    def validate_price(self, value):
        if value < MIN_PRICE:
            raise serializers.ValidationError("Price must be at least 0.01.")
        return value

    def validate_composition(self, value):
        positions = [entry["position"] for entry in value]
        if len(positions) != len(set(positions)):
            raise serializers.ValidationError(
                "Each position may only be used once."
            )
        return value

    def _replace_composition(self, bracelet, composition):
        bracelet.composition.all().delete()
        BraceletBead.objects.bulk_create(
            [
                BraceletBead(
                    bracelet=bracelet,
                    bead=entry["bead"],
                    position=entry["position"],
                    quantity=entry["quantity"],
                )
                for entry in composition
            ]
        )

    def _add_images(self, bracelet, images):
        existing = bracelet.images.count()
        BraceletImage.objects.bulk_create(
            [
                BraceletImage(
                    bracelet=bracelet, image=image, position=existing + index
                )
                for index, image in enumerate(images)
            ]
        )

    @transaction.atomic
    def create(self, validated_data):
        images = validated_data.pop("images", [])
        validated_data.pop("remove_image_ids", None)
        composition = validated_data.pop("composition", [])
        bracelet = Bracelet.objects.create(**validated_data)
        self._replace_composition(bracelet, composition)
        self._add_images(bracelet, images)
        return bracelet

    @transaction.atomic
    def update(self, instance, validated_data):
        images = validated_data.pop("images", [])
        remove_ids = validated_data.pop("remove_image_ids", [])
        composition = validated_data.pop("composition", None)

        for attribute, value in validated_data.items():
            setattr(instance, attribute, value)
        instance.save()

        if composition is not None:
            self._replace_composition(instance, composition)
        if remove_ids:
            BraceletImage.objects.filter(
                bracelet=instance, id__in=remove_ids
            ).delete()
        if images:
            self._add_images(instance, images)
        return instance
