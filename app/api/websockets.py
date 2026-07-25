from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
import jwt

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.websockets import manager
from app.models.channel import Channel
from app.models.direct_conversation import DirectConversation

router = APIRouter(prefix="/ws", tags=["WebSockets"])

@router.websocket("/{channel_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    channel_id: str,
    token: str = Query(...)
):
    
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=1008)
            return
    except:
        await websocket.close(code=1008)
        return
    
    async with AsyncSessionLocal() as db:
        channel = await db.get(Channel, channel_id)
        if not channel:
            dm = await db.get(DirectConversation, channel_id)
            if not dm:
                await websocket.close(code=1008)
                return
    
    # await manager.connect(websocket, channel_id, user_id)

    # try:
    #     data = await websocket.receive_text()
    # except WebSocketDisconnect:
    #     manager.disconnect(websocket, channel_id, user_id)

    await manager.connect(websocket, channel_id, user_id)

    try:
        while True:
            # Keep the WebSocket alive.
            # Your app currently sends chat messages via HTTP,
            # so we simply wait for any incoming frames.
            await websocket.receive_text()

    except WebSocketDisconnect:
        await manager.disconnect(websocket, channel_id, user_id)

    except Exception:
        await manager.disconnect(websocket, channel_id, user_id)