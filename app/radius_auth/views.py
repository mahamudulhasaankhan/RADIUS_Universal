from django.db import connections
from django.db.utils import OperationalError
from django.http import JsonResponse


def healthz(request):
    """Lightweight health probe — no auth, no sensitive data."""
    try:
        connections['default'].cursor()
        db_ok = True
    except OperationalError:
        db_ok = False

    payload = {
        'status': 'ok' if db_ok else 'degraded',
        'checks': {'database': 'ok' if db_ok else 'error'},
    }
    return JsonResponse(payload, status=200 if db_ok else 503)
