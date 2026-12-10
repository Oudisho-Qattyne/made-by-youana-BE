from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from catalog.tests.utils import make_bracelet
from orders.models import Address, DeliveryWindow, Order, OrderItem


def make_window(*, days_ahead=2, length=5, capacity=None, is_active=True, **overrides):
    start = timezone.localdate() + timedelta(days=days_ahead)
    payload = {
        "start_date": start,
        "end_date": start + timedelta(days=length),
        "capacity": capacity,
        "is_active": is_active,
        "note": "Test window",
    }
    payload.update(overrides)
    return DeliveryWindow.objects.create(**payload)


def make_address(user, **overrides):
    payload = {
        "label": "Home",
        "full_name": "Noor Bakker",
        "phone": "+31 6 1234 5678",
        "street": "Prinsengracht 12",
        "city": "Amsterdam",
        "postal_code": "1015 DV",
    }
    payload.update(overrides)
    return Address.objects.create(user=user, **payload)


def make_order(*, customer, bracelet=None, quantity=2, window=None, number=None, **overrides):
    if bracelet is None:
        bracelet = make_bracelet(
            name="Ordered bracelet", price=Decimal("25.00"), stock=10
        )
    if window is None:
        window = make_window()
    subtotal = bracelet.price * quantity
    payload = {
        "number": number or "BR-2026-9001",
        "customer": customer,
        "full_name": "Noor Bakker",
        "phone": "+31 6 1234 5678",
        "street": "Prinsengracht 12",
        "city": "Amsterdam",
        "postal_code": "1015 DV",
        "delivery_window": window,
        "delivery_fee": Decimal("0.00"),
        "subtotal": subtotal,
        "total": subtotal,
        "notes": "",
    }
    payload.update(overrides)
    order = Order.objects.create(**payload)
    OrderItem.objects.create(
        order=order,
        bracelet=bracelet,
        name=bracelet.name,
        unit_price=bracelet.price,
        quantity=quantity,
        line_total=subtotal,
    )
    return order
