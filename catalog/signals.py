"""Keep storage in step with the database.

When an image is replaced or its row is deleted, the old file is removed from
whichever storage is active (Supabase Storage in production, local disk in dev).
"""
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import Bead, Bracelet, BraceletImage


def _delete_file(field_file) -> None:
    if field_file and field_file.name:
        field_file.storage.delete(field_file.name)


def _delete_replaced_file(sender, instance, field_name: str) -> None:
    if not instance.pk:
        return
    old_name = (
        sender.objects.filter(pk=instance.pk)
        .values_list(field_name, flat=True)
        .first()
    )
    new_file = getattr(instance, field_name)
    if old_name and old_name != (new_file.name if new_file else None):
        new_file.storage.delete(old_name)


@receiver(pre_save, sender=Bead)
def bead_replace_image(sender, instance, **kwargs):
    _delete_replaced_file(sender, instance, "image")


@receiver(post_delete, sender=Bead)
def bead_delete_image(sender, instance, **kwargs):
    _delete_file(instance.image)


@receiver(pre_save, sender=Bracelet)
def bracelet_replace_cover(sender, instance, **kwargs):
    _delete_replaced_file(sender, instance, "cover_image")


@receiver(post_delete, sender=Bracelet)
def bracelet_delete_cover(sender, instance, **kwargs):
    _delete_file(instance.cover_image)


@receiver(post_delete, sender=BraceletImage)
def bracelet_image_delete_file(sender, instance, **kwargs):
    _delete_file(instance.image)
