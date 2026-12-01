from sqlalchemy import Column, Integer, String, Boolean

from app.database import Base


class RadUser(Base):
    __tablename__ = "radusers"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password = Column(String(128), nullable=False)  # NT hash
    is_active = Column(Boolean, default=True)
    device_group = Column(String(64), nullable=True)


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