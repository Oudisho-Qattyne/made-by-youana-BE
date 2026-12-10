"""Infrastructure endpoints that are not tied to a shop module."""
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET


@require_GET
def health(request):
    """Liveness probe used by Render and by the frontend's connection check."""
    return JsonResponse(
        {
            "status": "ok",
            "service": "made-by-youana-api",
            "version": "0.1.0",
            "time": timezone.now().isoformat(),
        }
    )
