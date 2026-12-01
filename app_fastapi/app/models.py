from sqlalchemy import Column, Integer, BigInteger, String, Boolean

from app.database import Base


class RadUser(Base):
    __tablename__ = "radusers"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password = Column(String(128), nullable=False)  # NT hash
    is_active = Column(Boolean, default=True)
    device_group = Column(String(64), nullable=True)


class RadAcct(Base):
    __tablename__ = "radacct"
    __table_args__ = {"extend_existing": True}

    radacctid = Column(BigInteger, primary_key=True)
    username = Column(String(64), nullable=True, index=True)
    acctinputoctets = Column(BigInteger, default=0)
    acctoutputoctets = Column(BigInteger, default=0)


class RadCheck(Base):
    __tablename__ = "radcheck"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False, index=True)
    attribute = Column(String(64), nullable=False)
    op = Column(String(2), default=":=")
    value = Column(String(253), nullable=False)


class Nas(Base):
    __tablename__ = "nas"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    nasname = Column(String(128), nullable=False, index=True)
    shortname = Column(String(32), nullable=True)
    secret = Column(String(60), nullable=False)
    type = Column(String(30), default="other")
    ports = Column(Integer, default=0)
    server = Column(String(64), nullable=True)
    community = Column(String(50), nullable=True)
    description = Column(String(200), nullable=True)
    device_group = Column(String(64), nullable=True)