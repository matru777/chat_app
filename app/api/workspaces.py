from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse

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
