from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import text, desc
from typing import List
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.message import Message
from app.models.workspace import WorkspaceMember
from app.models.channel import Channel, ChannelMember
from app.schemas.search import SearchResult
from app.schemas.message import MessageResponse

router = APIRouter(tags=["Search"])

@router.get("/workspaces/{workspace_id}/search", response_model=List[SearchResult])
async def search_workspace_messages(
    workspace_id: str,
    q: str = Query(..., min_length=1, description="The keyword to search for"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Searches across all channels in a workspace using PostgreSQL Full-Text Search."""

    membership = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == current_user.id)
    )
    if not membership.scalars().first():
        raise HTTPException(status_code=403, detail="Not authorized to view this workspace")
    

    channels_query = await db.execute(
        select(Channel.id, Channel.name).outerjoin(
            ChannelMember, 
            (Channel.id == ChannelMember.channel_id) & (ChannelMember.user_id == current_user.id)
        ).where(
            Channel.workspace_id == workspace_id,
            (Channel.is_public == True) | (ChannelMember.user_id != None)
        )
    )

    authorized_channels = {str(c.id): c.name for c in channels_query.all()}
    
    if not authorized_channels:
        return []

    search_query = select(Message).where(
        Message.channel_id.in_(list(authorized_channels.keys())),
        Message.search_vector.op("@@")(text("plainto_tsquery('english', :q)")).bindparams(q=q)
    ).order_by(desc(Message.created_at)).limit(50)

    results = await db.execute(search_query)
    messages = results.scalars().all()

    final_results = []
    for msg in messages:
        msg_resp = MessageResponse.model_validate(msg)
        final_results.append(
            SearchResult(
                message=msg_resp,
                channel_name=authorized_channels.get(str(msg.channel_id))
            )
        )
        
    return final_results