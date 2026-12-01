import os
from starlette.requests import Request
from starlette.responses import RedirectResponse
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from wtforms import PasswordField

from app.database import async_engine
from app.models import (
    RadUser, SiteSettings, RadGroupCheck, RadGroupReply, RadUserGroup,
    DeviceGroup, Nas, NasPermission, CallingStationId, RadCheck, RadReply,
    RadAcct, RadPostAuth,
)
from app.utils import generate_nt_hash


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")
        expected_user = os.getenv("ADMIN_USER")
        expected_pass = os.getenv("ADMIN_PASS")
        if expected_user and expected_pass and username == expected_user and password == expected_pass:
            request.session["admin"] = username
            return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return "admin" in request.session


def setup_admin(app):
    secret_key = os.getenv("ADMIN_SECRET")
    if not secret_key:
        raise RuntimeError("ADMIN_SECRET must be set")
    admin = Admin(app, async_engine, base_url="/sqladmin", authentication_backend=AdminAuth(secret_key=secret_key))
    # Register views
    class RadUserAdmin(ModelView, model=RadUser):
        column_list = ["id", "username", "full_name", "email", "is_active", "department", "creation_date"]
        column_details_list = ["id", "username", "full_name", "email", "phone_number", "employee_id", "department", "is_active", "creation_date"]
        form_create_rules = [
            "username", "password", "is_active", "full_name", "email",
            "phone_number", "employee_id", "department",
        ]
        form_edit_rules = [
            "username", "is_active", "full_name", "email",
            "phone_number", "employee_id", "department", "creation_date",
        ]
        form_overrides = {"password": PasswordField}
        form_args = {"password": {"render_kw": {"autocomplete": "new-password"}}}

        async def on_model_change(self, data, model, is_created, request):
            raw_password = data.get("password")
            if is_created and not raw_password:
                raise ValueError("Password is required for a new RADIUS user")
            if raw_password:
                model.password = generate_nt_hash(raw_password)

    class SiteSettingsAdmin(ModelView, model=SiteSettings):
        pass

    class RadGroupCheckAdmin(ModelView, model=RadGroupCheck):
        pass

    class RadGroupReplyAdmin(ModelView, model=RadGroupReply):
        pass

    class RadUserGroupAdmin(ModelView, model=RadUserGroup):
        pass

    class DeviceGroupAdmin(ModelView, model=DeviceGroup):
        pass

    class NasAdmin(ModelView, model=Nas):
        column_list = ["id", "nasname", "shortname", "type", "device_group", "description"]
        column_details_list = ["id", "nasname", "shortname", "type", "ports", "server", "community", "description", "device_group"]
        form_overrides = {"secret": PasswordField}
        form_args = {"secret": {"render_kw": {"autocomplete": "new-password"}}}

    class NasPermissionAdmin(ModelView, model=NasPermission):
        pass

    class CallingStationIdAdmin(ModelView, model=CallingStationId):
        pass

    class RadCheckAdmin(ModelView, model=RadCheck):
        pass

    class RadReplyAdmin(ModelView, model=RadReply):
        pass

    class RadAcctAdmin(ModelView, model=RadAcct):
        can_create = False
        can_edit = False
        can_delete = False
        column_list = ["radacctid", "username", "nasipaddress", "acctstarttime", "acctstoptime", "acctinputoctets", "acctoutputoctets"]

    class RadPostAuthAdmin(ModelView, model=RadPostAuth):
        can_create = False
        can_edit = False
        can_delete = False
        column_list = ["id", "username", "reply", "authdate"]
        column_details_list = ["id", "username", "reply", "authdate"]

    for v in [RadUserAdmin, SiteSettingsAdmin, RadGroupCheckAdmin, RadGroupReplyAdmin,
              RadUserGroupAdmin, DeviceGroupAdmin, NasAdmin, NasPermissionAdmin,
              CallingStationIdAdmin, RadCheckAdmin, RadReplyAdmin, RadAcctAdmin,
              RadPostAuthAdmin]:
        admin.add_view(v)
    return admin