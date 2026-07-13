from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
import jwt

from app.core.config import settings
from app.core.database import get_db
from app.core.websockets import manager
from app.models.channel import Channel

router = APIRouter(prefix="/ws", tags=["WebSockets"])

@router.websocket("/{channel_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    channel_id: str,
    token: str = Query(...),
    db: AsyncSession = Depends(get_db)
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
    
    channel = await db.get(Channel, channel_id)
    if not channel:
        await websocket.close(code=1008)
        return
    
    await manager.connect(websocket, channel_id, user_id)

    try:
        data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, channel_id, user_id)