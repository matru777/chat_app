from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from datetime import datetime
from typing import Optional

class ChannelCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    workspace_id: UUID
    is_public: bool = True

class ChannelResponse(BaseModel):
    id: UUID
    name: str
    workspace_id: UUID
    is_public: bool
    created_at: datetime

class ChannelMemberResponse(BaseModel):
    channel_id: UUID
    user_id: UUID
    joined_at: datetime
    username: Optional[str] = None
    is_online: Optional[bool] = None
    last_seen: Optional[float] = None
    
    model_config = ConfigDict(from_attributes=True)