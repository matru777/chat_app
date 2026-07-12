from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from datetime import datetime
from typing import Optional

class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1)
    parent_message_id: Optional[UUID] = None

class MessageResponse(BaseModel):
    id: UUID
    content: str
    user_id: UUID
    channel_id: UUID
    parent_message_id: Optional[UUID] = None
    created_at: datetime
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    