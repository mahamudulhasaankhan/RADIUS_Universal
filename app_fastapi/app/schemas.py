from pydantic import BaseModel, ConfigDict, Field


class RadUserBase(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    is_active: bool = True
    full_name: str = ""
    email: str = ""
    phone_number: str = ""
    employee_id: str = ""
    department: str = ""
    nas_permissions: list[str] = Field(default_factory=list)
    calling_station_ids: list[str] = Field(default_factory=list)


class RadUserCreate(RadUserBase):
    password: str = Field(min_length=1, max_length=128)


class RadUserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=1, max_length=64)
    is_active: bool | None = None
    full_name: str | None = None
    email: str | None = None
    phone_number: str | None = None
    employee_id: str | None = None
    department: str | None = None
    password: str | None = Field(default=None, max_length=128)
    nas_permissions: list[str] | None = None
    calling_station_ids: list[str] | None = None


class RadUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    is_active: bool
    full_name: str = ""
    email: str = ""
    phone_number: str = ""
    employee_id: str = ""
    department: str = ""
    # password hashes are intentionally never returned


class NasRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nasname: str
    shortname: str | None = None
    type: str | None = None
    description: str | None = None
    device_group: str | None = None
    # NAS shared secrets are intentionally never returned
