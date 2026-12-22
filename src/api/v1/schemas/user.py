from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from models.enums import UserRole


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str | None
    is_active: bool
    role: UserRole
    created_at: datetime
    updated_at: datetime
