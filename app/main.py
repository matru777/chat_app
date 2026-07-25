import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.workspaces import router as workspace_router
from app.api.channels import router as channel_router
from app.api.messages import router as message_router
from app.api.websockets import router as ws_router
from app.api.direct_conversations import router as dm_router
from app.api.search import router as search_router
from app.api.documents import router as documents_router
from app.api.ai import router as ai_router
import asyncio
import json

from app.core.redis import redis_client
from app.core.websockets import manager
from app.core.minio import ensure_bucket_exists
from app.core.qdrant import ensure_collection_exists

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

async def redis_listener():
    """Background task that constantly listens to the Redis channel."""
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("chat_updates")

    async for message in pubsub.listen():
        if message["type"] == "message":
            
            payload = json.loads(message["data"])
            channel_id = payload["channel_id"]
            message_data = payload["message"]
            
            await manager.push_to_local_websockets(channel_id, message_data)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"🚀 Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    logger.info(f"Connecting to database at {settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}")
    listener_task = asyncio.create_task(redis_listener())
    ensure_bucket_exists()
    ensure_collection_exists()

    yield

    logger.info("🛑 Shutting down the Chat Application...")
    listener_task.cancel()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan
)

app.include_router(auth_router)
app.include_router(workspace_router)
app.include_router(channel_router)
app.include_router(message_router)
app.include_router(ws_router)
app.include_router(dm_router)
app.include_router(search_router)
app.include_router(documents_router)
app.include_router(ai_router)

@app.get("/health")
async def health_check():
    """
    This endpoint is used by load balancers and container orchestrators 
    to verify that the FastAPI server is alive.
    """
    logger.info("Health check endpoint pinged.")
    return {"status":"ok","project": settings.PROJECT_NAME }

app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
async def serve_frontend():
    return FileResponse("frontend/index.html")

