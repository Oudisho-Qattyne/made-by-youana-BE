"""Cart-to-order API: windows, saved addresses, orders and status changes."""
from django.db.models import F, Q
from django.utils import timezone
from rest_framework import filters, generics, mixins, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole, IsOwner, is_admin_user

from .models import Address, DeliveryWindow, Order
from .serializers import (
    AddressSerializer,
    AdminOrderDetailSerializer,
    AdminOrderSummarySerializer,
    CustomerOrderDetailSerializer,
    CustomerOrderSummarySerializer,
    DeliveryWindowSerializer,
    DeliveryWindowWriteSerializer,
    OrderCreateSerializer,
    annotate_windows,
)
from .services import ALLOWED_TRANSITIONS, OrderError, change_status


class PublicDeliveryWindowListView(generics.ListAPIView):
    """Windows a customer may pick right now: active, not past, not full."""

    permission_classes = [permissions.AllowAny]
    pagination_class = None
    serializer_class = DeliveryWindowSerializer

    def get_queryset(self):
        today = timezone.localdate()
        return (
            annotate_windows(
                DeliveryWindow.objects.filter(
                    is_active=True, end_date__gte=today
                )
            )
            .filter(Q(capacity__isnull=True) | Q(capacity__gt=F("used_count")))
            .order_by("start_date", "id")
        )


class AdminDeliveryWindowViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = DeliveryWindowSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["start_date", "end_date", "created_at"]
    ordering = ["-start_date"]

    def get_queryset(self):
        return annotate_windows(DeliveryWindow.objects.all())

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return DeliveryWindowWriteSerializer
        return DeliveryWindowSerializer

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        window = self.get_queryset().get(pk=response.data["id"])
        response.data = DeliveryWindowSerializer(window).data
        return response

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        window = self.get_object()
        response.data = DeliveryWindowSerializer(window).data
        return response


class AddressViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOwner]
    serializer_class = AddressSerializer
    pagination_class = None

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "number"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["number", "customer__email", "customer__display_name"]
    ordering_fields = ["created_at", "total"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = (
            Order.objects.select_related("customer", "delivery_window")
            .prefetch_related("items")
        )
        if not is_admin_user(self.request.user):
            queryset = queryset.filter(customer=self.request.user)
        status_param = self.request.query_params.get("status")
        if status_param in Order.Status.values:
            queryset = queryset.filter(status=status_param)
        return queryset

    def get_serializer_class(self):
        admin = is_admin_user(self.request.user)
        if self.action == "create":
            return OrderCreateSerializer
        if self.action == "retrieve":
            return (
                AdminOrderDetailSerializer if admin else CustomerOrderDetailSerializer
            )
        return AdminOrderSummarySerializer if admin else CustomerOrderSummarySerializer

    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        try:
            order = serializer.save()
        except OrderError as error:
            return Response(
                {"detail": error.detail, "code": error.code},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order = self.get_queryset().get(pk=order.pk)
        return Response(
            CustomerOrderDetailSerializer(
                order, context=self.get_serializer_context()
            ).data,
            status=status.HTTP_201_CREATED,
        )


class OrderStatusView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, number):
        order = Order.objects.filter(number=number).first()
        if order is None:
            return Response(
                {"detail": "That order does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )

        new_status = request.data.get("status")
        try:
            order = change_status(order, new_status)
        except OrderError as error:
            return Response(
                {
                    "detail": error.detail,
                    "code": error.code,
                    "allowed": sorted(
                        ALLOWED_TRANSITIONS.get(order.status, set())
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        order = (
            Order.objects.select_related("customer", "delivery_window")
            .prefetch_related("items")
            .get(pk=order.pk)
        )
        return Response(AdminOrderDetailSerializer(order).data)
