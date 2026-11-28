from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StudentPublicProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    reg_no: str
    email: str
    college: str
    department: str
    year: str
    leetcode_username: str
    avatar_color: str
    account_status: str
    created_at: datetime
    last_login_at: datetime | None = None
