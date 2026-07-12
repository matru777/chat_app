from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "chat_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.autodiscover_tasks(["app.workers"])