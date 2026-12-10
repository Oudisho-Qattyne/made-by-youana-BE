"""Catalog API.

Public viewsets are read-only and anonymous. Everything under
`/api/catalog/admin/` is owner-only.
"""
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from rest_framework import filters, permissions, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from accounts.permissions import IsAdminRole

from .models import Bead, Bracelet
from .serializers import (
    BeadSerializer,
    BeadWriteSerializer,
    BraceletDetailSerializer,
    BraceletSummarySerializer,
    BraceletWriteSerializer,
)


class BeadViewSet(viewsets.ReadOnlyModelViewSet):
    """The bead palette the 3D designer will read. Active beads only."""

    serializer_class = BeadSerializer
    permission_classes = [permissions.AllowAny]
    queryset = Bead.objects.filter(is_active=True)
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["name", "price", "size_mm", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        bead_type = self.request.query_params.get("bead_type")
        if bead_type:
            queryset = queryset.filter(bead_type=bead_type)
        return queryset


class BraceletViewSet(viewsets.ReadOnlyModelViewSet):
    """Public storefront feed: active bracelets, detail by slug."""

    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description"]
    ordering_fields = ["price", "name", "created_at", "ordering"]
    ordering = ["ordering", "name"]

    def get_queryset(self):
        queryset = (
            Bracelet.objects.filter(is_active=True)
            .annotate(composition_count=Count("composition"))
            .prefetch_related("images", "composition__bead")
        )
        featured = self.request.query_params.get("is_featured")
        if featured is not None and featured.lower() in {"true", "1", "yes"}:
            queryset = queryset.filter(is_featured=True)
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return BraceletDetailSerializer
        return BraceletSummarySerializer


class _MultipartDataMixin:
    """Merges repeated `images` files into serializer data for multipart posts."""

    def request_data(self, request):
        content_type = request.content_type or ""
        if not content_type.startswith("multipart/"):
            return request.data

        data = request.data.copy()
        files = request.FILES.getlist("images")
        if files:
            data.setlist("images", files)
        else:
            data.pop("images", None)
        return data


class AdminBeadViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    queryset = Bead.objects.all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "color_hex"]
    ordering_fields = ["name", "price", "stock", "created_at"]
    ordering = ["name"]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return BeadWriteSerializer
        return BeadSerializer

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        bead = self.get_queryset().get(pk=response.data["id"])
        response.data = BeadSerializer(
            bead, context=self.get_serializer_context()
        ).data
        return response

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        bead = self.get_object()
        response.data = BeadSerializer(
            bead, context=self.get_serializer_context()
        ).data
        return response

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "This bead is part of a bracelet. Remove it from the "
                        "composition before deleting it."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )


class AdminBraceletViewSet(_MultipartDataMixin, viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "price", "stock", "ordering", "created_at"]
    ordering = ["ordering", "name"]

    def get_queryset(self):
        return (
            Bracelet.objects.all()
            .annotate(composition_count=Count("composition"))
            .prefetch_related("images", "composition__bead")
        )

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return BraceletWriteSerializer
        return BraceletDetailSerializer

    def create(self, request, *args, **kwargs):
        serializer = BraceletWriteSerializer(
            data=self.request_data(request),
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        bracelet = serializer.save()
        bracelet = self.get_queryset().get(pk=bracelet.pk)
        headers = self.get_success_headers(
            BraceletDetailSerializer(bracelet).data
        )
        return Response(
            BraceletDetailSerializer(
                bracelet, context=self.get_serializer_context()
            ).data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = BraceletWriteSerializer(
            instance,
            data=self.request_data(request),
            partial=kwargs.get("partial", False),
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        bracelet = serializer.save()
        bracelet = self.get_queryset().get(pk=bracelet.pk)
        return Response(
            BraceletDetailSerializer(
                bracelet, context=self.get_serializer_context()
            ).data
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)
