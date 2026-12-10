"""Order numbers: `BR-YYYY-0001`, one counter per calendar year."""
from django.db import transaction
from django.utils import timezone

from ..models import OrderSequence


def next_order_number(year: int | None = None) -> str:
    """Must be called inside `transaction.atomic` (the caller needs the lock)."""
    year = year or timezone.localdate().year

    # `get_or_create` handles the first-order race with its own savepoint.
    OrderSequence.objects.get_or_create(year=year)
    sequence = OrderSequence.objects.select_for_update().get(year=year)
    sequence.last_number += 1
    sequence.save(update_fields=["last_number"])
    return f"BR-{year}-{sequence.last_number:04d}"


def peek_next_order_number(year: int | None = None) -> str:
    year = year or timezone.localdate().year
    with transaction.atomic():
        return next_order_number(year)
