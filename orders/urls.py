from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    AddressViewSet,
    AdminDeliveryWindowViewSet,
    OrderStatusView,
    OrderViewSet,
    PublicDeliveryWindowListView,
)

router = SimpleRouter()
router.register("addresses", AddressViewSet, basename="address")
router.register(
    "admin/windows", AdminDeliveryWindowViewSet, basename="admin-window"
)

urlpatterns = [
    path(
        "delivery-windows/",
        PublicDeliveryWindowListView.as_view(),
        name="delivery-window-list",
    ),
    path(
        "<str:number>/status/",
        OrderStatusView.as_view(),
        name="order-status",
    ),
    path("", OrderViewSet.as_view({"get": "list", "post": "create"}), name="order-list"),
    # Registered routes must be matched before the order-number catch-all.
    *router.urls,
    path(
        "<str:number>/",
        OrderViewSet.as_view({"get": "retrieve"}),
        name="order-detail",
    ),
]
