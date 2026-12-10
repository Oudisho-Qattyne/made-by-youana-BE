"""Permission helpers shared by every app that owns customer records.

- `IsAdminRole`     — the shop owner (role == admin) or a Django superuser.
- `IsOwner`         — the signed-in customer owns the object. Writes only.
- `IsOwnerOrReadOnly` — everyone may read; only the owner may write.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Role

# Objects in this project name their owner differently per app: cart items use
# `user`, orders use `customer`, designs use `customer`. All three are checked.
OWNER_FIELDS = ("user", "customer", "owner")


def is_admin_user(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or getattr(user, "role", None) == Role.ADMIN)
    )


def get_owner(obj):
    for field in OWNER_FIELDS:
        if hasattr(obj, field):
            return getattr(obj, field)
    return None


class IsAdminRole(BasePermission):
    """Only the owner's account may continue."""

    message = "This action is limited to the shop owner."

    def has_permission(self, request, view) -> bool:
        return is_admin_user(request.user)


class IsOwner(BasePermission):
    """The record belongs to the signed-in user."""

    message = "You can only access your own records."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        return get_owner(obj) == request.user


class IsOwnerOrReadOnly(BasePermission):
    """Public reads, owner-only writes."""

    message = "You can only change your own records."

    def has_permission(self, request, view) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return get_owner(obj) == request.user
