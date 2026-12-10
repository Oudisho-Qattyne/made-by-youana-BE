"""Site settings business rules live here; views only translate HTTP."""
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache

from ..models import SiteSettings

CACHE_KEY = "site:settings:v1"
PUBLIC_CACHE_KEY = "site:public:v1"
CACHE_SECONDS = 300


def get_site_settings() -> SiteSettings:
    """The singleton, cached so every page read does not hit the database."""
    instance = cache.get(CACHE_KEY)
    if instance is None:
        instance = SiteSettings.get_solo()
        cache.set(CACHE_KEY, instance, CACHE_SECONDS)
    return instance


def clear_site_settings_cache() -> None:
    cache.delete(CACHE_KEY)
    cache.delete(PUBLIC_CACHE_KEY)


def delivery_fee() -> Decimal:
    """The configured fee, with the environment constant as a fallback."""
    fee = get_site_settings().delivery_fee
    if fee is None:
        return Decimal(str(settings.DEFAULT_DELIVERY_FEE))
    return fee


def currency() -> str:
    return get_site_settings().currency or settings.DEFAULT_CURRENCY
