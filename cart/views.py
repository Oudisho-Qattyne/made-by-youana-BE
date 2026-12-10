"""Cart API.

All endpoints require a signed-in customer; guests keep their cart in the
browser and hand it over through `merge`.
"""
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Bracelet

from .models import CartItem
from .serializers import cart_payload


def _error(code: str, detail: str, **extra) -> Response:
    return Response(
        {"code": code, "detail": detail, **extra},
        status=status.HTTP_400_BAD_REQUEST,
    )


def _parse_quantity(raw, default: int | None = None) -> int | None:
    if raw is None:
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None
    return value if value >= 1 else None


class CartView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(cart_payload(request.user, request))

    def delete(self, request):
        CartItem.objects.filter(user=request.user).delete()
        return Response(
            cart_payload(request.user, request), status=status.HTTP_200_OK
        )


class CartItemsView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        bracelet_id = request.data.get("bracelet")
        bracelet = Bracelet.objects.filter(pk=bracelet_id).first()
        if bracelet is None:
            return _error("not_found", "That bracelet does not exist.")

        if not bracelet.is_active:
            return _error(
                "inactive",
                f"“{bracelet.name}” is no longer available.",
                bracelet=bracelet.name,
            )
        if bracelet.stock <= 0:
            return _error(
                "out_of_stock",
                f"“{bracelet.name}” is out of stock.",
                bracelet=bracelet.name,
            )

        requested = _parse_quantity(request.data.get("quantity"), default=1)
        if requested is None:
            return _error("invalid_quantity", "Quantity must be a whole number above zero.")

        item, _ = CartItem.objects.get_or_create(
            user=request.user, bracelet=bracelet, defaults={"quantity": 0}
        )
        wanted = item.quantity + requested
        target = min(wanted, bracelet.stock)
        item.quantity = target
        item.save(update_fields=["quantity", "updated_at"])

        return Response(
            {
                "item": next(
                    entry
                    for entry in cart_payload(request.user, request)["items"]
                    if entry["id"] == item.id
                ),
                "cart": cart_payload(request.user, request),
                "requested_quantity": wanted,
                "clamped": target < wanted,
            },
            status=status.HTTP_201_CREATED,
        )


class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_item(self, request, pk):
        return CartItem.objects.filter(user=request.user, pk=pk).first()

    def patch(self, request, pk):
        item = self._get_item(request, pk)
        if item is None:
            return Response(
                {"detail": "That cart item does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )

        requested = _parse_quantity(request.data.get("quantity"))
        if requested is None:
            return _error("invalid_quantity", "Quantity must be a whole number above zero.")

        stock = item.bracelet.stock
        if stock <= 0:
            return _error(
                "out_of_stock",
                f"“{item.bracelet.name}” is out of stock.",
            )

        item.quantity = min(requested, stock)
        item.save(update_fields=["quantity", "updated_at"])
        return Response(
            {
                "item": next(
                    entry
                    for entry in cart_payload(request.user, request)["items"]
                    if entry["id"] == item.id
                ),
                "cart": cart_payload(request.user, request),
                "requested_quantity": requested,
                "clamped": item.quantity < requested,
            }
        )

    def delete(self, request, pk):
        item = self._get_item(request, pk)
        if item is None:
            return Response(
                {"detail": "That cart item does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )
        item.delete()
        return Response(cart_payload(request.user, request))


class CartMergeView(APIView):
    """Adds a guest cart, clamping to stock and reporting what was skipped."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        raw_items = request.data.get("items", [])
        if not isinstance(raw_items, list):
            return _error("invalid_items", "Send a list of items to merge.")

        added: list[dict] = []
        skipped: list[dict] = []

        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            bracelet = Bracelet.objects.filter(pk=raw.get("bracelet")).first()
            quantity = _parse_quantity(raw.get("quantity"), default=1) or 1

            if bracelet is None:
                skipped.append(
                    {
                        "bracelet": raw.get("bracelet"),
                        "name": raw.get("name") or "",
                        "reason": "not_found",
                    }
                )
                continue
            if not bracelet.is_active:
                skipped.append(
                    {
                        "bracelet": bracelet.pk,
                        "name": bracelet.name,
                        "reason": "inactive",
                    }
                )
                continue
            if bracelet.stock <= 0:
                skipped.append(
                    {
                        "bracelet": bracelet.pk,
                        "name": bracelet.name,
                        "reason": "out_of_stock",
                    }
                )
                continue

            item, _ = CartItem.objects.get_or_create(
                user=request.user, bracelet=bracelet, defaults={"quantity": 0}
            )
            target = min(item.quantity + quantity, bracelet.stock)
            clamped = target < item.quantity + quantity
            item.quantity = target
            item.save(update_fields=["quantity", "updated_at"])
            added.append(
                {
                    "bracelet": bracelet.pk,
                    "name": bracelet.name,
                    "quantity": target,
                    "clamped": clamped,
                }
            )

        return Response(
            {
                "added": added,
                "skipped": skipped,
                "cart": cart_payload(request.user, request),
            }
        )
