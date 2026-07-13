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

@celery_app.task(name="notify_mentioned_users")
def notify_mentioned_users(author_id: str, mentioned_user_ids: list[str], message_content: str):
    logger.info(f"Preparing to send Mobile Push Notifications to {len(mentioned_user_ids)} users...")
    
    for uid in mentioned_user_ids:
        logger.info(f"   -> Buzzing phone for user {uid}...")
        # Simulating the latency of pinging Apple/Google Push Notification API
        time.sleep(1) 
        
    logger.info("ALL MENTIONS DELIVERED SUCCESSFULLY")
    return True
