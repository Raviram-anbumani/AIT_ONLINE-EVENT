from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AdminPublicProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str
    title: str
    department: str
    avatar_color: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None
