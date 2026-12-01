from django.db import connections
from django.db.utils import OperationalError
from django.http import HttpResponse, JsonResponse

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


def home(request):
    """Landing page at / — no redirect, URL stays on the IP."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>RADIUS Manager</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
           font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
           background: #f4f6f8; color: #2c3e50; }
    .card { background: #fff; border-radius: 8px; box-shadow: 0 6px 24px rgba(0,0,0,0.08);
            padding: 48px 56px; text-align: center; max-width: 520px; }
    h1 { font-size: 28px; margin: 0 0 12px; }
    p { color: #555; margin: 0 0 24px; }
    a.btn { display: inline-block; padding: 12px 28px; background: #2c3e50; color: #fff;
            text-decoration: none; border-radius: 6px; font-weight: 600; }
    a.btn:hover { background: #1a252f; }
    .links { margin-top: 18px; font-size: 13px; }
    .links a { color: #2c3e50; }
  </style>
</head>
<body>
  <div class="card">
    <h1>RADIUS Manager</h1>
    <p>Network access control portal</p>
    <a class="btn" href="/admin/">Open Admin Panel</a>
    <div class="links">
      <a href="/healthz/">Health</a> &middot; <a href="/admin/firewall-status/">Firewall status</a>
    </div>
  </div>
</body>
</html>"""
    return HttpResponse(html)
