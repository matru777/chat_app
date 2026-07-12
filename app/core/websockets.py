from fastapi import WebSocket
from typing import Dict, List, Any

class ConnectionManager():
    def __init__(self):
        self.active_connections: Dict[str,List[WebSocket]]={}

    async def connect(self, websocket: WebSocket, channel_id: str):
        """Called when a user opens the app and connects."""
        await websocket.accept()
    
        if channel_id not in self.active_connections:
            self.active_connections[channel_id] = []
            
        self.active_connections[channel_id].append(websocket)

    def disconnect(self, websocket: WebSocket, channel_id: str):
        """Called when a user closes the app or loses internet."""
        if channel_id in self.active_connections:
            if websocket in self.active_connections[channel_id]:
                self.active_connections[channel_id].remove(websocket)

            if not self.active_connections[channel_id]:
                del self.active_connections[channel_id]

    async def broadcast_to_channel(self, channel_id: str, message_data: Any):
        """Called by our REST API to push a new message to everyone in the channel."""

        if channel_id in self.active_connections:
            for connection in self.active_connections[channel_id]:

                await connection.send_json(message_data)

manager = ConnectionManager()
    
