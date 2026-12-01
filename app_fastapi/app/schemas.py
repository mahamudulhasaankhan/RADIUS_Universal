from pydantic import BaseModel, ConfigDict


class RadUserBase(BaseModel):
    username: str
    is_active: bool = True
    device_group: str | None = None


class RadUserCreate(RadUserBase):
    password: str


class RadUserRead(RadUserBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    # password intentionally omitted from read schema


class NasRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nasname: str
    shortname: str | None = None
    type: str | None = None
    description: str | None = None
    device_group: str | None = None