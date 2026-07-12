from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from datetime import datetime

class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1)

class MessageResponse(BaseModel):
    id: UUID
    content: str
    user_id: UUID
    channel_id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

    