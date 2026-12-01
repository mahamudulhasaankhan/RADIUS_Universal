from sqlalchemy import (
    Column, Integer, BigInteger, String, Boolean, DateTime, Text, UniqueConstraint,
)
from datetime import datetime, timezone

from app.database import Base


class RadUser(Base):
    __tablename__ = "radusers"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    is_active = Column(Boolean, default=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password = Column(String(255), nullable=False)  # NT hash
    full_name = Column(String(255), default="")
    email = Column(String(255), default="")
    phone_number = Column(String(20), default="")
    employee_id = Column(String(50), default="")
    department = Column(String(100), default="")
    creation_date = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class SiteSettings(Base):
    __tablename__ = "sitesettings"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, default=1)
    site_name = Column(String(120), default="RADIUS Manager")
    default_permission_level = Column(String(64), default="Mikrotik-Read")
    session_idle_minutes = Column(Integer, default=30)
    maintenance_mode = Column(Boolean, default=False)
    allowed_ips = Column(Text, default="")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class RadGroupCheck(Base):
    __tablename__ = "radgroupcheck"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    groupname = Column(String(64), nullable=False)
    attribute = Column(String(64), nullable=False)
    op = Column(String(2), default="==")
    value = Column(String(253), nullable=False)


class RadGroupReply(Base):
    __tablename__ = "radgroupreply"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    groupname = Column(String(64), nullable=False)
    attribute = Column(String(64), nullable=False)
    op = Column(String(2), default="=")
    value = Column(String(253), nullable=False)


class RadUserGroup(Base):
    __tablename__ = "radusergroup"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False)
    groupname = Column(String(64), nullable=False)
    priority = Column(Integer, default=1)


class DeviceGroup(Base):
    __tablename__ = "device_groups"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), unique=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Nas(Base):
    __tablename__ = "nas"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    nasname = Column(String(128), nullable=False)
    shortname = Column(String(32), default="")
    type = Column(String(30), default="other")
    ports = Column(Integer, default=0)
    secret = Column(String(60), default="")
    server = Column(String(64), default="")
    community = Column(String(50), default="")
    description = Column(String(200), default="")
    device_group = Column(String(64), nullable=True)


class NasPermission(Base):
    __tablename__ = "naspermission"
    __table_args__ = (
        UniqueConstraint("username", "devicegroup", name="uq_naspermission_user_group"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False)
    devicegroup = Column(String(64), nullable=False)
    permission_level = Column(String(64), default="Mikrotik-Read")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class CallingStationId(Base):
    __tablename__ = "callingstationid"
    __table_args__ = (
        UniqueConstraint("username", "ipaddress", name="uq_callingstation_user_ip"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False)
    ipaddress = Column(String(45), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class RadCheck(Base):
    __tablename__ = "radcheck"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False)
    attribute = Column(String(64), nullable=False)
    op = Column(String(2), default=":=")
    value = Column(String(253), nullable=False)


class RadReply(Base):
    __tablename__ = "radreply"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False)
    attribute = Column(String(64), nullable=False)
    op = Column(String(2), default="=")
    value = Column(String(253), nullable=False)


class RadAcct(Base):
    __tablename__ = "radacct"
    __table_args__ = {"extend_existing": True}

    radacctid = Column(BigInteger, primary_key=True)
    acctsessionid = Column(String(64), nullable=False)
    acctuniqueid = Column(String(32), nullable=False)
    username = Column(String(64), nullable=False)
    realm = Column(String(64), nullable=True)
    nasipaddress = Column(String(15), nullable=False)
    nasportid = Column(String(32), nullable=True)
    nasporttype = Column(String(32), nullable=True)
    acctstarttime = Column(DateTime, nullable=True)
    acctupdatetime = Column(DateTime, nullable=True)
    acctstoptime = Column(DateTime, nullable=True)
    acctinterval = Column(Integer, nullable=True)
    acctsessiontime = Column(BigInteger, nullable=True)
    acctauthentic = Column(String(32), nullable=True)
    connectinfo_start = Column(String(128), nullable=True)
    connectinfo_stop = Column(String(128), nullable=True)
    acctinputoctets = Column(BigInteger, nullable=True)
    acctoutputoctets = Column(BigInteger, nullable=True)
    calledstationid = Column(String(50), nullable=False)
    callingstationid = Column(String(50), nullable=False)
    acctterminatecause = Column(String(32), nullable=False)
    servicetype = Column(String(32), nullable=True)
    framedprotocol = Column(String(32), nullable=True)
    framedipaddress = Column(String(15), nullable=False)
    framedipv6address = Column(String(45), nullable=False)
    framedipv6prefix = Column(String(45), nullable=False)
    framedinterfaceid = Column(String(44), nullable=False)
    delegatedipv6prefix = Column(String(45), nullable=False)
    radius_class = Column("class", String(64), nullable=True)


class RadPostAuth(Base):
    __tablename__ = "radpostauth"
    __table_args__ = {"extend_existing": True}

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False)
    password = Column("pass", String(64), nullable=False)
    reply = Column(String(32), nullable=False)
    authdate = Column(DateTime, nullable=False)
    radius_class = Column("class", String(64), nullable=True)