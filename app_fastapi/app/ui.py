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
    RadGroupReply,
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
        public_prefixes = ("/assets/", "/api/", "/admin")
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
            {"label": "Permission Profiles", "href": "/permission-profiles", "icon": "≡"},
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


def _table(request: Request, title: str, active: str, columns: list, rows: list, note: str = "", *, actions: bool = False, new_href: str | None = None):
    return templates.TemplateResponse(
        request=request,
        name="table.html",
        context=_context(
            request, title, active, columns=columns, rows=rows, note=note,
            actions=actions, new_href=new_href,
            notice=request.query_params.get("notice", ""),
        ),
    )


def _form_page(request: Request, title: str, active: str, form_title: str, fields: list, action: str, cancel_url: str, *, error: str = "", form_help: str = ""):
    return templates.TemplateResponse(
        request=request,
        name="form.html",
        context=_context(
            request, title, active, form_title=form_title, fields=fields,
            action=action, cancel_url=cancel_url, error=error, form_help=form_help,
        ),
        status_code=422 if error else 200,
    )


def _valid_csrf(request: Request, form) -> bool:
    supplied = str(form.get("csrf_token", ""))
    expected = str(request.session.get("csrf_token", ""))
    return bool(expected) and hmac.compare_digest(supplied, expected)


def _group_options(db):
    return [{"value": g.name, "label": g.name} for g in db.query(DeviceGroup).order_by(DeviceGroup.name).all()]


def _permission_options(db, current: str = ""):
    names = [name for (name,) in db.query(RadGroupReply.groupname).distinct().order_by(RadGroupReply.groupname).all()]
    if current and current not in names:
        names.insert(0, current)
    if not names:
        names = ["Mikrotik-Read"]
    return [{"value": name, "label": name} for name in names]


def _field(name, label, value="", field_type="text", *, required=False, help_text="", wide=False, options=None, selected=None, rows=None, checkbox_label=None, placeholder=None, autocomplete=None):
    return {
        "name": name, "label": label, "value": value, "type": field_type,
        "required": required, "help": help_text, "wide": wide,
        "options": options or [], "selected": selected or [], "rows": rows,
        "checkbox_label": checkbox_label, "placeholder": placeholder,
        "autocomplete": autocomplete,
    }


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


def _user_fields(db, *, values=None, selected_groups=None, calling_text="", creating=False):
    values = values or {}
    fields = [
        _field("username", "Username", values.get("username", ""), required=True, help_text="Unique RADIUS username."),
        _field("password", "Password", "", "password", required=creating, autocomplete="new-password", help_text="Stored as an NT hash; leave blank when editing to keep the current password."),
        _field("is_active", "Account status", bool(values.get("is_active", True)), "checkbox", checkbox_label="Account enabled"),
        _field("full_name", "Full name", values.get("full_name", "")),
        _field("email", "Email", values.get("email", ""), "email"),
        _field("phone_number", "Phone number", values.get("phone_number", "")),
        _field("employee_id", "Employee ID", values.get("employee_id", "")),
        _field("department", "Department", values.get("department", "")),
        _field("nas_permissions", "NAS device permissions", field_type="multiselect", options=_group_options(db), selected=selected_groups or [], help_text="Keep existing permission levels; new groups use the Site Settings default.", wide=True),
        _field("calling_station_ids", "Calling Station IDs", calling_text, "textarea", wide=True, rows=4, help_text="One Calling-Station-ID per line."),
    ]
    return fields


@router.get("/users", response_class=HTMLResponse)
def users_page(request: Request):
    with SessionLocal() as db:
        records = db.query(RadUser).order_by(RadUser.username).limit(250).all()
        rows = [{
            "username": u.username,
            "status": "Active" if u.is_active else "Inactive",
            "full_name": u.full_name or "—",
            "email": u.email or "—",
            "department": u.department or "—",
            "created": u.creation_date,
            "edit_href": f"/users/{u.id}/edit",
            "delete_href": f"/users/{u.id}/delete",
        } for u in records]
    return _table(request, "RADIUS Users", "/users", [
        ("username", "Username"), ("status", "Status"), ("full_name", "Full name"),
        ("email", "Email"), ("department", "Department"), ("created", "Created"),
    ], rows, "Passwords are stored as NT hashes; accounting history is retained when a user is deleted.", actions=True, new_href="/users/new")


@router.get("/users/new", response_class=HTMLResponse)
def new_user_page(request: Request):
    with SessionLocal() as db:
        fields = _user_fields(db, creating=True)
    return _form_page(request, "RADIUS Users", "/users", "Add RADIUS user", fields, "/users/new", "/users", form_help="Create an account and synchronize its NT-Password to FreeRADIUS.")


@router.post("/users/new", response_class=HTMLResponse)
async def create_user_page(request: Request):
    from app.services.users import UserValidationError, save_user
    form = await request.form()
    if not _valid_csrf(request, form):
        return RedirectResponse("/login", status_code=303)
    values = {key: str(form.get(key, "")) for key in ("username", "full_name", "email", "phone_number", "employee_id", "department")}
    selected_groups = [str(x) for x in form.getlist("nas_permissions")]
    station_text = str(form.get("calling_station_ids", ""))
    with SessionLocal() as db:
        try:
            save_user(
                db, username=values["username"], password=str(form.get("password", "")),
                is_active=form.get("is_active") in ("1", "on", "true"),
                full_name=values["full_name"], email=values["email"],
                phone_number=values["phone_number"], employee_id=values["employee_id"],
                department=values["department"], nas_permissions=selected_groups,
                calling_station_ids=station_text.splitlines(),
            )
            return RedirectResponse("/users?notice=User%20created", status_code=303)
        except UserValidationError as exc:
            fields = _user_fields(db, values={**values, "is_active": form.get("is_active")}, selected_groups=selected_groups, calling_text=station_text, creating=True)
            return _form_page(request, "RADIUS Users", "/users", "Add RADIUS user", fields, "/users/new", "/users", error=str(exc))


@router.get("/users/{user_id}/edit", response_class=HTMLResponse)
def edit_user_page(user_id: int, request: Request):
    with SessionLocal() as db:
        user = db.get(RadUser, user_id)
        if user is None:
            return RedirectResponse("/users?notice=User%20not%20found", status_code=303)
        selected = [p.devicegroup for p in db.query(NasPermission).filter(NasPermission.username == user.username).all()]
        station_text = "\n".join(c.ipaddress for c in db.query(CallingStationId).filter(CallingStationId.username == user.username).order_by(CallingStationId.ipaddress).all())
        values = {k: getattr(user, k) for k in ("username", "is_active", "full_name", "email", "phone_number", "employee_id", "department")}
        fields = _user_fields(db, values=values, selected_groups=selected, calling_text=station_text)
    return _form_page(request, "RADIUS Users", "/users", f"Edit {user.username}", fields, f"/users/{user_id}/edit", "/users", form_help="Leave the password empty to keep it unchanged.")


@router.post("/users/{user_id}/edit", response_class=HTMLResponse)
async def update_user_page(user_id: int, request: Request):
    from app.services.users import UserValidationError, save_user
    form = await request.form()
    if not _valid_csrf(request, form):
        return RedirectResponse("/login", status_code=303)
    values = {key: str(form.get(key, "")) for key in ("username", "full_name", "email", "phone_number", "employee_id", "department")}
    selected_groups = [str(x) for x in form.getlist("nas_permissions")]
    station_text = str(form.get("calling_station_ids", ""))
    with SessionLocal() as db:
        user = db.get(RadUser, user_id)
        if user is None:
            return RedirectResponse("/users?notice=User%20not%20found", status_code=303)
        try:
            save_user(
                db, user_id=user_id, username=values["username"], password=str(form.get("password", "")) or None,
                is_active=form.get("is_active") in ("1", "on", "true"),
                full_name=values["full_name"], email=values["email"],
                phone_number=values["phone_number"], employee_id=values["employee_id"],
                department=values["department"], nas_permissions=selected_groups,
                calling_station_ids=station_text.splitlines(),
            )
            return RedirectResponse("/users?notice=User%20updated", status_code=303)
        except UserValidationError as exc:
            fields = _user_fields(db, values={**values, "is_active": form.get("is_active")}, selected_groups=selected_groups, calling_text=station_text)
            return _form_page(request, "RADIUS Users", "/users", f"Edit {user.username}", fields, f"/users/{user_id}/edit", "/users", error=str(exc))


@router.post("/users/{user_id}/delete")
async def remove_user_page(user_id: int, request: Request):
    from app.services.users import UserValidationError, delete_user
    form = await request.form()
    if not _valid_csrf(request, form):
        return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        try:
            delete_user(db, user_id)
        except UserValidationError:
            pass
    return RedirectResponse("/users?notice=User%20deleted", status_code=303)


@router.get("/nas", response_class=HTMLResponse)
def nas_page(request: Request):
    with SessionLocal() as db:
        records = db.query(Nas).order_by(Nas.nasname).limit(250).all()
        rows = [{
            "ip": n.nasname, "name": n.shortname or "—", "group": n.device_group or "—",
            "type": n.type or "—", "description": n.description or "—",
            "edit_href": f"/nas/{n.id}/edit", "delete_href": f"/nas/{n.id}/delete",
        } for n in records]
    return _table(request, "NAS Devices", "/nas", [
        ("ip", "Device IP"), ("name", "Name"), ("group", "Device group"),
        ("type", "Type"), ("description", "Description"),
    ], rows, "NAS secrets are masked in edit forms; changing a device secret requires the matching change on the NAS.", actions=True, new_href="/nas/new")


def _nas_fields(db, values=None, *, creating=False):
    values = values or {}
    return [
        _field("nasname", "Device IP / client name", values.get("nasname", ""), required=True),
        _field("shortname", "Short name", values.get("shortname", "")),
        _field("device_group", "Device group", values.get("device_group", ""), "select", options=_group_options(db)),
        _field("type", "NAS type", values.get("type", "other")),
        _field("ports", "Ports", values.get("ports", ""), "number"),
        _field("secret", "Shared secret", "", "password", required=creating, autocomplete="new-password", help_text="Blank on edit means keep the existing secret."),
        _field("server", "Server", values.get("server", "")),
        _field("community", "SNMP community", "", "password", autocomplete="new-password", help_text="Blank on edit means keep the existing value."),
        _field("description", "Description", values.get("description", ""), "textarea", wide=True),
    ]


def _nas_form_values(form):
    values = {key: str(form.get(key, "")) for key in ("nasname", "shortname", "device_group", "type", "ports", "server", "description")}
    try:
        ports = int(values["ports"]) if values["ports"].strip() else None
    except ValueError as exc:
        raise ValueError("Ports must be a whole number.") from exc
    if ports is not None and not 0 <= ports <= 2147483647:
        raise ValueError("Ports is outside the supported range.")
    values["ports"] = ports
    return values


@router.get("/nas/new", response_class=HTMLResponse)
def new_nas_page(request: Request):
    with SessionLocal() as db:
        fields = _nas_fields(db, {"type": "other"}, creating=True)
    return _form_page(request, "NAS Devices", "/nas", "Add NAS device", fields, "/nas/new", "/nas", form_help="FreeRADIUS reads clients from this table.")


@router.post("/nas/new", response_class=HTMLResponse)
async def create_nas_page(request: Request):
    form = await request.form()
    if not _valid_csrf(request, form):
        return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        try:
            values = _nas_form_values(form)
            if not values["nasname"] or len(values["nasname"]) > 128:
                raise ValueError("Device IP/client name is required and must be 128 characters or fewer.")
            if not form.get("secret"):
                raise ValueError("Shared secret is required for a new NAS.")
            if db.query(Nas.id).filter(Nas.nasname == values["nasname"]).first():
                raise ValueError("That NAS client already exists.")
            if values["device_group"] and not db.query(DeviceGroup.id).filter(DeviceGroup.name == values["device_group"]).first():
                raise ValueError("Select an existing device group.")
            db.add(Nas(**values, secret=str(form.get("secret")), community=str(form.get("community", ""))))
            db.commit()
            return RedirectResponse("/nas?notice=NAS%20created", status_code=303)
        except ValueError as exc:
            db.rollback()
            values = {key: str(form.get(key, "")) for key in ("nasname", "shortname", "device_group", "type", "server", "description")}
            fields = _nas_fields(db, values, creating=True)
            return _form_page(request, "NAS Devices", "/nas", "Add NAS device", fields, "/nas/new", "/nas", error=str(exc))


@router.get("/nas/{nas_id}/edit", response_class=HTMLResponse)
def edit_nas_page(nas_id: int, request: Request):
    with SessionLocal() as db:
        nas = db.get(Nas, nas_id)
        if nas is None:
            return RedirectResponse("/nas?notice=NAS%20not%20found", status_code=303)
        values = {key: getattr(nas, key) for key in ("nasname", "shortname", "device_group", "type", "ports", "server", "description")}
        fields = _nas_fields(db, values)
    return _form_page(request, "NAS Devices", "/nas", f"Edit {nas.shortname or nas.nasname}", fields, f"/nas/{nas_id}/edit", "/nas", form_help="Leave secret fields blank to keep current values.")


@router.post("/nas/{nas_id}/edit", response_class=HTMLResponse)
async def update_nas_page(nas_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form):
        return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        nas = db.get(Nas, nas_id)
        if nas is None:
            return RedirectResponse("/nas?notice=NAS%20not%20found", status_code=303)
        try:
            values = _nas_form_values(form)
            if not values["nasname"] or len(values["nasname"]) > 128:
                raise ValueError("Device IP/client name is required and must be 128 characters or fewer.")
            duplicate = db.query(Nas.id).filter(Nas.nasname == values["nasname"], Nas.id != nas_id).first()
            if duplicate:
                raise ValueError("That NAS client already exists.")
            if values["device_group"] and not db.query(DeviceGroup.id).filter(DeviceGroup.name == values["device_group"]).first():
                raise ValueError("Select an existing device group.")
            for key, value in values.items():
                setattr(nas, key, value)
            if form.get("secret"):
                nas.secret = str(form.get("secret"))
            if form.get("community"):
                nas.community = str(form.get("community"))
            db.commit()
            return RedirectResponse("/nas?notice=NAS%20updated", status_code=303)
        except ValueError as exc:
            db.rollback()
            fields = _nas_fields(db, {key: form.get(key, "") for key in ("nasname", "shortname", "device_group", "type", "ports", "server", "description")})
            return _form_page(request, "NAS Devices", "/nas", f"Edit {nas.shortname or nas.nasname}", fields, f"/nas/{nas_id}/edit", "/nas", error=str(exc))


@router.post("/nas/{nas_id}/delete")
async def delete_nas_page(nas_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form):
        return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        nas = db.get(Nas, nas_id)
        if nas is not None:
            db.delete(nas)
            db.commit()
    return RedirectResponse("/nas?notice=NAS%20deleted", status_code=303)


@router.get("/permissions", response_class=HTMLResponse)
def permissions_page(request: Request):
    with SessionLocal() as db:
        records = db.query(NasPermission).order_by(NasPermission.username, NasPermission.devicegroup).limit(500).all()
        rows = [{"username": p.username, "group": p.devicegroup, "level": p.permission_level or "—", "created": p.created_at,
                 "edit_href": f"/permissions/{p.id}/edit", "delete_href": f"/permissions/{p.id}/delete"} for p in records]
    return _table(request, "NAS Permissions", "/permissions", [
        ("username", "Username"), ("group", "Device group"), ("level", "Permission level"), ("created", "Created"),
    ], rows, actions=True, new_href="/permissions/new")


def _permission_fields(db, values=None):
    values = values or {}
    users = [{"value": u.username, "label": u.username} for u in db.query(RadUser).order_by(RadUser.username).all()]
    return [
        _field("username", "Username", values.get("username", ""), "select", required=True, options=users),
        _field("devicegroup", "Device group", values.get("devicegroup", ""), "select", required=True, options=_group_options(db)),
        _field("permission_level", "Permission level", values.get("permission_level", "Mikrotik-Read"), "select", options=_permission_options(db, values.get("permission_level", ""))),
    ]


@router.get("/permissions/new", response_class=HTMLResponse)
def new_permission_page(request: Request):
    with SessionLocal() as db:
        fields = _permission_fields(db)
    return _form_page(request, "NAS Permissions", "/permissions", "Add NAS permission", fields, "/permissions/new", "/permissions")


@router.post("/permissions/new", response_class=HTMLResponse)
async def create_permission_page(request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    values = {k: str(form.get(k, "")).strip() for k in ("username", "devicegroup", "permission_level")}
    with SessionLocal() as db:
        try:
            if not db.query(RadUser.id).filter(RadUser.username == values["username"]).first(): raise ValueError("Select an existing user.")
            if not db.query(DeviceGroup.id).filter(DeviceGroup.name == values["devicegroup"]).first(): raise ValueError("Select an existing device group.")
            if db.query(NasPermission.id).filter(NasPermission.username == values["username"], NasPermission.devicegroup == values["devicegroup"]).first(): raise ValueError("This user already has a permission for that group.")
            db.add(NasPermission(**values)); db.commit()
            return RedirectResponse("/permissions?notice=Permission%20created", status_code=303)
        except ValueError as exc:
            db.rollback()
            return _form_page(request, "NAS Permissions", "/permissions", "Add NAS permission", _permission_fields(db, values), "/permissions/new", "/permissions", error=str(exc))


@router.get("/permissions/{permission_id}/edit", response_class=HTMLResponse)
def edit_permission_page(permission_id: int, request: Request):
    with SessionLocal() as db:
        item = db.get(NasPermission, permission_id)
        if item is None: return RedirectResponse("/permissions", status_code=303)
        fields = _permission_fields(db, {"username": item.username, "devicegroup": item.devicegroup, "permission_level": item.permission_level})
    return _form_page(request, "NAS Permissions", "/permissions", "Edit NAS permission", fields, f"/permissions/{permission_id}/edit", "/permissions")


@router.post("/permissions/{permission_id}/edit", response_class=HTMLResponse)
async def update_permission_page(permission_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    values = {k: str(form.get(k, "")).strip() for k in ("username", "devicegroup", "permission_level")}
    with SessionLocal() as db:
        item = db.get(NasPermission, permission_id)
        if item is None: return RedirectResponse("/permissions", status_code=303)
        try:
            if not db.query(RadUser.id).filter(RadUser.username == values["username"]).first(): raise ValueError("Select an existing user.")
            if not db.query(DeviceGroup.id).filter(DeviceGroup.name == values["devicegroup"]).first(): raise ValueError("Select an existing device group.")
            duplicate = db.query(NasPermission.id).filter(NasPermission.username == values["username"], NasPermission.devicegroup == values["devicegroup"], NasPermission.id != item.id).first()
            if duplicate: raise ValueError("This user already has a permission for that group.")
            for k, v in values.items(): setattr(item, k, v)
            db.commit(); return RedirectResponse("/permissions?notice=Permission%20updated", status_code=303)
        except ValueError as exc:
            db.rollback(); return _form_page(request, "NAS Permissions", "/permissions", "Edit NAS permission", _permission_fields(db, values), f"/permissions/{permission_id}/edit", "/permissions", error=str(exc))


@router.post("/permissions/{permission_id}/delete")
async def delete_permission_page(permission_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        item = db.get(NasPermission, permission_id)
        if item is not None: db.delete(item); db.commit()
    return RedirectResponse("/permissions?notice=Permission%20deleted", status_code=303)


@router.get("/device-groups", response_class=HTMLResponse)
def device_groups_page(request: Request):
    with SessionLocal() as db:
        records = db.query(DeviceGroup).order_by(DeviceGroup.name).limit(250).all()
        rows = [{"name": g.name, "created": g.created_at, "edit_href": f"/device-groups/{g.id}/edit", "delete_href": f"/device-groups/{g.id}/delete"} for g in records]
    return _table(request, "Device Groups", "/device-groups", [("name", "Group name"), ("created", "Created")], rows, actions=True, new_href="/device-groups/new")


@router.get("/device-groups/new", response_class=HTMLResponse)
def new_device_group_page(request: Request):
    fields = [_field("name", "Group name", required=True)]
    return _form_page(request, "Device Groups", "/device-groups", "Add device group", fields, "/device-groups/new", "/device-groups")


@router.post("/device-groups/new", response_class=HTMLResponse)
async def create_device_group_page(request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    name = str(form.get("name", "")).strip()
    with SessionLocal() as db:
        try:
            if not name or len(name) > 64: raise ValueError("Group name is required and must be 64 characters or fewer.")
            if db.query(DeviceGroup.id).filter(DeviceGroup.name == name).first(): raise ValueError("That group already exists.")
            db.add(DeviceGroup(name=name)); db.commit()
            return RedirectResponse("/device-groups?notice=Group%20created", status_code=303)
        except ValueError as exc:
            db.rollback(); return _form_page(request, "Device Groups", "/device-groups", "Add device group", [_field("name", "Group name", name, required=True)], "/device-groups/new", "/device-groups", error=str(exc))


@router.get("/device-groups/{group_id}/edit", response_class=HTMLResponse)
def edit_device_group_page(group_id: int, request: Request):
    with SessionLocal() as db:
        item = db.get(DeviceGroup, group_id)
        if item is None: return RedirectResponse("/device-groups", status_code=303)
        fields = [_field("name", "Group name", item.name, required=True)]
    return _form_page(request, "Device Groups", "/device-groups", "Edit device group", fields, f"/device-groups/{group_id}/edit", "/device-groups")


@router.post("/device-groups/{group_id}/edit", response_class=HTMLResponse)
async def update_device_group_page(group_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    name = str(form.get("name", "")).strip()
    with SessionLocal() as db:
        item = db.get(DeviceGroup, group_id)
        if item is None: return RedirectResponse("/device-groups", status_code=303)
        try:
            if not name or len(name) > 64: raise ValueError("Group name is required and must be 64 characters or fewer.")
            if db.query(DeviceGroup.id).filter(DeviceGroup.name == name, DeviceGroup.id != group_id).first(): raise ValueError("That group already exists.")
            old = item.name
            item.name = name
            if old != name:
                db.query(Nas).filter(Nas.device_group == old).update({Nas.device_group: name}, synchronize_session=False)
                db.query(NasPermission).filter(NasPermission.devicegroup == old).update({NasPermission.devicegroup: name}, synchronize_session=False)
            db.commit(); return RedirectResponse("/device-groups?notice=Group%20updated", status_code=303)
        except ValueError as exc:
            db.rollback(); return _form_page(request, "Device Groups", "/device-groups", "Edit device group", [_field("name", "Group name", name, required=True)], f"/device-groups/{group_id}/edit", "/device-groups", error=str(exc))


@router.post("/device-groups/{group_id}/delete")
async def delete_device_group_page(group_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        item = db.get(DeviceGroup, group_id)
        if item is not None:
            db.query(Nas).filter(Nas.device_group == item.name).update({Nas.device_group: None}, synchronize_session=False)
            db.query(NasPermission).filter(NasPermission.devicegroup == item.name).delete(synchronize_session=False)
            db.delete(item); db.commit()
    return RedirectResponse("/device-groups?notice=Group%20deleted", status_code=303)


@router.get("/calling-stations", response_class=HTMLResponse)
def calling_stations_page(request: Request):
    with SessionLocal() as db:
        records = db.query(CallingStationId).order_by(CallingStationId.username, CallingStationId.ipaddress).limit(500).all()
        rows = [{"username": c.username, "ip": c.ipaddress, "created": c.created_at, "edit_href": f"/calling-stations/{c.id}/edit", "delete_href": f"/calling-stations/{c.id}/delete"} for c in records]
    return _table(request, "Calling Station IDs", "/calling-stations", [("username", "Username"), ("ip", "Calling Station ID"), ("created", "Created")], rows, actions=True, new_href="/calling-stations/new")


def _calling_station_fields(db, values=None):
    values = values or {}
    users = [{"value": u.username, "label": u.username} for u in db.query(RadUser).order_by(RadUser.username).all()]
    return [_field("username", "Username", values.get("username", ""), "select", required=True, options=users), _field("ipaddress", "Calling Station ID", values.get("ipaddress", ""), required=True, help_text="Enter the Calling-Station-ID value sent by the NAS.")]


@router.get("/calling-stations/new", response_class=HTMLResponse)
def new_calling_station_page(request: Request):
    with SessionLocal() as db: fields = _calling_station_fields(db)
    return _form_page(request, "Calling Station IDs", "/calling-stations", "Add Calling Station ID", fields, "/calling-stations/new", "/calling-stations")


@router.post("/calling-stations/new", response_class=HTMLResponse)
async def create_calling_station_page(request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    values = {"username": str(form.get("username", "")).strip(), "ipaddress": str(form.get("ipaddress", "")).strip()}
    with SessionLocal() as db:
        try:
            if not db.query(RadUser.id).filter(RadUser.username == values["username"]).first(): raise ValueError("Select an existing user.")
            if not values["ipaddress"] or len(values["ipaddress"]) > 45: raise ValueError("Calling Station ID is required and must be 45 characters or fewer.")
            if db.query(CallingStationId.id).filter_by(**values).first(): raise ValueError("That Calling Station ID already exists for this user.")
            db.add(CallingStationId(**values)); db.commit()
            return RedirectResponse("/calling-stations?notice=Calling%20Station%20ID%20created", status_code=303)
        except ValueError as exc:
            db.rollback(); return _form_page(request, "Calling Station IDs", "/calling-stations", "Add Calling Station ID", _calling_station_fields(db, values), "/calling-stations/new", "/calling-stations", error=str(exc))


@router.get("/calling-stations/{record_id}/edit", response_class=HTMLResponse)
def edit_calling_station_page(record_id: int, request: Request):
    with SessionLocal() as db:
        item = db.get(CallingStationId, record_id)
        if item is None: return RedirectResponse("/calling-stations", status_code=303)
        fields = _calling_station_fields(db, {"username": item.username, "ipaddress": item.ipaddress})
    return _form_page(request, "Calling Station IDs", "/calling-stations", "Edit Calling Station ID", fields, f"/calling-stations/{record_id}/edit", "/calling-stations")


@router.post("/calling-stations/{record_id}/edit", response_class=HTMLResponse)
async def update_calling_station_page(record_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    values = {"username": str(form.get("username", "")).strip(), "ipaddress": str(form.get("ipaddress", "")).strip()}
    with SessionLocal() as db:
        item = db.get(CallingStationId, record_id)
        if item is None: return RedirectResponse("/calling-stations", status_code=303)
        try:
            if not db.query(RadUser.id).filter(RadUser.username == values["username"]).first(): raise ValueError("Select an existing user.")
            if not values["ipaddress"] or len(values["ipaddress"]) > 45: raise ValueError("Calling Station ID is required and must be 45 characters or fewer.")
            if db.query(CallingStationId.id).filter_by(**values).filter(CallingStationId.id != record_id).first(): raise ValueError("That Calling Station ID already exists for this user.")
            item.username = values["username"]; item.ipaddress = values["ipaddress"]
            db.commit(); return RedirectResponse("/calling-stations?notice=Calling%20Station%20ID%20updated", status_code=303)
        except ValueError as exc:
            db.rollback(); return _form_page(request, "Calling Station IDs", "/calling-stations", "Edit Calling Station ID", _calling_station_fields(db, values), f"/calling-stations/{record_id}/edit", "/calling-stations", error=str(exc))


@router.post("/calling-stations/{record_id}/delete")
async def delete_calling_station_page(record_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        item = db.get(CallingStationId, record_id)
        if item is not None: db.delete(item); db.commit()
    return RedirectResponse("/calling-stations?notice=Calling%20Station%20ID%20deleted", status_code=303)


@router.get("/permission-profiles", response_class=HTMLResponse)
def permission_profiles_page(request: Request):
    with SessionLocal() as db:
        records = db.query(RadGroupReply).order_by(RadGroupReply.groupname, RadGroupReply.attribute).limit(500).all()
        rows = [{"group": r.groupname, "attribute": r.attribute, "op": r.op, "value": r.value,
                 "edit_href": f"/permission-profiles/{r.id}/edit", "delete_href": f"/permission-profiles/{r.id}/delete"} for r in records]
    return _table(request, "Permission Profiles", "/permission-profiles", [("group", "Profile"), ("attribute", "Attribute"), ("op", "Operator"), ("value", "Value")], rows, actions=True, new_href="/permission-profiles/new")


def _profile_fields(values=None):
    values = values or {}
    return [_field("groupname", "Profile name", values.get("groupname", ""), required=True),
            _field("attribute", "RADIUS attribute", values.get("attribute", ""), required=True),
            _field("op", "Operator", values.get("op", "="), required=True),
            _field("value", "Value", values.get("value", ""), required=True)]


@router.get("/permission-profiles/new", response_class=HTMLResponse)
def new_profile_page(request: Request):
    return _form_page(request, "Permission Profiles", "/permission-profiles", "Add Permission Profile", _profile_fields(), "/permission-profiles/new", "/permission-profiles")


@router.post("/permission-profiles/new", response_class=HTMLResponse)
async def create_profile_page(request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    values = {k: str(form.get(k, "")).strip() for k in ("groupname", "attribute", "op", "value")}
    if not all(values.values()) or len(values["groupname"]) > 64 or len(values["attribute"]) > 64 or len(values["op"]) > 2 or len(values["value"]) > 253:
        return _form_page(request, "Permission Profiles", "/permission-profiles", "Add Permission Profile", _profile_fields(values), "/permission-profiles/new", "/permission-profiles", error="Fill all fields within their size limits.")
    with SessionLocal() as db:
        db.add(RadGroupReply(**values)); db.commit()
    return RedirectResponse("/permission-profiles?notice=Profile%20created", status_code=303)


@router.get("/permission-profiles/{record_id}/edit", response_class=HTMLResponse)
def edit_profile_page(record_id: int, request: Request):
    with SessionLocal() as db:
        item = db.get(RadGroupReply, record_id)
        if item is None: return RedirectResponse("/permission-profiles", status_code=303)
        values = {k: getattr(item, k) for k in ("groupname", "attribute", "op", "value")}
    return _form_page(request, "Permission Profiles", "/permission-profiles", "Edit Permission Profile", _profile_fields(values), f"/permission-profiles/{record_id}/edit", "/permission-profiles")


@router.post("/permission-profiles/{record_id}/edit", response_class=HTMLResponse)
async def update_profile_page(record_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    values = {k: str(form.get(k, "")).strip() for k in ("groupname", "attribute", "op", "value")}
    if not all(values.values()) or len(values["groupname"]) > 64 or len(values["attribute"]) > 64 or len(values["op"]) > 2 or len(values["value"]) > 253:
        return _form_page(request, "Permission Profiles", "/permission-profiles", "Edit Permission Profile", _profile_fields(values), f"/permission-profiles/{record_id}/edit", "/permission-profiles", error="Fill all fields within their size limits.")
    with SessionLocal() as db:
        item = db.get(RadGroupReply, record_id)
        if item is None: return RedirectResponse("/permission-profiles", status_code=303)
        for k, v in values.items(): setattr(item, k, v)
        db.commit()
    return RedirectResponse("/permission-profiles?notice=Profile%20updated", status_code=303)


@router.post("/permission-profiles/{record_id}/delete")
async def delete_profile_page(record_id: int, request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    with SessionLocal() as db:
        item = db.get(RadGroupReply, record_id)
        if item is not None: db.delete(item); db.commit()
    return RedirectResponse("/permission-profiles?notice=Profile%20deleted", status_code=303)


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
        settings = db.query(SiteSettings).filter(SiteSettings.id == 1).first()
        rows = [] if settings is None else [{
            "site_name": settings.site_name,
            "default_permission": settings.default_permission_level,
            "idle_minutes": settings.session_idle_minutes,
            "maintenance": "On" if settings.maintenance_mode else "Off",
            "allowed_ips": settings.allowed_ips or "Any (not restricted)",
            "updated": settings.updated_at,
            "edit_href": "/settings/edit",
        }]
    return _table(request, "Site Settings", "/settings", [
        ("site_name", "Site name"), ("default_permission", "Default permission"),
        ("idle_minutes", "Idle minutes"), ("maintenance", "Maintenance"),
        ("allowed_ips", "Allowed IPs"), ("updated", "Updated"),
    ], rows, actions=True)


@router.get("/settings/edit", response_class=HTMLResponse)
def edit_settings_page(request: Request):
    with SessionLocal() as db:
        item = db.query(SiteSettings).filter(SiteSettings.id == 1).first()
        values = {"site_name": item.site_name, "default_permission_level": item.default_permission_level,
                  "session_idle_minutes": item.session_idle_minutes, "maintenance_mode": item.maintenance_mode,
                  "allowed_ips": item.allowed_ips or ""} if item else {}
    fields = [
        _field("site_name", "Site name", values.get("site_name", "RADIUS Manager"), required=True),
        _field("default_permission_level", "Default permission", values.get("default_permission_level", "Mikrotik-Read"), required=True),
        _field("session_idle_minutes", "Session idle minutes", values.get("session_idle_minutes", 30), "number", required=True),
        _field("maintenance_mode", "Maintenance mode", values.get("maintenance_mode", False), "checkbox", checkbox_label="Enable maintenance mode"),
        _field("allowed_ips", "Portal allowed IPs/CIDRs", values.get("allowed_ips", ""), "textarea", wide=True, rows=3, help_text="Comma-separated IPs or CIDRs; blank means unrestricted. Verify your current IP before narrowing this list."),
    ]
    return _form_page(request, "Site Settings", "/settings", "Edit Site Settings", fields, "/settings/edit", "/settings")


@router.post("/settings/edit", response_class=HTMLResponse)
async def update_settings_page(request: Request):
    form = await request.form()
    if not _valid_csrf(request, form): return RedirectResponse("/login", status_code=303)
    name = str(form.get("site_name", "")).strip()
    permission = str(form.get("default_permission_level", "")).strip()
    allowed_ips = str(form.get("allowed_ips", "")).strip()
    try:
        idle = int(str(form.get("session_idle_minutes", "30")))
        if not name or len(name) > 120 or not permission or len(permission) > 64:
            raise ValueError("Site name and default permission are required and must fit their field limits.")
        if idle < 1 or idle > 1440: raise ValueError("Session idle minutes must be between 1 and 1440.")
        if len(allowed_ips) > 2000: raise ValueError("Allowed IP list is too long.")
    except ValueError as exc:
        values = {"site_name": name, "default_permission_level": permission, "session_idle_minutes": form.get("session_idle_minutes", 30), "maintenance_mode": form.get("maintenance_mode"), "allowed_ips": allowed_ips}
        fields = [
            _field("site_name", "Site name", name, required=True),
            _field("default_permission_level", "Default permission", permission, required=True),
            _field("session_idle_minutes", "Session idle minutes", values["session_idle_minutes"], "number", required=True),
            _field("maintenance_mode", "Maintenance mode", bool(values["maintenance_mode"]), "checkbox", checkbox_label="Enable maintenance mode"),
            _field("allowed_ips", "Portal allowed IPs/CIDRs", allowed_ips, "textarea", wide=True, rows=3),
        ]
        return _form_page(request, "Site Settings", "/settings", "Edit Site Settings", fields, "/settings/edit", "/settings", error=str(exc))
    with SessionLocal() as db:
        item = db.query(SiteSettings).filter(SiteSettings.id == 1).first()
        if item is None:
            item = SiteSettings(id=1)
            db.add(item)
        item.site_name = name
        item.default_permission_level = permission
        item.session_idle_minutes = idle
        item.maintenance_mode = form.get("maintenance_mode") in ("1", "on", "true")
        item.allowed_ips = allowed_ips
        db.commit()
    return RedirectResponse("/settings?notice=Site%20settings%20saved", status_code=303)
