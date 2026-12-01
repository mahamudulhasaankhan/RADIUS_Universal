import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("ADMIN_USER", "test-admin")
os.environ.setdefault("ADMIN_PASS", "test-password")
os.environ.setdefault("ADMIN_SECRET", "test-session-secret")
os.environ.setdefault("COOKIE_SECURE", "0")

import pytest

from app import database
from app.main import app


@pytest.fixture(autouse=True)
def _reset_db():
    database.Base.metadata.create_all(bind=database.engine)
    yield
    database.Base.metadata.drop_all(bind=database.engine)