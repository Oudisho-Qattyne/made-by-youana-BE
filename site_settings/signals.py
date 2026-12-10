"""Keep storage and the settings cache in step with the database."""
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import SiteSettings
from .services import clear_site_settings_cache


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


@receiver(pre_save, sender=SiteSettings)
def site_replace_files(sender, instance, **kwargs):
    _delete_replaced_file(sender, instance, "logo")
    _delete_replaced_file(sender, instance, "splash_video")


@receiver(post_delete, sender=SiteSettings)
def site_delete_files(sender, instance, **kwargs):
    _delete_file(instance.logo)
    _delete_file(instance.splash_video)


@receiver(post_save, sender=SiteSettings)
@receiver(post_delete, sender=SiteSettings)
def site_clear_cache(sender, instance, **kwargs):
    clear_site_settings_cache()
