import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest

from app import database
from app.main import app


@pytest.fixture(autouse=True)
def _reset_db():
    database.Base.metadata.create_all(bind=database.engine)
    yield
    database.Base.metadata.drop_all(bind=database.engine)