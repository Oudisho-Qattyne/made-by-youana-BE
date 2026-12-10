"""One resource: `GET /api/site/` public, `PATCH` owner-only."""
from django.core.cache import cache
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole

from .models import SiteSettings
from .serializers import PublicSiteSettingsSerializer, SiteSettingsWriteSerializer
from .services import (
    CACHE_SECONDS,
    PUBLIC_CACHE_KEY,
    clear_site_settings_cache,
)


class SiteSettingsView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method in {"PATCH", "PUT"}:
            return [IsAdminRole()]
        return [AllowAny()]

    def get(self, request):
        payload = cache.get(PUBLIC_CACHE_KEY)
        if payload is None:
            payload = PublicSiteSettingsSerializer(
                SiteSettings.get_solo(), context={"request": request}
            ).data
            cache.set(PUBLIC_CACHE_KEY, payload, CACHE_SECONDS)
        return Response(payload)

    def patch(self, request):
        serializer = SiteSettingsWriteSerializer(
            SiteSettings.get_solo(),
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        clear_site_settings_cache()
        return Response(
            PublicSiteSettingsSerializer(
                SiteSettings.get_solo(), context={"request": request}
            ).data,
            status=status.HTTP_200_OK,
        )

    def put(self, request):
        return self.patch(request)
