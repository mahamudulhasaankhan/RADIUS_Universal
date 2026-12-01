import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.routers import health, users, nas, auth, reports
from app.admin import setup_admin
from app.ui import UIAuthMiddleware, router as ui_router
from app.middleware import IPAllowlistMiddleware

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.add_middleware(UIAuthMiddleware)
app.add_middleware(IPAllowlistMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("ADMIN_SECRET", "missing-admin-secret"),
    https_only=os.getenv("COOKIE_SECURE", "1") == "1",
    same_site="lax",
)

static_dir = Path(__file__).resolve().parent / "static"
app.mount("/assets", StaticFiles(directory=str(static_dir)), name="assets")

app.include_router(health.router)
app.include_router(ui_router)
app.include_router(users.router, prefix="/api")
app.include_router(nas.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(reports.router, prefix="/api")


@app.get("/admin", include_in_schema=False)
@app.get("/admin/{path:path}", include_in_schema=False)
def legacy_admin_path(path: str = ""):
    destination = f"/{path}" if path else "/"
    return RedirectResponse(url=destination, status_code=302)


setup_admin(app)

# Database schema is managed by Alembic and the FreeRADIUS package schema.
# Never call metadata.create_all at application startup.
