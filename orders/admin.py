from django.contrib import admin

from .models import Address, DeliveryWindow, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("bracelet", "name", "unit_price", "quantity", "line_total")
    can_delete = False


@admin.register(DeliveryWindow)
class DeliveryWindowAdmin(admin.ModelAdmin):
    list_display = ("start_date", "end_date", "capacity", "is_active")
    list_filter = ("is_active",)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("full_name", "city", "user", "is_default")
    search_fields = ("full_name", "city", "user__email")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "customer", "status", "total", "created_at")
    list_filter = ("status", "payment_method")
    search_fields = ("number", "customer__email", "full_name")
    inlines = (OrderItemInline,)
    readonly_fields = ("number", "stock_committed")
