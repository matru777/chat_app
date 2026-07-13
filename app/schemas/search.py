from pydantic import BaseModel
from typing import Optional
from app.schemas.message import MessageResponse

class SearchResult(BaseModel):
    message: MessageResponse
    channel_name: Optional[str] = None