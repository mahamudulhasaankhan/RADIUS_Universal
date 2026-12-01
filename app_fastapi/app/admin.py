import os
from starlette.requests import Request
from starlette.responses import RedirectResponse
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend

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
        if username == os.getenv("ADMIN_USER", "admin") and password == os.getenv("ADMIN_PASS", "admin"):
            request.session["admin"] = username
            return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return "admin" in request.session


def setup_admin(app):
    admin = Admin(app, async_engine, authentication_backend=AdminAuth(secret_key=os.getenv("ADMIN_SECRET", "change-me-secret")))
    # Register views
    class RadUserAdmin(ModelView, model=RadUser):
        column_list = ["id", "username", "full_name", "email", "is_active", "department", "creation_date"]
        form_excluded_columns = ["password"]

        async def on_model_change(self, data, model, is_created, request):
            if "password" in data and data["password"]:
                # if a raw password is supplied via a custom field, hash it
                pass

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
        column_list = ["id", "nasname", "shortname", "type", "secret", "device_group", "description"]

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

    for v in [RadUserAdmin, SiteSettingsAdmin, RadGroupCheckAdmin, RadGroupReplyAdmin,
              RadUserGroupAdmin, DeviceGroupAdmin, NasAdmin, NasPermissionAdmin,
              CallingStationIdAdmin, RadCheckAdmin, RadReplyAdmin, RadAcctAdmin,
              RadPostAuthAdmin]:
        admin.add_view(v)
    return admin