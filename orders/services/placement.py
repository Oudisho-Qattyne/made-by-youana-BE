"""Place an order from the server-side cart, atomically."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from cart.models import CartItem
from site_settings.services import currency, delivery_fee

from ..models import DeliveryWindow, Order, OrderItem
from .errors import OrderError
from .numbering import next_order_number


@transaction.atomic
def place_order(*, user, address, delivery_window: DeliveryWindow, notes: str = "") -> Order:
    if address.user_id != user.id:
        raise OrderError("That address does not belong to you.", "address")

    items = list(
        CartItem.objects.filter(user=user).select_related("bracelet")
    )
    if not items:
        raise OrderError("Your cart is empty.", "empty_cart")

    unavailable = [
        item.bracelet.name
        for item in items
        if not item.bracelet.is_active or item.bracelet.stock < item.quantity
    ]
    if unavailable:
        raise OrderError(
            "These pieces are no longer available in the requested quantity: "
            + ", ".join(unavailable),
            "unavailable",
        )

    window = (
        DeliveryWindow.objects.select_for_update().get(pk=delivery_window.pk)
    )
    today = timezone.localdate()
    if not window.is_active or window.end_date < today:
        raise OrderError("That delivery window is no longer available.", "window")

    used = (
        Order.objects.filter(delivery_window=window)
        .exclude(status=Order.Status.CANCELLED)
        .count()
    )
    if window.capacity is not None and used >= window.capacity:
        raise OrderError("That delivery window is full.", "window_full")

    subtotal = sum(
        (item.bracelet.price * item.quantity for item in items),
        start=Decimal("0.00"),
    )
    fee = delivery_fee()
    order = Order.objects.create(
        number=next_order_number(),
        customer=user,
        full_name=address.full_name,
        phone=address.phone,
        street=address.street,
        city=address.city,
        postal_code=address.postal_code,
        delivery_window=window,
        delivery_fee=fee,
        subtotal=subtotal,
        total=subtotal + fee,
        currency=currency(),
        notes=notes,
        payment_method=Order.PaymentMethod.CASH_ON_DELIVERY,
    )

    OrderItem.objects.bulk_create(
        [
            OrderItem(
                order=order,
                bracelet=item.bracelet,
                name=item.bracelet.name,
                unit_price=item.bracelet.price,
                quantity=item.quantity,
                line_total=item.bracelet.price * item.quantity,
            )
            for item in items
        ]
    )

    CartItem.objects.filter(user=user).delete()
    return order
