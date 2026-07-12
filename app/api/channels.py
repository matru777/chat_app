from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.channel import Channel, ChannelMember
from app.models.workspace import WorkspaceMember
from app.schemas.channel import ChannelCreate, ChannelResponse

router = APIRouter(prefix="/channels", tags=["Channels"])

@router.post("/", response_model=ChannelResponse, status_code=status.HTTP_201_CREATED)
async def create_channel(
    channel_in: ChannelCreate, 
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db)
):
    """Creates a new channel inside a specific workspace."""

    result = await db.execute(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == channel_in.workspace_id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    
    membership = result.scalars().first()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="You must be a member of the workspace to create a channel."
        )

    new_channel = Channel(
        name=channel_in.name,
        workspace_id=channel_in.workspace_id,
        is_public=channel_in.is_public
    )
    db.add(new_channel)
    await db.flush()

    if not new_channel.is_public:
        new_member = ChannelMember(
            channel_id=new_channel.id,
            user_id=current_user.id
        )
        db.add(new_member)

    await db.commit()
    await db.refresh(new_channel)

    return new_channel