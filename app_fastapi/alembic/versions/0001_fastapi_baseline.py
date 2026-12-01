"""Create application tables alongside FreeRADIUS-owned PostgreSQL schema."""
from alembic import op
from sqlalchemy import inspect, Column, String

from app.database import Base
import app.models  # noqa: F401

revision = "0001_fastapi_baseline"
down_revision = None
branch_labels = None
depends_on = None

APP_TABLES = [
    "radusers",
    "sitesettings",
    "device_groups",
    "naspermission",
    "callingstationid",
]


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    # FreeRADIUS owns `nas`; this app adds one optional grouping field.
    if "nas" in tables:
        columns = {c["name"] for c in inspector.get_columns("nas")}
        if "device_group" not in columns:
            op.add_column("nas", Column("device_group", String(64), nullable=True))

    for name in APP_TABLES:
        if name not in tables:
            Base.metadata.tables[name].create(bind=bind, checkfirst=True)


def downgrade():
    # Deliberately non-destructive: application and RADIUS data must not be dropped
    # by an accidental downgrade. Use an explicit, reviewed data-retirement plan.
    pass