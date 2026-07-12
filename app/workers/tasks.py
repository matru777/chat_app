import time
import logging
from app.core.celery_app import celery_app
logger = logging.getLogger(__name__)
@celery_app.task(name="send_offline_email_notification")
def send_offline_email_notification(user_id: str, message_content: str):
    logger.info(f"Preparing email for {user_id}...")
    
    # Simulate high network latency (e.g., waiting for AWS to respond)
    time.sleep(3)
    
    logger.info(f"EMAIL SENT: '{message_content}'")
    return True