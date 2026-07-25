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
from app.workers.tasks import send_offline_email_notification
from app.models.message_mentions import MessageMention
from app.workers.tasks import notify_mentioned_users
from app.workers.tasks import index_message_to_qdrant
from app.workers.tasks import generate_thread_summary
from sqlalchemy import select, func, or_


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
        
    if message_in.parent_message_id:
        parent = await db.get(Message, message_in.parent_message_id)
        if not parent:
            raise HTTPException(status_code=404, detail="Parent message not found")
        # If the parent message ITSELF has a parent, reject the request to prevent deeply nested threads!
        if parent.parent_message_id is not None:
            raise HTTPException(status_code=400, detail="Nested threads are not allowed.")
        
    new_message = Message(
        content=message_in.content,
        user_id=current_user.id,
        channel_id=channel.id,
        parent_message_id=message_in.parent_message_id
    )
    
    db.add(new_message)
    await db.commit()
    await db.refresh(new_message)

    if message_in.mentioned_user_ids:
        for mentioned_uid in message_in.mentioned_user_ids:
            mention = MessageMention(message_id=new_message.id, mentioned_user_id=mentioned_uid)
            db.add(mention)
        await db.commit()

        string_uids = [str(uid) for uid in message_in.mentioned_user_ids]
        notify_mentioned_users.delay(str(current_user.id), string_uids, message_in.content)

    message_data = MessageResponse.model_validate(new_message).model_dump(mode="json")
    message_data["author_username"] = current_user.username
    await manager.broadcast_to_channel(channel_id, message_data)

    send_offline_email_notification.delay(str(current_user.id), message_in.content)
    index_message_to_qdrant.delay(str(new_message.id))

    if new_message.parent_message_id:
        replies_result = await db.execute(
            select(func.count(Message.id)).where(Message.parent_message_id == new_message.parent_message_id)
        )
        reply_count = replies_result.scalar()

        if reply_count > 0 and reply_count % 3 == 0:
            generate_thread_summary.delay(str(new_message.parent_message_id))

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

    query = select(Message, User.username).join(User, Message.user_id == User.id).where(Message.channel_id == channel_id).where(Message.parent_message_id == None)
    if cursor:
        query = query.where(Message.created_at < cursor)
    query = query.order_by(desc(Message.created_at)).limit(limit)
    result = await db.execute(query)
    
    response = []
    for msg, uname in result.all():
        msg_dict = msg.__dict__.copy()
        msg_dict["author_username"] = uname
        response.append(msg_dict)
        
    return response

@router.get("/{channel_id}/messages/{parent_message_id}/replies", response_model=List[MessageResponse])
async def get_thread_replies(
    channel_id: str,
    parent_message_id: str,
    cursor: Optional[datetime] = Query(None, description="Timestamp of the oldest reply you currently have"),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Fetches a specific thread using cursor pagination."""

    query = select(Message, User.username).join(User, Message.user_id == User.id).where(Message.parent_message_id == parent_message_id)
    
    if cursor:
        query = query.where(Message.created_at < cursor)
        
    query = query.order_by(desc(Message.created_at)).limit(limit)
    
    result = await db.execute(query)
    
    response = []
    for msg, uname in result.all():
        msg_dict = msg.__dict__.copy()
        msg_dict["author_username"] = uname
        response.append(msg_dict)
        
    return response
