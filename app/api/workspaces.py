from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse, WorkspaceMemberResponse
from app.core.presence import get_multiple_users_presence
from typing import List

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])

@router.post("/", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    workspace_in: WorkspaceCreate, 
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Creates a new workspace and sets the current user as the Admin."""

    new_workspace = Workspace(
        name=workspace_in.name,
        owner_id=current_user.id
    )
    db.add(new_workspace)

    await db.flush()

    new_member = WorkspaceMember(
        workspace_id=new_workspace.id,
        user_id=current_user.id,
        role="admin"
    )
    db.add(new_member)

    await db.commit()
    await db.refresh(new_workspace)

    return new_workspace

@router.get("/{workspace_id}/members", response_model=List[WorkspaceMemberResponse])
async def get_workspace_members(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Fetches all members of a workspace and merges their live Redis presence."""

    membership = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == current_user.id)
    )   

    if not membership.scalars().first():
        raise HTTPException(status_code=403, detail="Not authorized to view this workspace")
    
    members_result = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id)
    )
    members = members_result.scalars().all()

    user_ids = [str(member.user_id) for member in members]
    presence_data = await get_multiple_users_presence(user_ids)

    response_list = []
    for member in members:
        uid = str(member.user_id)
        member_dict = member.__dict__.copy()

        if uid in presence_data:
            member_dict["is_online"] = presence_data[uid]["online"]
            member_dict["last_seen"] = presence_data[uid]["last_seen"]
            
        response_list.append(member_dict)

    return response_list