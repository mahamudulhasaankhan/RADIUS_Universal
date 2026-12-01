import html
import shutil
import subprocess

from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.utils.safestring import mark_safe

from .models import SiteSettings


@staff_member_required
def firewall_status(request):
    settings_obj = SiteSettings.get()
    allowed = settings_obj.allowed_ip_list()

    def run(cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            return (r.stdout or r.stderr or "").strip()
        except Exception as exc:
            return f"<error: {exc}>"

    ufw = run(["ufw", "status", "verbose"])
    listening = run(["ss", "-tlnp"])

    def esc(s):
        return html.escape(s)

    rows = []
    rows.append(f"<h2>Site Settings</h2>")
    rows.append(f"<p><b>Allowed IPs:</b> {esc(', '.join(allowed) if allowed else '(blank = allow all)')}</p>")
    rows.append(f"<p><b>Maintenance mode:</b> {'ON' if settings_obj.maintenance_mode else 'OFF'}</p>")
    rows.append(f"<p><b>Default permission level:</b> {esc(settings_obj.default_permission_level)}</p>")
    rows.append(f"<h2>UFW status</h2><pre>{esc(ufw)}</pre>")
    rows.append(f"<h2>Listening ports</h2><pre>{esc(listening)}</pre>")
    rows.append("<p><a href='/admin/radius_auth/sitesettings/1/change/'>Edit Site Settings</a></p>")

    body = "\n".join(rows)
    page = f"""<!DOCTYPE html><html><head><title>Firewall status</title>
<style>body{{font-family:monospace;padding:20px;background:#111;color:#eee}}pre{{background:#222;padding:12px;border-radius:6px;overflow:auto}}h2{{color:#4af}}</style>
</head><body><h1>Firewall / Port status</h1>{body}</body></html>"""
    return HttpResponse(page)
