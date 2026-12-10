"""Order payloads: customers get their own order, the owner gets the queue view."""
from django.db.models import Count, Q
from rest_framework import serializers

from .models import Address, DeliveryWindow, Order, OrderItem
from .services import allowed_transitions, place_order


def window_usage(window: DeliveryWindow) -> tuple[int, int | None]:
    used = getattr(window, "used_count", None)
    if used is None:
        used = window.orders.exclude(status=Order.Status.CANCELLED).count()
    remaining = None if window.capacity is None else max(window.capacity - used, 0)
    return used, remaining


class DeliveryWindowSerializer(serializers.ModelSerializer):
    orders_count = serializers.SerializerMethodField()
    remaining = serializers.SerializerMethodField()

    class Meta:
        model = DeliveryWindow
        fields = (
            "id",
            "start_date",
            "end_date",
            "capacity",
            "is_active",
            "note",
            "orders_count",
            "remaining",
        )

    def get_orders_count(self, obj) -> int:
        return window_usage(obj)[0]

    def get_remaining(self, obj) -> int | None:
        return window_usage(obj)[1]


class DeliveryWindowWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryWindow
        fields = ("id", "start_date", "end_date", "capacity", "is_active", "note")

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError(
                {"end_date": "The end date cannot be before the start date."}
            )
        capacity = attrs.get(
            "capacity", getattr(self.instance, "capacity", None)
        )
        if capacity is not None and capacity < 1:
            raise serializers.ValidationError(
                {"capacity": "Capacity must be at least 1."}
            )
        return attrs


class AddressSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Address
        fields = (
            "id",
            "user",
            "label",
            "full_name",
            "phone",
            "street",
            "city",
            "postal_code",
            "notes",
            "is_default",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")

    def create(self, validated_data):
        user = self.context["request"].user
        if not Address.objects.filter(user=user).exists():
            validated_data["is_default"] = True
        return Address.objects.create(user=user, **validated_data)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = (
            "id",
            "bracelet",
            "name",
            "unit_price",
            "quantity",
            "line_total",
        )


class CustomerOrderSummarySerializer(serializers.ModelSerializer):
    item_count = serializers.SerializerMethodField()
    item_names = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Order
        fields = (
            "number",
            "status",
            "status_display",
            "subtotal",
            "delivery_fee",
            "total",
            "currency",
            "item_count",
            "item_names",
            "delivery_window",
            "created_at",
        )

    def get_item_count(self, obj) -> int:
        return sum(item.quantity for item in obj.items.all())

    def get_item_names(self, obj) -> list[str]:
        return [item.name for item in obj.items.all()]


class CustomerOrderDetailSerializer(CustomerOrderSummarySerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    window = DeliveryWindowSerializer(source="delivery_window", read_only=True)

    class Meta(CustomerOrderSummarySerializer.Meta):
        fields = (
            *CustomerOrderSummarySerializer.Meta.fields,
            "items",
            "window",
            "full_name",
            "phone",
            "street",
            "city",
            "postal_code",
            "notes",
            "payment_method",
            "updated_at",
        )


class AdminOrderSummarySerializer(CustomerOrderSummarySerializer):
    customer = serializers.SerializerMethodField()

    class Meta(CustomerOrderSummarySerializer.Meta):
        fields = (
            *CustomerOrderSummarySerializer.Meta.fields,
            "customer",
        )

    def get_customer(self, obj) -> dict:
        return {
            "id": obj.customer_id,
            "email": obj.customer.email,
            "display_name": obj.customer.display_name,
        }


class AdminOrderDetailSerializer(AdminOrderSummarySerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    window = DeliveryWindowSerializer(source="delivery_window", read_only=True)
    allowed_transitions = serializers.SerializerMethodField()

    def get_allowed_transitions(self, obj) -> list[str]:
        return allowed_transitions(obj.status)

    class Meta(AdminOrderSummarySerializer.Meta):
        fields = (
            *AdminOrderSummarySerializer.Meta.fields,
            "items",
            "window",
            "full_name",
            "phone",
            "street",
            "city",
            "postal_code",
            "notes",
            "payment_method",
            "stock_committed",
            "allowed_transitions",
            "updated_at",
        )


class OrderCreateSerializer(serializers.Serializer):
    address = serializers.PrimaryKeyRelatedField(queryset=Address.objects.all())
    delivery_window = serializers.PrimaryKeyRelatedField(
        queryset=DeliveryWindow.objects.all()
    )
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate_address(self, value):
        request = self.context["request"]
        if value.user_id != request.user.id:
            raise serializers.ValidationError("That address does not belong to you.")
        return value

    def create(self, validated_data):
        request = self.context["request"]
        return place_order(
            user=request.user,
            address=validated_data["address"],
            delivery_window=validated_data["delivery_window"],
            notes=validated_data.get("notes", ""),
        )


def annotate_windows(queryset):
    return queryset.annotate(
        used_count=Count(
            "orders", filter=~Q(orders__status=Order.Status.CANCELLED)
        )
    )
