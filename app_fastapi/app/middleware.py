import ipaddress

from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import PlainTextResponse

from app.database import SessionLocal
from app.models import SiteSettings


class IPAllowlistMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/healthz"):
            return await call_next(request)

        try:
            allowed_text = await run_in_threadpool(self._allowed_text)
        except Exception:
            # Keep app available if the optional setting has not been seeded yet.
            allowed_text = ""

        allowed = [entry.strip() for entry in allowed_text.split(",") if entry.strip()]
        if allowed:
            remote = request.client.host if request.client else ""
            if remote in ("127.0.0.1", "::1"):
                forwarded = request.headers.get("x-forwarded-for", "")
                if forwarded:
                    remote = forwarded.split(",", 1)[0].strip()
            if not self._is_allowed(remote, allowed):
                return PlainTextResponse("Forbidden: source IP is not allow-listed.", status_code=403)

        return await call_next(request)

    @staticmethod
    def _allowed_text():
        with SessionLocal() as db:
            return db.query(SiteSettings.allowed_ips).filter(SiteSettings.id == 1).scalar() or ""

    @staticmethod
    def _is_allowed(ip, entries):
        try:
            address = ipaddress.ip_address(ip)
        except ValueError:
            return False
        for entry in entries:
            try:
                if address in ipaddress.ip_network(entry, strict=False):
                    return True
            except ValueError:
                try:
                    if address == ipaddress.ip_address(entry):
                        return True
                except ValueError:
                    continue
        return False