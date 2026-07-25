from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.channel import Channel, ChannelMember
from app.models.workspace import WorkspaceMember
from app.schemas.channel import ChannelCreate, ChannelResponse, ChannelMemberResponse
from app.core.presence import get_multiple_users_presence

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

@router.post("/{channel_id}/join",status_code=status.HTTP_201_CREATED)
async def join_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Adds the current user to a channel."""
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    
    existing = await db.execute(
        select(ChannelMember).where(ChannelMember.channel_id == channel.id, ChannelMember.user_id == current_user.id)
    )
    if existing.scalars().first():
        return {"message": "Already a member"}
        
    member = ChannelMember(channel_id=channel.id, user_id=current_user.id)
    db.add(member)
    await db.commit()
    return {"message": "Joined channel successfully"}

@router.delete("/{channel_id}/leave", status_code=status.HTTP_200_OK)
async def leave_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Removes the current user from a channel."""
    membership = await db.execute(
        select(ChannelMember).where(ChannelMember.channel_id == channel_id, ChannelMember.user_id == current_user.id)
    )
    member = membership.scalars().first()
    if not member:
        raise HTTPException(status_code=404, detail="Not a member of this channel")
        
    await db.delete(member)
    await db.commit()
    return {"message": "Left channel successfully"}

@router.get("/{channel_id}/members", response_model=list[ChannelMemberResponse])
async def get_channel_members(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fetches all members of a channel and merges their live Redis presence."""
    members_result = await db.execute(
        select(ChannelMember, User.username).join(User, ChannelMember.user_id == User.id).where(ChannelMember.channel_id == channel_id)
    )
    members_with_names = members_result.all()

    user_ids = [str(member.user_id) for member, _ in members_with_names]
    presence_data = await get_multiple_users_presence(user_ids)

    response_list = []
    for member, username in members_with_names:
        uid = str(member.user_id)
        member_dict = member.__dict__.copy()
        member_dict["username"] = username
        
        if uid in presence_data:
            member_dict["is_online"] = presence_data[uid]["online"]
            member_dict["last_seen"] = presence_data[uid]["last_seen"]
            
        response_list.append(member_dict)
        
    return response_list

from pydantic import BaseModel

class InviteRequest(BaseModel):
    user_id: str

@router.post("/{channel_id}/invite", status_code=status.HTTP_201_CREATED)
async def invite_to_channel(
    channel_id: str,
    request: InviteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
        
    if channel.is_public:
        raise HTTPException(status_code=400, detail="Cannot invite to public channels. They are open to everyone.")

    # Verify current user is a member of the private channel
    is_member = await db.execute(
        select(ChannelMember).where(ChannelMember.channel_id == channel.id, ChannelMember.user_id == current_user.id)
    )
    if not is_member.scalars().first():
        raise HTTPException(status_code=403, detail="Not authorized to invite to this channel")
        
    # Check if target user is already a member
    existing = await db.execute(
        select(ChannelMember).where(ChannelMember.channel_id == channel.id, ChannelMember.user_id == request.user_id)
    )
    if existing.scalars().first():
        return {"message": "Already a member"}
        
    new_member = ChannelMember(channel_id=channel.id, user_id=request.user_id)
    db.add(new_member)
    await db.commit()
    return {"message": "User invited successfully"}

@router.get("/me", response_model=list[ChannelResponse])
async def list_my_channels(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fetches ONLY channels (public or private) that the user has explicitly joined."""
    query = (
        select(Channel)
        .join(ChannelMember, Channel.id == ChannelMember.channel_id)
        .where(
            Channel.workspace_id == workspace_id,
            ChannelMember.user_id == current_user.id
        )
    )
    result = await db.execute(query)
    return result.scalars().all()

@router.get("/", response_model=list[ChannelResponse])
async def list_channels(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fetches public channels and private channels the user is a member of."""
    from sqlalchemy import and_, or_
    query = (
        select(Channel)
        .outerjoin(
            ChannelMember, 
            and_(Channel.id == ChannelMember.channel_id, ChannelMember.user_id == current_user.id)
        )
        .where(
            Channel.workspace_id == workspace_id,
            or_(Channel.is_public == True, ChannelMember.user_id != None)
        )
    )
    result = await db.execute(query)
    return result.scalars().all()
