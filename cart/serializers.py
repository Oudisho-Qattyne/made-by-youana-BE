"""Cart payloads. Totals and stock state are computed from live catalog rows."""
from decimal import Decimal

from rest_framework import serializers

from catalog.serializers import BraceletSummarySerializer
from site_settings.services import currency, delivery_fee

from .models import CartItem


class CartItemSerializer(serializers.ModelSerializer):
    bracelet = BraceletSummarySerializer(read_only=True)
    line_total = serializers.SerializerMethodField()
    stock = serializers.IntegerField(source="bracelet.stock", read_only=True)
    is_available = serializers.SerializerMethodField()
    available_quantity = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "bracelet",
            "quantity",
            "stock",
            "is_available",
            "available_quantity",
            "line_total",
        )

    def get_line_total(self, obj) -> str:
        return str(obj.bracelet.price * obj.quantity)

    def get_is_available(self, obj) -> bool:
        return obj.bracelet.is_active and obj.bracelet.stock > 0

    def get_available_quantity(self, obj) -> int:
        return min(obj.bracelet.stock, obj.quantity)


def cart_payload(user, context=None) -> dict:
    items = (
        CartItem.objects.filter(user=user)
        .select_related("bracelet")
        .prefetch_related("bracelet__images")
    )
    serialized = CartItemSerializer(
        items, many=True, context=context or {}
    ).data
    # Decimal-safe sum from the model rows, not the string payload.
    subtotal = sum(
        (item.bracelet.price * item.quantity for item in items), start=0
    )
    issues = []
    for item in items:
        if not item.bracelet.is_active:
            reason = "inactive"
        elif item.bracelet.stock <= 0:
            reason = "out_of_stock"
        elif item.quantity > item.bracelet.stock:
            reason = "quantity"
        else:
            continue
        issues.append(
            {
                "item_id": item.id,
                "bracelet": item.bracelet.name,
                "reason": reason,
            }
        )
    fee = delivery_fee()
    return {
        "items": serialized,
        "currency": currency(),
        "item_count": sum(item["quantity"] for item in serialized),
        "line_count": len(serialized),
        "subtotal": str(subtotal),
        "delivery_fee": str(fee),
        "total": str(subtotal + fee),
        "issues": issues,
    }
