from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from typing import List, Optional
from datetime import datetime
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.message import Message
from app.models.channel import Channel, ChannelMember
from app.schemas.message import MessageCreate, MessageResponse
from app.core.websockets import manager

router = APIRouter(prefix="/channels", tags=["Messages"])

@router.post("/{channel_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_message(
    channel_id: str,
    message_in: MessageCreate, 
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Sends a message to a specific channel."""

    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    
    if not channel.is_public:
        result = await db.execute(
            select(ChannelMember)
            .where(ChannelMember.channel_id == channel.id)
            .where(ChannelMember.user_id == current_user.id)
        )
        if not result.scalars().first():
            raise HTTPException(status_code=403, detail="Not authorized to view this channel")
        
    new_message = Message(
    content=message_in.content,
    user_id=current_user.id,
    channel_id=channel.id
    )
    
    db.add(new_message)
    await db.commit()
    await db.refresh(new_message)

    message_data = MessageResponse.model_validate(new_message).model_dump(mode="json")
    await manager.broadcast_to_channel(channel_id, message_data)
    
    return new_message

@router.get("/{channel_id}/messages",  response_model=List[MessageResponse])
async def get_messages(
    channel_id: str,
    cursor: Optional[datetime] = Query(None, description="Timestamp of the oldest message you currently have"),
    limit: int = Query(50,ge=1,le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """
    Fetches message history using high-performance cursor pagination.
    """

    query = select(Message).where(Message.channel_id == channel_id)
    if cursor:
        query = query.where(Message.created_at < cursor)
    query = query.order_by(desc(Message.created_at)).limit(limit)
    result = await db.execute(query)
    messages = result.scalars().all()
    return messages