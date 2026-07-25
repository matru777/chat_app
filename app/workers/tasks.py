import time
import logging
import asyncio
from typing import List
import uuid
from fastembed import TextEmbedding
from qdrant_client.http.models import PointStruct
from sqlalchemy.future import select
from sqlalchemy import asc
from app.core.qdrant import qdrant_client, COLLECTION_NAME
from app.core.database import AsyncSessionLocal
from app.models.message import Message
from app.models.channel import Channel
from app.core.celery_app import celery_app
from app.models.user import User


from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool
from app.core.config import settings

from openai import AsyncOpenAI
from app.models.thread_summary import ThreadSummary
from sqlalchemy import func

import io
from pypdf import PdfReader
from app.models.document import Document
from app.core.minio import minio_client, BUCKET_NAME

import json
from sqlalchemy import delete
from app.models.action_item import ActionItem, ActionItemStatus

logger = logging.getLogger(__name__)

embedding_model = TextEmbedding()
openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

async def async_index_message(message_id: str,db):
    """The async worker that fetches from Postgres and chunks the conversation."""
    async with AsyncSessionLocal() as db:
        msg = await db.get(Message, message_id)
        if not msg:
            return
        
        thread_id = msg.parent_message_id if msg.parent_message_id else msg.id

        parent = await db.get(Message, thread_id)
        replies_result = await db.execute(
            select(Message).where(Message.parent_message_id == thread_id).order_by(asc(Message.created_at))
        )
        all_messages = [parent] + list(replies_result.scalars().all())

        user_ids = list(set([m.user_id for m in all_messages]))
        users_result = await db.execute(select(User).where(User.id.in_(user_ids)))
        user_map = {u.id: u.username for u in users_result.scalars().all()}

        CHUNK_SIZE=20

        message_index = next((i for i, m in enumerate(all_messages) if m.id == msg.id), 0)
        chunk_index = message_index // CHUNK_SIZE
        
        start_idx = chunk_index * CHUNK_SIZE
        end_idx = start_idx + CHUNK_SIZE
        chunk_messages = all_messages[start_idx:end_idx]
        text_block = "\n".join([f"{user_map.get(m.user_id, 'Unknown')}: {m.content}" for m in chunk_messages])
        vector = list(embedding_model.embed([text_block]))[0]

        chunk_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{thread_id}_chunk_{chunk_index}"))
        
        channel = await db.get(Channel, parent.channel_id) if parent.channel_id else None

        qdrant_client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                PointStruct(
                    id=chunk_uuid,
                    vector=vector.tolist(),
                    payload={
                        "workspace_id": str(channel.workspace_id) if channel else None,
                        "channel_id": str(parent.channel_id) if parent.channel_id else None,
                        "channel_name": channel.name if channel else "Unknown",
                        "thread_id": str(thread_id),
                        "source_type": "message_chunk",
                        "chunk_index": chunk_index,
                        "text": text_block,
                        "timestamp": chunk_messages[-1].created_at.isoformat() if chunk_messages[-1].created_at else None # Rich Metadata!
                    }
                )
            ]
        )
        logger.info(f"Indexed Thread {thread_id} (Chunk {chunk_index}) to Qdrant!")

async def async_extract_action_items(thread_id: str, transcript: str, db):
    """Uses OpenAI JSON mode to extract structured tasks from a transcript."""
    logger.info(f"🕵️ Extracting Action Items for Thread {thread_id}...")
    
    response = await openai_client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system", 
                "content": "You are a precise AI. Extract assigned tasks from the conversation. Return STRICTLY a JSON object with a single key 'action_items', which is a list of objects containing 'owner' (the person assigned) and 'task' (description). If there are no tasks, return {\"action_items\": []}."
            },
            {"role": "user", "content": transcript}
        ]
    )
    
    # Parse the guaranteed JSON response
    try:
        data = json.loads(response.choices[0].message.content)
        action_items = data.get("action_items", [])
    except Exception as e:
        logger.error(f"Failed to parse Action Items JSON: {e}")
        return

    # Delete old 'pending' action items for this thread to prevent duplicates as the thread grows
    await db.execute(
        delete(ActionItem).where(
            ActionItem.thread_id == thread_id, 
            ActionItem.status == ActionItemStatus.PENDING
        )
    )

    # Insert the newly extracted tasks
    for item in action_items:
        new_action = ActionItem(
            thread_id=thread_id,
            owner=item.get("owner", "Unknown"),
            task=item.get("task", "Unknown Task"),
            status=ActionItemStatus.PENDING
        )
        db.add(new_action)
        
    await db.commit()
    logger.info(f"Saved {len(action_items)} Action Items into PostgreSQL!")


async def async_generate_thread_summary(thread_id: str, db):
    """Fetches a long thread, sends it to OpenAI, and embeds the summary into Qdrant!"""
    parent = await db.get(Message, thread_id)
    replies_result = await db.execute(
        select(Message).where(Message.parent_message_id == thread_id).order_by(asc(Message.created_at))
    )
    replies = list(replies_result.scalars().all())
    all_messages = [parent] + replies
    reply_count = len(replies)
    
    user_ids = list(set([m.user_id for m in all_messages]))
    users_result = await db.execute(select(User).where(User.id.in_(user_ids)))
    user_map = {u.id: u.username for u in users_result.scalars().all()}
    transcript = "\n".join([f"{user_map.get(m.user_id, 'Unknown')}: {m.content}" for m in all_messages])
    prompt = f"Summarize the following chat thread in 2-3 concise sentences. Focus on the main decisions and topics discussed:\n\n{transcript}"
    
    logger.info(f"🤖 Sending Thread {thread_id} to OpenAI for summarization...")
    response = await openai_client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}]
    )
    summary_text = response.choices[0].message.content
    
    
    existing_result = await db.execute(select(ThreadSummary).where(ThreadSummary.thread_id == thread_id))
    summary_record = existing_result.scalars().first()
    
    if summary_record:
        summary_record.summary = summary_text
        summary_record.version += 1
        summary_record.reply_count = reply_count
    else:
        summary_record = ThreadSummary(thread_id=thread_id, summary=summary_text, reply_count=reply_count)
        db.add(summary_record)
        
    await db.commit()
    
    # 5. Embed the Summary and push it to Qdrant!
    vector = list(embedding_model.embed([summary_text]))[0]
    summary_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"summary_{thread_id}"))
    channel = await db.get(Channel, parent.channel_id) if parent.channel_id else None
    
    qdrant_client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            PointStruct(
                id=summary_uuid,
                vector=vector.tolist(),
                payload={
                    "workspace_id": str(channel.workspace_id) if channel else None,
                    "channel_id": str(parent.channel_id) if parent.channel_id else None,
                    "thread_id": str(thread_id),
                    "source_type": "thread_summary",
                    "summary_version": summary_record.version,
                    "text": summary_text
                }
            )
        ]
    )
    await async_extract_action_items(thread_id, transcript, db)
    logger.info(f"SUCCESS! Generated Thread Summary for {thread_id} (Version {summary_record.version})")

async def async_index_document(document_id: str, db):
    """Downloads a file from MinIO, extracts text, chunks it, and indexes it into Qdrant!"""
    # 1. Fetch Document metadata from PostgreSQL
    doc = await db.get(Document, document_id)
    if not doc:
        return
        
    if doc.mime_type not in ["application/pdf", "text/plain", "text/markdown", "text/csv"]:
        logger.info(f"Skipping indexing for {doc.file_name} (Unsupported type: {doc.mime_type})")
        return

    logger.info(f"📄 Extracting text from Document: {doc.file_name}...")
    
    # 2. Securely stream the file from MinIO directly into memory
    response = minio_client.get_object(BUCKET_NAME, doc.file_url)
    file_bytes = response.read()
    response.close()
    response.release_conn()

    # 3. Extract Text based on file type
    extracted_text = ""
    if doc.mime_type == "application/pdf":
        pdf = PdfReader(io.BytesIO(file_bytes))
        for page in pdf.pages:
            extracted_text += page.extract_text() + "\n"
    else:
        # It's a raw text file
        extracted_text = file_bytes.decode("utf-8", errors="ignore")
        
    if not extracted_text.strip():
        logger.warning(f"No text extracted from {doc.file_name}")
        return

    CHUNK_SIZE = 500
    words = extracted_text.split()
    chunks = []
    current_chunk = []
    
    for word in words:
        current_chunk.append(word)
        if len(" ".join(current_chunk)) > CHUNK_SIZE:
            chunks.append(" ".join(current_chunk))
            current_chunk = []
    if current_chunk:
        chunks.append(" ".join(current_chunk))

    # 5. Embed and push all chunks to Qdrant
    parent_msg = await db.get(Message, doc.message_id)
    channel_id = parent_msg.channel_id if parent_msg else None
    
    points = []
    for i, chunk_text in enumerate(chunks):
        vector = list(embedding_model.embed([chunk_text]))[0]
        chunk_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"doc_{doc.id}_chunk_{i}"))
        
        points.append(
            PointStruct(
                id=chunk_uuid,
                vector=vector.tolist(),
                payload={
                    "channel_id": str(channel_id) if channel_id else None,
                    "document_id": str(doc.id),
                    "source_type": "document",
                    "chunk_index": i,
                    "text": chunk_text # Save the extracted text so the LLM can read it!
                }
            )
        )
        
    # Batch upsert all chunks at once for speed
    qdrant_client.upsert(collection_name=COLLECTION_NAME, points=points)
    logger.info(f"Indexed {len(chunks)} semantic chunks from {doc.file_name} into Qdrant!")


worker_loop = asyncio.new_event_loop()
asyncio.set_event_loop(worker_loop)

@celery_app.task(name="index_message_to_qdrant")
def index_message_to_qdrant(message_id: str):
    """Celery wrapper that safely reuses a persistent Windows event loop."""
    async def run_task():
        temp_engine = create_async_engine(settings.async_database_url, poolclass=NullPool)
        TempSession = async_sessionmaker(bind=temp_engine, expire_on_commit=False)
        
        async with TempSession() as db:
            await async_index_message(message_id, db)
            
        await temp_engine.dispose()
    # Use run_until_complete instead of asyncio.run() so we don't close the loop!
    worker_loop.run_until_complete(run_task())
    return True

@celery_app.task(name="generate_thread_summary")
def generate_thread_summary(thread_id: str):
    """Celery wrapper for OpenAI summarization."""
    async def run_task():
        temp_engine = create_async_engine(settings.async_database_url, poolclass=NullPool)
        TempSession = async_sessionmaker(bind=temp_engine, expire_on_commit=False)
        async with TempSession() as db:
            await async_generate_thread_summary(thread_id, db)
        await temp_engine.dispose()
    # Reuse our safe Windows event loop!
    worker_loop.run_until_complete(run_task())
    return True

@celery_app.task(name="index_document_to_qdrant")
def index_document_to_qdrant(document_id: str):
    """Celery wrapper for Document Extraction."""
    async def run_task():
        temp_engine = create_async_engine(settings.async_database_url, poolclass=NullPool)
        TempSession = async_sessionmaker(bind=temp_engine, expire_on_commit=False)
        async with TempSession() as db:
            await async_index_document(document_id, db)
        await temp_engine.dispose()
        
    worker_loop.run_until_complete(run_task())
    return True

@celery_app.task(name="send_offline_email_notification")
def send_offline_email_notification(user_id: str, message_content: str):
    logger.info(f"Preparing email for {user_id}...")
    
    # Simulate high network latency (e.g., waiting for AWS to respond)
    time.sleep(3)
    
    logger.info(f"EMAIL SENT: '{message_content}'")
    return True

@celery_app.task(name="notify_mentioned_users")
def notify_mentioned_users(author_id: str, mentioned_user_ids: list[str], message_content: str):
    logger.info(f"Preparing to send Mobile Push Notifications to {len(mentioned_user_ids)} users...")
    
    for uid in mentioned_user_ids:
        logger.info(f"   -> Buzzing phone for user {uid}...")
        # Simulating the latency of pinging Apple/Google Push Notification API
        time.sleep(1) 
        
    logger.info("ALL MENTIONS DELIVERED SUCCESSFULLY")
    return True
