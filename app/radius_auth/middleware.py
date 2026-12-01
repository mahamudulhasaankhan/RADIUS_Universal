import ipaddress

from django.http import HttpResponseForbidden

from .models import SiteSettings

EXEMPT_PREFIXES = ("/healthz", "/static/", "/media/")


class IPAllowlistMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if any(request.path.startswith(prefix) for prefix in EXEMPT_PREFIXES):
            return self.get_response(request)

        try:
            allowed = SiteSettings.get().allowed_ip_list()
        except Exception:
            allowed = []

        if allowed and not self._is_allowed(self._client_ip(request), allowed):
            return HttpResponseForbidden("Forbidden: your IP is not in the allow list.")

        return self.get_response(request)

    @staticmethod
    def _client_ip(request):
        remote = request.META.get("REMOTE_ADDR", "")
        # gunicorn sits behind Apache on localhost; trust X-Forwarded-For only then.
        if remote in ("127.0.0.1", "::1"):
            forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
            if forwarded:
                return forwarded.split(",")[0].strip()
        return remote

    @staticmethod
    def _is_allowed(ip, allowed):
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        for entry in allowed:
            try:
                if "/" in entry:
                    if addr in ipaddress.ip_network(entry, strict=False):
                        return True
                else:
                    if addr == ipaddress.ip_address(entry):
                        return True
            except ValueError:
                continue
        return False
