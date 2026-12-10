"""Catalog: beads, bracelets, their bead composition and gallery images."""
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify

from .validators import validate_color_hex


class BeadType(models.TextChoices):
    ROUND = "round", "Round"
    FACETED = "faceted", "Faceted"
    OVAL = "oval", "Oval"
    CUBE = "cube", "Cube"
    STAR = "star", "Star"
    HEART = "heart", "Heart"


def unique_slug(instance, value: str) -> str:
    """`made by youana` → `made-by-youana`, with -2, -3… for collisions."""
    base = slugify(value)[:140] or "bracelet"
    candidate = base
    index = 2
    model = instance.__class__
    while model.objects.filter(slug=candidate).exclude(pk=instance.pk).exists():
        candidate = f"{base}-{index}"
        index += 1
    return candidate


class Bead(models.Model):
    name = models.CharField(max_length=120)
    bead_type = models.CharField(
        max_length=16, choices=BeadType.choices, default=BeadType.ROUND
    )
    color_hex = models.CharField(max_length=7, validators=[validate_color_hex])
    size_mm = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        validators=[MinValueValidator(Decimal("0.1"))],
    )
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to="catalog/beads/%Y/%m/", blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(
                fields=["bead_type", "is_active"],
                name="catalog_bead_type_active_idx",
            ),
            models.Index(fields=["is_active", "price"], name="catalog_bead_active_price_idx"),
        ]
        verbose_name = "bead"
        verbose_name_plural = "beads"

    def __str__(self) -> str:
        return f"{self.name} — {self.get_bead_type_display()} {self.size_mm} mm"


class Bracelet(models.Model):
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    cover_image = models.ImageField(
        upload_to="catalog/bracelets/covers/%Y/%m/", blank=True
    )
    stock = models.PositiveIntegerField(default=0)
    beads = models.ManyToManyField(
        Bead, through="BraceletBead", related_name="bracelets", blank=True
    )
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    ordering = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["ordering", "name", "id"]
        indexes = [
            models.Index(
                fields=["is_active", "is_featured"],
                name="catalog_bracelet_feat_active",
            ),
            models.Index(fields=["-created_at"], name="catalog_bracelet_created_idx"),
        ]
        verbose_name = "bracelet"
        verbose_name_plural = "bracelets"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        # The slug is created once and then stays stable, so shared links and
        # the designer's saved codes keep working after a rename.
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)


class BraceletImage(models.Model):
    bracelet = models.ForeignKey(
        Bracelet, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="catalog/bracelets/gallery/%Y/%m/")
    alt_text = models.CharField(max_length=160, blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "bracelet image"
        verbose_name_plural = "bracelet images"

    def __str__(self) -> str:
        return f"{self.bracelet.name} image {self.position}"


class BraceletBead(models.Model):
    """One bead slot in a bracelet — what the designer reads to rebuild it."""

    bracelet = models.ForeignKey(
        Bracelet, on_delete=models.CASCADE, related_name="composition"
    )
    bead = models.ForeignKey(
        Bead, on_delete=models.PROTECT, related_name="bracelet_links"
    )
    position = models.PositiveSmallIntegerField()
    quantity = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["bracelet", "position"],
                name="catalog_unique_bead_position",
            ),
        ]
        verbose_name = "bracelet bead"
        verbose_name_plural = "bracelet beads"

    def __str__(self) -> str:
        return f"{self.bracelet.name} · {self.bead.name} ×{self.quantity}"
