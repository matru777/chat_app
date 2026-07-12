from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from datetime import datetime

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
    
    model_config = ConfigDict(from_attributes=True)