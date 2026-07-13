from fastapi import WebSocket
from typing import Dict, List, Any
import json
from app.core.redis import publish_message
import app.core.presence as presence

class ConnectionManager():
    def __init__(self):
        self.active_connections: Dict[str,List[WebSocket]]={}

    async def connect(self, websocket: WebSocket, channel_id: str, user_id: str):
        """Called when a user opens the app and connects."""
        await websocket.accept()
    
        if channel_id not in self.active_connections:
            self.active_connections[channel_id] = []
            
        self.active_connections[channel_id].append(websocket)

        await presence.mark_user_online(user_id)

    async def disconnect(self, websocket: WebSocket, channel_id: str, user_id: str):
        """Called when a user closes the app or loses internet."""
        if channel_id in self.active_connections:
            if websocket in self.active_connections[channel_id]:
                self.active_connections[channel_id].remove(websocket)

            if not self.active_connections[channel_id]:
                del self.active_connections[channel_id]

        await presence.mark_user_offline(user_id)

    async def broadcast_to_channel(self, channel_id: str, message_data: Any):
        """
        Instead of pushing to local RAM immediately, this now 
        hands the message off to Redis so ALL servers can see it.
        """
        await publish_message(channel_id, message_data)

    async def push_to_local_websockets(self, channel_id: str, message_data: Any):
        """
        This is a new internal method that actually sends the JSON to the user's screen.
        Only Redis Listener (which we will build next) is allowed to call this!
        """
        if channel_id in self.active_connections:
            for connection in self.active_connections[channel_id]:
                 await connection.send_json(message_data)

manager = ConnectionManager()
    
