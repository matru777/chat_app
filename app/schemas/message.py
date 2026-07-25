from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from datetime import datetime
from typing import Optional, List

class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1)
    parent_message_id: Optional[UUID] = None
    mentioned_user_ids: Optional[List[UUID]] = None

class MessageResponse(BaseModel):
    id: UUID
    content: str
    user_id: UUID
    author_username: Optional[str] = None
    channel_id: Optional[UUID] = None
    direct_conversation_id: Optional[UUID] = None
    
    parent_message_id: Optional[UUID] = None
    created_at: datetime
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


    model_config = ConfigDict(from_attributes=True)

    