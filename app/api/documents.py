from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import uuid
import logging
from datetime import timedelta

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.message import Message
from app.models.channel import Channel, ChannelMember
from app.models.document import Document
from app.schemas.document import DocumentResponse
from app.core.minio import minio_client, BUCKET_NAME
from app.workers.tasks import index_document_to_qdrant

router = APIRouter(tags=["Documents"])
logger = logging.getLogger(__name__)


@router.post("/channels/{channel_id}/messages/files", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    channel_id: str,
    content: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    
    """Uploads a file directly to MinIO and creates a chat message with the attachment."""

    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
        
    if not channel.is_public:
        membership = await db.execute(
            select(ChannelMember).where(ChannelMember.channel_id == channel.id, ChannelMember.user_id == current_user.id)
        )
        if not membership.scalars().first():
            raise HTTPException(status_code=403, detail="Not authorized to upload to this channel")
        
    new_message = Message(
        content=content,
        user_id=current_user.id,
        channel_id=channel.id
    )
    db.add(new_message)
    await db.flush()

    file_extension = file.filename.split(".")[-1] if "." in file.filename else ""
    unique_filename = f"{new_message.id}_{uuid.uuid4().hex}.{file_extension}"

    try:
        minio_client.put_object(
            bucket_name=BUCKET_NAME,
            object_name=unique_filename,
            data=file.file,
            length=-1, # Unknown length for streaming large files
            part_size=10*1024*1024, # Stream in 10MB chunks
            content_type=file.content_type
        )
    except Exception as e:
        logger.error(f"Failed to upload to MinIO: {e}")
        raise HTTPException(status_code=500, detail="Failed to upload file")
    

    new_doc = Document(
        message_id=new_message.id,
        user_id=current_user.id,
        file_name=file.filename,
        file_url=unique_filename, 
        mime_type=file.content_type,
        file_size_bytes=file.size or 0
    )
    db.add(new_doc)

    await db.commit()
    await db.refresh(new_doc)
    index_document_to_qdrant.delay(str(new_doc.id))

    return new_doc

@router.get("/documents/{document_id}/download")
async def download_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Generates a secure, temporary Pre-Signed URL to view/download a private file."""
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    try:
        presigned_url = minio_client.presigned_get_object(
            bucket_name=BUCKET_NAME,
            object_name=doc.file_url,
            expires=timedelta(hours=1)
        )
        return {"download_url": presigned_url}
    except Exception as e:
        logger.error(f"Failed to generate presigned URL: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate secure link")