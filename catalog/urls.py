from rest_framework.routers import SimpleRouter

from .views import (
    AdminBeadViewSet,
    AdminBraceletViewSet,
    BeadViewSet,
    BraceletViewSet,
)

public_router = SimpleRouter()
public_router.register("beads", BeadViewSet, basename="bead")
public_router.register("bracelets", BraceletViewSet, basename="bracelet")

admin_router = SimpleRouter()
admin_router.register("admin/beads", AdminBeadViewSet, basename="admin-bead")
admin_router.register(
    "admin/bracelets", AdminBraceletViewSet, basename="admin-bracelet"
)

urlpatterns = [*admin_router.urls, *public_router.urls]
