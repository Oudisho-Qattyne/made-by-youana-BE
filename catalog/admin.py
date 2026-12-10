from django.contrib import admin

from .models import Bead, Bracelet, BraceletBead, BraceletImage


class BraceletBeadInline(admin.TabularInline):
    model = BraceletBead
    extra = 0
    autocomplete_fields = ("bead",)


class BraceletImageInline(admin.TabularInline):
    model = BraceletImage
    extra = 0


@admin.register(Bead)
class BeadAdmin(admin.ModelAdmin):
    list_display = ("name", "bead_type", "color_hex", "size_mm", "price", "stock", "is_active")
    list_filter = ("bead_type", "is_active")
    search_fields = ("name", "color_hex")
    ordering = ("name",)


@admin.register(Bracelet)
class BraceletAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "price", "stock", "is_featured", "is_active", "ordering")
    list_filter = ("is_featured", "is_active")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (BraceletBeadInline, BraceletImageInline)
