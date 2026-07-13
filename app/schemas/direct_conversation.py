from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime
from typing import List
class DirectConversationCreate(BaseModel):
    # To start a DM, you just send a list of user IDs you want to chat with!
    member_ids: List[UUID]
class DirectConversationResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)