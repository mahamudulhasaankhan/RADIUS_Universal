from django.db import connections
from django.db.utils import OperationalError
from django.http import JsonResponse

from .models import SiteSettings


def healthz(request):
    """Lightweight health probe — no auth, no sensitive data."""
    try:
        connections['default'].cursor()
        db_ok = True
    except OperationalError:
        db_ok = False

    maintenance = False
    if db_ok:
        try:
            maintenance = SiteSettings.get().maintenance_mode
        except Exception:
            maintenance = False

    status_ok = db_ok and not maintenance
    payload = {
        "status": "ok" if status_ok else "degraded",
        "checks": {
            "database": "ok" if db_ok else "error",
            "maintenance": "on" if maintenance else "off",
        },
    }
    return JsonResponse(payload, status=200 if status_ok else 503)
