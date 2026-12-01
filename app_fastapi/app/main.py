from fastapi import FastAPI

from app.config import settings
from app.routers import health, users, nas

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.include_router(health.router)
app.include_router(users.router, prefix="/api")
app.include_router(nas.router, prefix="/api")


@app.on_event("startup")
def _create_tables():
    # In production, schema is managed by FreeRADIUS + Alembic, not create_all.
    # create_all is kept for local dev / tests only.
    from app.database import Base, engine
    Base.metadata.create_all(bind=engine)