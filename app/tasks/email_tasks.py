"""
Email Celery Tasks

Background tasks for sending emails asynchronously.

TASK DESIGN PRINCIPLES:
1. Idempotent: Safe to retry (use unique IDs, check before sending)
2. Small: One email per task (easier to retry, better visibility)
3. Logged: Record everything for debugging
4. Graceful: Handle failures without losing emails
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID
import logging

from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from sqlalchemy.orm import Session

from app.tasks.celery_app import celery_app
from app.core.database import SessionLocal
from app.models.email import Email, EmailStatus
from app.models.campaign import Campaign, CampaignRecipient, CampaignStatus, RecipientStatus
from app.services.providers import get_email_provider
from app.core.config import settings

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,  # Gives access to self (for retries)
    max_retries=3,
    default_retry_delay=60,  # 1 minute
    autoretry_for=(Exception,),  # Auto-retry on any exception
    retry_backoff=True,  # Exponential backoff
    retry_backoff_max=600,  # Max 10 minutes between retries
    rate_limit=f"{settings.EMAIL_RATE_LIMIT}/s",  # Rate limit
)
def send_email_task(
    self,
    email_id: str,
) -> Dict[str, Any]:
    """
    Send a single email asynchronously.
    
    This task:
    1. Loads the email record from DB
    2. Sends via the configured provider
    3. Updates the record with the result
    
    Args:
        email_id: UUID of the email record to send
    
    Returns:
        Dict with send result
    """
    logger.info(f"Processing email task: {email_id}")
    
    # Get a database session
    db: Session = SessionLocal()
    
    try:
        # Load the email record
        email = db.query(Email).filter(Email.id == email_id).first()
        
        if not email:
            logger.error(f"Email {email_id} not found")
            return {"status": "error", "reason": "Email not found"}
        
        # Skip if already sent (idempotency)
        if email.status != EmailStatus.PENDING:
            logger.info(f"Email {email_id} already processed (status: {email.status})")
            return {"status": "skipped", "reason": f"Already {email.status.value}"}
        
        # Get the email provider
        provider = get_email_provider()
        
        # Send the email - use sync wrapper for async provider
        # In production, you might use celery with async support
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(
                provider.send(
                    to_email=email.to_email,
                    from_email=email.from_email,
                    from_name=email.from_name,
                    reply_to=email.reply_to,
                    subject=email.subject,
                    html_content=email.html_content,
                    text_content=email.text_content,
                )
            )
        finally:
            loop.close()
        
        # Update email record
        email.status = EmailStatus.SENT
        email.sent_at = datetime.utcnow()
        email.provider_message_id = result.get("message_id")
        db.commit()
        
        logger.info(f"Email {email_id} sent successfully: {result.get('message_id')}")
        
        return {
            "status": "sent",
            "email_id": str(email_id),
            "provider_message_id": result.get("message_id"),
        }
        
    except Exception as e:
        logger.error(f"Failed to send email {email_id}: {str(e)}")
        
        # Update email status on final failure
        if self.request.retries >= self.max_retries:
            email = db.query(Email).filter(Email.id == email_id).first()
            if email:
                email.status = EmailStatus.FAILED
                db.commit()
        
        # Re-raise to trigger retry
        raise
        
    finally:
        db.close()


@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def send_campaign_batch(
    self,
    campaign_id: str,
    recipient_ids: List[str],
) -> Dict[str, Any]:
    """
    Send a batch of campaign emails.
    
    Processes multiple recipients but spawns individual send tasks.
    This allows per-recipient retries and tracking.
    
    Args:
        campaign_id: UUID of the campaign
        recipient_ids: List of CampaignRecipient UUIDs to process
    """
    logger.info(f"Processing campaign batch: {campaign_id}, {len(recipient_ids)} recipients")
    
    db: Session = SessionLocal()
    
    try:
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        
        if not campaign:
            return {"status": "error", "reason": "Campaign not found"}
        
        # Check campaign status
        if campaign.status not in [CampaignStatus.SENDING]:
            return {"status": "skipped", "reason": f"Campaign status is {campaign.status.value}"}
        
        processed = 0
        failed = 0
        
        for recipient_id in recipient_ids:
            recipient = db.query(CampaignRecipient).filter(
                CampaignRecipient.id == recipient_id
            ).first()
            
            if not recipient or recipient.status != RecipientStatus.PENDING:
                continue
            
            # Queue individual send task
            try:
                # Create email record
                email = Email(
                    to_email=recipient.email,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    from_name=settings.DEFAULT_FROM_NAME,
                    subject=campaign.subject,
                    # HTML content would come from rendered template
                    html_content="<p>Campaign content</p>",  # TODO: Render template
                    status=EmailStatus.PENDING,
                    provider=settings.EMAIL_PROVIDER,
                    campaign_id=campaign.id,
                )
                db.add(email)
                db.flush()
                
                # Update recipient
                recipient.email_id = email.id
                recipient.status = RecipientStatus.QUEUED
                recipient.queued_at = datetime.utcnow()
                
                # Queue the send task
                send_email_task.delay(str(email.id))
                
                processed += 1
                
            except Exception as e:
                logger.error(f"Failed to queue recipient {recipient_id}: {str(e)}")
                recipient.status = RecipientStatus.FAILED
                recipient.error_message = str(e)
                failed += 1
        
        db.commit()
        
        # Update campaign sent count
        campaign.sent_count = db.query(CampaignRecipient).filter(
            CampaignRecipient.campaign_id == campaign_id,
            CampaignRecipient.status.in_([RecipientStatus.QUEUED, RecipientStatus.SENT])
        ).count()
        db.commit()
        
        return {
            "status": "processed",
            "campaign_id": campaign_id,
            "processed": processed,
            "failed": failed,
        }
        
    finally:
        db.close()


@celery_app.task
def process_scheduled_campaigns():
    """
    Periodic task to check for scheduled campaigns and start them.
    
    Should be run every minute via Celery Beat.
    """
    db: Session = SessionLocal()
    
    try:
        # Find campaigns that should start
        now = datetime.utcnow()
        campaigns = db.query(Campaign).filter(
            Campaign.status == CampaignStatus.SCHEDULED,
            Campaign.scheduled_at <= now,
        ).all()
        
        started = 0
        for campaign in campaigns:
            campaign.status = CampaignStatus.SENDING
            campaign.started_at = now
            
            # Queue batches of recipients
            # Process in batches of 100 for manageability
            batch_size = 100
            recipients = db.query(CampaignRecipient).filter(
                CampaignRecipient.campaign_id == campaign.id,
                CampaignRecipient.status == RecipientStatus.PENDING,
            ).all()
            
            for i in range(0, len(recipients), batch_size):
                batch = recipients[i:i + batch_size]
                recipient_ids = [str(r.id) for r in batch]
                send_campaign_batch.delay(str(campaign.id), recipient_ids)
            
            started += 1
        
        db.commit()
        
        return {"started_campaigns": started}
        
    finally:
        db.close()
