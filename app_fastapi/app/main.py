import os

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.routers import health, users, nas, auth, reports
from app.admin import setup_admin

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.add_middleware(SessionMiddleware, secret_key=os.getenv("ADMIN_SECRET", "change-me-secret"))

app.include_router(health.router)
app.include_router(users.router, prefix="/api")
app.include_router(nas.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(reports.router, prefix="/api")

setup_admin(app)


@app.on_event("startup")
def _create_tables():
    from app.database import Base, engine
    Base.metadata.create_all(bind=engine)