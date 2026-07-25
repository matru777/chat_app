from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from typing import List, Optional
from datetime import datetime
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.workspace import WorkspaceMember
from app.models.direct_conversation import DirectConversation, DirectConversationMember
from app.models.message import Message
from app.schemas.direct_conversation import DirectConversationCreate, DirectConversationResponse
from app.schemas.message import MessageCreate, MessageResponse
from app.core.websockets import manager
from app.workers.tasks import send_offline_email_notification

router = APIRouter(tags=["Direct Messages"])

@router.get("/workspaces/{workspace_id}/direct_conversations", response_model=List[DirectConversationResponse])
async def list_direct_conversations(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fetches all Direct Conversations the user is a part of in this workspace."""
    # Step 1: Find conversations the user is in
    query = (
        select(DirectConversation.id, DirectConversation.workspace_id, DirectConversation.created_at)
        .join(DirectConversationMember, DirectConversation.id == DirectConversationMember.conversation_id)
        .where(
            DirectConversation.workspace_id == workspace_id,
            DirectConversationMember.user_id == current_user.id
        )
    )
    result = await db.execute(query)
    rows = result.all()
    
    response_list = []
    for row in rows:
        # For each conversation, find the OTHER member's username
        other_member_query = (
            select(User.username)
            .join(DirectConversationMember, User.id == DirectConversationMember.user_id)
            .where(
                DirectConversationMember.conversation_id == row.id,
                DirectConversationMember.user_id != current_user.id
            )
        )
        other_member_result = await db.execute(other_member_query)
        other_username = other_member_result.scalars().first()
        
        response_list.append(
            DirectConversationResponse(
                id=row.id,
                workspace_id=row.workspace_id,
                created_at=row.created_at,
                other_member_name=other_username or "Unknown"
            )
        )
        
    return response_list

@router.post("/workspaces/{workspace_id}/direct_conversations", response_model=DirectConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_direct_conversation(
    workspace_id: str,
    dm_in: DirectConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Starts a new Direct Message conversation in a workspace."""

    membership = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == current_user.id)
    )
    if not membership.scalars().first():
        raise HTTPException(status_code=403, detail="Not authorized in this workspace")
    
    if current_user.id not in dm_in.member_ids:
        dm_in.member_ids.append(current_user.id)


    new_dm = DirectConversation(workspace_id=workspace_id)
    db.add(new_dm)
    await db.commit()
    await db.refresh(new_dm)

    for member_id in dm_in.member_ids:
        member = DirectConversationMember(conversation_id=new_dm.id, user_id=member_id)
        db.add(member)
        
    await db.commit()
    return new_dm

@router.post("/direct_conversations/{conversation_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_dm_message(
    conversation_id: str,
    message_in: MessageCreate, 
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    """Sends a message to a Direct Conversation. (Reuses all Phase 4-8 Logic!)"""

    membership = await db.execute(
        select(DirectConversationMember).where(DirectConversationMember.conversation_id == conversation_id, DirectConversationMember.user_id == current_user.id)
    )
    if not membership.scalars().first():
        raise HTTPException(status_code=403, detail="Not a member of this DM")
    
    new_message = Message(
        content=message_in.content,
        user_id=current_user.id,
        direct_conversation_id=conversation_id,
        parent_message_id=message_in.parent_message_id
    )
    db.add(new_message)
    await db.commit()
    await db.refresh(new_message)

    # 3. Broadcast to WebSockets (Reuses Redis!)
    message_data = MessageResponse.model_validate(new_message).model_dump(mode="json")
    await manager.broadcast_to_channel(conversation_id, message_data)

    send_offline_email_notification.delay(str(current_user.id), message_in.content)
    
    return new_message


@router.get("/direct_conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_dm_messages(
    conversation_id: str,
    cursor: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fetches DM history using Cursor Pagination."""
    
    membership = await db.execute(
        select(DirectConversationMember).where(DirectConversationMember.conversation_id == conversation_id, DirectConversationMember.user_id == current_user.id)
    )
    if not membership.scalars().first():
        raise HTTPException(status_code=403, detail="Not a member of this DM")
    query = select(Message).where(Message.direct_conversation_id == conversation_id, Message.parent_message_id == None)
    if cursor:
        query = query.where(Message.created_at < cursor)
        
    query = query.order_by(desc(Message.created_at)).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()