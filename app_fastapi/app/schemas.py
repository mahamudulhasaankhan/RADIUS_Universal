from pydantic import BaseModel, ConfigDict


class RadUserBase(BaseModel):
    username: str
    is_active: bool = True
    full_name: str = ""
    email: str = ""
    phone_number: str = ""
    employee_id: str = ""
    department: str = ""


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