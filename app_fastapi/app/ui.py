import hmac
import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy import func

from app.database import SessionLocal
from app.models import (
    CallingStationId,
    DeviceGroup,
    Nas,
    NasPermission,
    RadAcct,
    RadPostAuth,
    RadUser,
    SiteSettings,
)


BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
router = APIRouter()


class UIAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        public_paths = ("/login", "/healthz", "/docs", "/redoc", "/openapi.json", "/assets")
        public_prefixes = ("/assets/", "/api/", "/sqladmin", "/admin")
        if path in public_paths or path.startswith(public_prefixes):
            return await call_next(request)
        if request.session.get("admin"):
            return await call_next(request)
        return RedirectResponse("/login", status_code=302)


NAV_ITEMS = [
    {"section": "Overview", "items": [{"label": "Dashboard", "href": "/", "icon": "⌂"}]},
    {
        "section": "Portal Management",
        "items": [{"label": "Site Settings", "href": "/settings", "icon": "⚙"}],
    },
    {
        "section": "RADIUS Management",
        "items": [
            {"label": "RADIUS Users", "href": "/users", "icon": "♙"},
            {"label": "Online Sessions", "href": "/sessions", "icon": "◉"},
            {"label": "Accounting Logs", "href": "/accounting", "icon": "▤"},
            {"label": "NAS Devices", "href": "/nas", "icon": "▣"},
            {"label": "Device Groups", "href": "/device-groups", "icon": "▦"},
            {"label": "NAS Permissions", "href": "/permissions", "icon": "♧"},
            {"label": "Calling Station IDs", "href": "/calling-stations", "icon": "⌁"},
        ],
    },
]


def _context(request: Request, title: str, active: str, **extra):
    return {
        "request": request,
        "title": title,
        "active": active,
        "nav_items": NAV_ITEMS,
        "admin_user": request.session.get("admin", "admin"),
        "csrf_token": request.session.get("csrf_token", ""),
        **extra,
    }


def _table(request: Request, title: str, active: str, columns: list, rows: list, note: str = ""):
    return templates.TemplateResponse(
        request=request,
        name="table.html",
        context=_context(request, title, active, columns=columns, rows=rows, note=note),
    )


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("admin"):
        return RedirectResponse("/", status_code=302)
    token = secrets.token_urlsafe(32)
    request.session["login_csrf"] = token
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"request": request, "csrf_token": token, "error": ""},
    )


@router.post("/login", response_class=HTMLResponse)
async def login(request: Request):
    form = await request.form()
    supplied_csrf = str(form.get("csrf_token", ""))
    expected_csrf = str(request.session.pop("login_csrf", ""))
    valid_csrf = bool(expected_csrf) and hmac.compare_digest(supplied_csrf, expected_csrf)
    username = str(form.get("username", ""))
    password = str(form.get("password", ""))
    expected_user = os.getenv("ADMIN_USER", "")
    expected_password = os.getenv("ADMIN_PASS", "")
    valid_user = bool(expected_user) and hmac.compare_digest(username, expected_user)
    valid_password = bool(expected_password) and hmac.compare_digest(password, expected_password)
    if not valid_csrf or not valid_user or not valid_password:
        token = secrets.token_urlsafe(32)
        request.session["login_csrf"] = token
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"request": request, "csrf_token": token, "error": "Login details were not accepted."},
            status_code=401,
        )
    request.session.clear()
    request.session["admin"] = username
    request.session["csrf_token"] = secrets.token_urlsafe(32)
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
async def logout(request: Request):
    form = await request.form()
    supplied = str(form.get("csrf_token", ""))
    expected = str(request.session.get("csrf_token", ""))
    if not expected or not hmac.compare_digest(supplied, expected):
        return RedirectResponse("/", status_code=303)
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    with SessionLocal() as db:
        stats = {
            "users": db.query(RadUser).count(),
            "active_users": db.query(RadUser).filter(RadUser.is_active.is_(True)).count(),
            "nas": db.query(Nas).count(),
            "online": db.query(RadAcct).filter(RadAcct.acctstoptime.is_(None)).count(),
            "groups": db.query(DeviceGroup).count(),
            "auth_events": db.query(RadPostAuth).count(),
        }
        recent = (
            db.query(RadPostAuth.username, RadPostAuth.reply, RadPostAuth.authdate)
            .order_by(RadPostAuth.authdate.desc())
            .limit(8)
            .all()
        )
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context=_context(request, "Dashboard", "/", stats=stats, recent=recent),
    )


@router.get("/users", response_class=HTMLResponse)
def users_page(request: Request):
    with SessionLocal() as db:
        records = db.query(RadUser).order_by(RadUser.username).limit(250).all()
        rows = [
            {
                "username": u.username,
                "status": "Active" if u.is_active else "Inactive",
                "full_name": u.full_name or "—",
                "email": u.email or "—",
                "department": u.department or "—",
                "created": u.creation_date,
            }
            for u in records
        ]
    return _table(request, "RADIUS Users", "/users", [
        ("username", "Username"), ("status", "Status"), ("full_name", "Full name"),
        ("email", "Email"), ("department", "Department"), ("created", "Created"),
    ], rows, "Read-only preview. Password hashes are never shown.")


@router.get("/nas", response_class=HTMLResponse)
def nas_page(request: Request):
    with SessionLocal() as db:
        records = db.query(Nas).order_by(Nas.nasname).limit(250).all()
        rows = [{
            "ip": n.nasname, "name": n.shortname or "—", "group": n.device_group or "—",
            "type": n.type or "—", "description": n.description or "—",
        } for n in records]
    return _table(request, "NAS Devices", "/nas", [
        ("ip", "Device IP"), ("name", "Name"), ("group", "Device group"),
        ("type", "Type"), ("description", "Description"),
    ], rows, "Shared secrets are hidden in this preview.")


@router.get("/permissions", response_class=HTMLResponse)
def permissions_page(request: Request):
    with SessionLocal() as db:
        records = db.query(NasPermission).order_by(NasPermission.username, NasPermission.devicegroup).limit(500).all()
        rows = [{"username": p.username, "group": p.devicegroup, "level": p.permission_level or "—", "created": p.created_at} for p in records]
    return _table(request, "NAS Permissions", "/permissions", [
        ("username", "Username"), ("group", "Device group"), ("level", "Permission level"), ("created", "Created"),
    ], rows)


@router.get("/device-groups", response_class=HTMLResponse)
def device_groups_page(request: Request):
    with SessionLocal() as db:
        records = db.query(DeviceGroup).order_by(DeviceGroup.name).limit(250).all()
        rows = [{"name": g.name, "created": g.created_at} for g in records]
    return _table(request, "Device Groups", "/device-groups", [("name", "Group name"), ("created", "Created")], rows)


@router.get("/calling-stations", response_class=HTMLResponse)
def calling_stations_page(request: Request):
    with SessionLocal() as db:
        records = db.query(CallingStationId).order_by(CallingStationId.username, CallingStationId.ipaddress).limit(500).all()
        rows = [{"username": c.username, "ip": c.ipaddress, "created": c.created_at} for c in records]
    return _table(request, "Calling Station IDs", "/calling-stations", [("username", "Username"), ("ip", "Calling Station ID"), ("created", "Created")], rows)


@router.get("/sessions", response_class=HTMLResponse)
def sessions_page(request: Request):
    with SessionLocal() as db:
        records = (
            db.query(RadAcct)
            .filter(RadAcct.acctstoptime.is_(None))
            .order_by(RadAcct.acctstarttime.desc())
            .limit(250)
            .all()
        )
        nas_names = {n.nasname: n.shortname for n in db.query(Nas).all()}
        rows = [{
            "username": s.username, "nas": nas_names.get(s.nasipaddress) or s.nasipaddress,
            "client": s.callingstationid or "—", "framed_ip": s.framedipaddress or "—",
            "started": s.acctstarttime, "status": "Online",
        } for s in records]
    return _table(request, "Online Sessions", "/sessions", [
        ("username", "Username"), ("nas", "NAS"), ("client", "Calling Station ID"),
        ("framed_ip", "Framed IP"), ("started", "Started"), ("status", "Status"),
    ], rows, "Live view is read-only.")


@router.get("/accounting", response_class=HTMLResponse)
def accounting_page(request: Request):
    with SessionLocal() as db:
        records = db.query(RadAcct).order_by(RadAcct.acctstarttime.desc()).limit(250).all()
        rows = [{
            "username": s.username, "nas": s.nasipaddress, "framed_ip": s.framedipaddress or "—",
            "started": s.acctstarttime, "stopped": s.acctstoptime or "—",
            "in_bytes": s.acctinputoctets or 0, "out_bytes": s.acctoutputoctets or 0,
            "cause": s.acctterminatecause or "—",
        } for s in records]
    return _table(request, "Accounting Logs", "/accounting", [
        ("username", "Username"), ("nas", "NAS IP"), ("framed_ip", "Framed IP"),
        ("started", "Started"), ("stopped", "Stopped"), ("in_bytes", "Input bytes"),
        ("out_bytes", "Output bytes"), ("cause", "Terminate cause"),
    ], rows, "Read-only; latest 250 records.")


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    with SessionLocal() as db:
        settings = db.query(SiteSettings).order_by(SiteSettings.id).first()
        rows = [] if settings is None else [{
            "site_name": settings.site_name,
            "default_permission": settings.default_permission_level,
            "idle_minutes": settings.session_idle_minutes,
            "maintenance": "On" if settings.maintenance_mode else "Off",
            "allowed_ips": settings.allowed_ips or "Any (not restricted)",
            "updated": settings.updated_at,
        }]
    return _table(request, "Site Settings", "/settings", [
        ("site_name", "Site name"), ("default_permission", "Default permission"),
        ("idle_minutes", "Idle minutes"), ("maintenance", "Maintenance"),
        ("allowed_ips", "Allowed IPs"), ("updated", "Updated"),
    ], rows, "Read-only preview.")
