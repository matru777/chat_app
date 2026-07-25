from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime
from typing import List, Optional
class DirectConversationCreate(BaseModel):
    # To start a DM, you just send a list of user IDs you want to chat with!
    member_ids: List[UUID]
class DirectConversationResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    created_at: datetime
    other_member_name: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)