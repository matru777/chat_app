import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.workspaces import router as workspace_router
from app.api.channels import router as channel_router
from app.api.messages import router as message_router
from app.api.websockets import router as ws_router


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"🚀 Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    logger.info(f"Connecting to database at {settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}")

    yield

    logger.info("🛑 Shutting down the Chat Application...")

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

@app.get("/health")
async def health_check():
    """
    This endpoint is used by load balancers and container orchestrators 
    to verify that the FastAPI server is alive.
    """
    logger.info("Health check endpoint pinged.")
    return {"status":"ok","project": settings.PROJECT_NAME }


