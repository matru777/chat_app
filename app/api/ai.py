from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel
from typing import List, Optional
import json
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.channel import ChannelMember
from app.core.config import settings
from app.workers.tasks import openai_client
from app.core.ai_tools import search_workspace_knowledge, get_pending_action_items

router = APIRouter(prefix="/ai", tags=["Workspace AI"])

class AIChatRequest(BaseModel):
    message: str
    workspace_id: str
    history: Optional[List[dict]] = []

@router.post("/chat")
async def ask_workspace_ai(
    request: AIChatRequest, 
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    # Get private channels the user is a member of
    membership_result = await db.execute(
        select(ChannelMember.channel_id).where(ChannelMember.user_id == current_user.id)
    )
    private_channels = [str(c) for c in membership_result.scalars().all()]
    
    # Get all public channels in the workspace
    from app.models.channel import Channel
    public_channels_result = await db.execute(
        select(Channel.id).where(Channel.workspace_id == request.workspace_id, Channel.is_public == True)
    )
    public_channels = [str(c) for c in public_channels_result.scalars().all()]
    
    allowed_channel_ids = list(set(private_channels + public_channels))

    tools = [
        {
            "type": "function",
            "function": {
                "name": "search_workspace_knowledge",
                "description": "Searches past chat messages, thread summaries, and documents.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "The search query."},
                        "channel_name": {"type": "string", "description": "Optional filter. If the user asks about a specific channel (e.g. 'general' or 'backend'), put the name here."},
                        "source_type": {
                            "type": "string", 
                            "description": "Optional filter. Use 'message_chunk' for raw chats, 'thread_summary' for high-level thread overviews, or 'document' for uploaded files.",
                            "enum": ["message_chunk", "thread_summary", "document"]
                        }
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_pending_action_items",
                "description": "Fetches a list of pending action items or tasks.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "owner_name": {"type": "string", "description": "Filter by person's name (optional)."}
                    }
                }
            }
        }
    ]

    # 3. Context Assembly (Memory Injection!)
    system_prompt = (
        f"You are a helpful Workspace AI. You are talking to {current_user.username}. "
        "CRITICAL INSTRUCTION: If the user asks about past conversations, decisions, tasks, or promises they made, "
        "you MUST use your tools (search_workspace_knowledge or get_pending_action_items) to search the database before answering."
    )
    messages = [{"role": "system", "content": system_prompt}]
    
    # Prepend the stateless memory from the frontend
    for h in request.history:
        messages.append(h)
    messages.append({"role": "user", "content": request.message})

    response = await openai_client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto"
    )
    response_message = response.choices[0].message

    if response_message.tool_calls:
        messages.append(response_message)
        
        for tool_call in response_message.tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)
            tool_result = ""
            
            if function_name == "search_workspace_knowledge":
                # Securely pass DB, Workspace ID, and Allowed Channels!
                tool_result = await search_workspace_knowledge(
                    db=db,
                    query=function_args.get("query"),
                    workspace_id=request.workspace_id,
                    allowed_channel_ids=allowed_channel_ids,
                    channel_name=function_args.get("channel_name"),
                    source_type=function_args.get("source_type")
                )
            elif function_name == "get_pending_action_items":
                tool_result = await get_pending_action_items(
                    db, 
                    allowed_channel_ids=allowed_channel_ids, 
                    owner_name=function_args.get("owner_name")
                )
                
            messages.append({
                "tool_call_id": tool_call.id,
                "role": "tool",
                "name": function_name,
                "content": tool_result
            })
            
        final_response = await openai_client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=messages
        )
        return {"answer": final_response.choices[0].message.content}
    return {"answer": response_message.content}