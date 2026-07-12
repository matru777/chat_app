import redis.asyncio as redis
import json
from typing import Any

from app.core.config import settings

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

async def publish_message(channel_id: str, message_data: Any):
    """
    Takes a message and blasts it to the Redis 'chat_updates' channel.
    """

    payload = {
        "channel_id": channel_id,
        "message": message_data
    }

    await redis_client.publish("chat_updates",json.dumps(payload))

