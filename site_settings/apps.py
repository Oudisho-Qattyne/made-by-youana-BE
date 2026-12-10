from django.apps import AppConfig


class SiteSettingsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "site_settings"
    label = "site"
    verbose_name = "Site settings"

    def ready(self) -> None:
        from . import signals  # noqa: F401
