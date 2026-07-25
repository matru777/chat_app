from qdrant_client.http.models import Filter, FieldCondition, MatchValue, MatchAny
from app.core.qdrant import qdrant_client, COLLECTION_NAME
from app.workers.tasks import embedding_model
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.action_item import ActionItem, ActionItemStatus
from app.models.channel import Channel
import json

async def search_workspace_knowledge(
    db: AsyncSession, 
    query: str, 
    workspace_id: str, 
    allowed_channel_ids: list[str],
    channel_name: str = None, 
    source_type: str = None
) -> str:

    """Tool 1: Semantic search with strict Backend RBAC and multi-tenancy."""
    vector = list(embedding_model.embed([query]))[0]
    must_conditions = []
    must_conditions.append(FieldCondition(key="workspace_id", match=MatchValue(value=workspace_id)))
    must_conditions.append(FieldCondition(key="channel_id", match=MatchAny(any=allowed_channel_ids)))

    if channel_name:
        channel_result = await db.execute(select(Channel).where(Channel.workspace_id == workspace_id, Channel.name.ilike(f"%{channel_name}%")))
        found_channel = channel_result.scalars().first()
        # Ensure they actually have access to the channel the AI guessed!
        if found_channel and str(found_channel.id) in allowed_channel_ids:
            must_conditions.append(FieldCondition(key="channel_id", match=MatchValue(value=str(found_channel.id))))
            
    if source_type:
        must_conditions.append(FieldCondition(key="source_type", match=MatchValue(value=source_type)))
        
    results = qdrant_client.search(
        collection_name=COLLECTION_NAME,
        query_vector=vector.tolist(),
        query_filter=Filter(must=must_conditions),
        limit=5
    )
    
    if not results:
        return "No relevant information found."

    context = []
    for r in results:
        context.append(json.dumps({
            "source": r.payload.get("source_type"),
            "channel": r.payload.get("channel_name"),
            "time": r.payload.get("timestamp"),
            "text": r.payload.get("text")
        }))
        
    return "\n".join(context)

async def get_pending_action_items(db: AsyncSession, allowed_channel_ids: list[str], owner_name: str = None) -> str:
    """Tool 2: Fetches perfectly structured Action Items directly from the Postgres database."""
    from app.models.message import Message
    
    # Securely join with the Message table to ensure the action item belongs to a channel the user has access to!
    query = (
        select(ActionItem)
        .join(Message, ActionItem.thread_id == Message.id)
        .where(
            ActionItem.status == ActionItemStatus.PENDING,
            Message.channel_id.in_(allowed_channel_ids)
        )
    )
    
    if owner_name:
        query = query.where(ActionItem.owner.ilike(f"%{owner_name}%"))
        
    result = await db.execute(query)
    items = result.scalars().all()
    if not items:
        return "No pending action items found."
    tasks = []
    for item in items:
        tasks.append(f"- Task: {item.task} (Owner: {item.owner})")
    return "\n".join(tasks)
