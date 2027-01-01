from pydantic import BaseModel
from uuid import UUID
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class DsaiCourseCreate(BaseModel):
    title: str
    description: Optional[str] = None
    level_id: int


class DsaiCourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    level_id: Optional[int] = None
    is_active: Optional[bool] = None


class DsaiCourseResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    level_id: int
    filename: str
    mime_type: str
    size_bytes: int
    is_active: bool
    created_by: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

   