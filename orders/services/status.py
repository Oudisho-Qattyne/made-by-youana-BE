"""Owner-driven status changes, with stock committed exactly once."""
from django.db import transaction
from django.db.models import F, Value
from django.db.models.functions import Greatest

from catalog.models import Bracelet

from ..models import Order
from .errors import OrderError

S = Order.Status

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    S.PENDING: {S.CONFIRMED, S.CANCELLED},
    S.CONFIRMED: {S.IN_PRODUCTION, S.CANCELLED},
    S.IN_PRODUCTION: {S.READY, S.CANCELLED},
    S.READY: {S.SHIPPED, S.CANCELLED},
    S.SHIPPED: {S.DELIVERED},
    S.DELIVERED: set(),
    S.CANCELLED: set(),
}


def allowed_transitions(status: str) -> list[str]:
    return sorted(ALLOWED_TRANSITIONS.get(status, set()))


def _adjust_stock(order: Order, direction: int) -> None:
    """direction +1 puts stock back, -1 takes it out. Floors at zero."""
    for item in order.items.select_related("bracelet"):
        if item.bracelet_id is None:
            continue
        Bracelet.objects.filter(pk=item.bracelet_id).update(
            stock=Greatest(F("stock") + direction * item.quantity, Value(0))
        )


@transaction.atomic
def change_status(order: Order, new_status: str) -> Order:
    locked = Order.objects.select_for_update().get(pk=order.pk)

    if new_status not in Order.Status.values:
        raise OrderError("Unknown order status.", "invalid_status")

    # Repeating the same status is a no-op, never a second stock movement.
    if new_status == locked.status:
        return locked

    if new_status not in ALLOWED_TRANSITIONS.get(locked.status, set()):
        raise OrderError(
            f"Cannot move an order from {locked.status} to {new_status}.",
            "invalid_transition",
        )

    if new_status == Order.Status.CONFIRMED and not locked.stock_committed:
        _adjust_stock(locked, -1)
        locked.stock_committed = True
    elif new_status == Order.Status.CANCELLED and locked.stock_committed:
        _adjust_stock(locked, +1)
        locked.stock_committed = False

    locked.status = new_status
    locked.save(update_fields=["status", "stock_committed", "updated_at"])
    return locked
