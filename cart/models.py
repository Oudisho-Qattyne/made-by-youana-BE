"""Server-side cart: one row per customer per bracelet."""
from django.conf import settings
from django.db import models


class CartItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items"
    )
    bracelet = models.ForeignKey(
        "catalog.Bracelet", on_delete=models.CASCADE, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "bracelet"], name="cart_unique_user_bracelet"
            )
        ]
        verbose_name = "cart item"
        verbose_name_plural = "cart items"

    def __str__(self) -> str:
        return f"{self.user} · {self.bracelet} ×{self.quantity}"
