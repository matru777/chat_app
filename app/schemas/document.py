from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime

class DocumentResponse(BaseModel):
    id: UUID
    message_id: UUID
    user_id: UUID
    file_name: str
    file_url: str
    mime_type: str
    file_size_bytes: int
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
