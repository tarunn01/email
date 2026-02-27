"""
Email Sending Service

This service handles the core business logic for sending emails:
- Validating email addresses
- Checking suppression lists
- Calling email providers
- Recording email history
- Handling errors gracefully

ARCHITECTURE PRINCIPLE:
Routes should be thin - they validate input and return responses.
Services contain the actual business logic.
This makes logic reusable (API, Celery tasks, CLI all use same service).
"""

from datetime import datetime
from typing import Optional, List, Tuple, Dict, Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.email import Email, EmailStatus
from app.models.subscriber import Subscriber, SubscriptionStatus
from app.schemas.email import EmailSendResponse, EmailStatus as EmailStatusSchema
from app.services.providers import get_email_provider
from app.core.config import settings


class EmailService:
    """
    Service for sending and managing emails.
    
    Usage:
        email_service = EmailService(db_session)
        result = await email_service.send_email(to_email="...", subject="...", ...)
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.provider = get_email_provider()
    
    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: Optional[str] = None,
        text_content: Optional[str] = None,
        from_email: Optional[str] = None,
        from_name: Optional[str] = None,
        reply_to: Optional[str] = None,
        tags: Optional[List[str]] = None,
        template_id: Optional[UUID] = None,
        campaign_id: Optional[UUID] = None,
    ) -> EmailSendResponse:
        """
        Send a single email.
        
        Steps:
        1. Check if recipient is suppressed (unsubscribed, bounced, etc.)
        2. Create email record in database
        3. Send via email provider
        4. Update record with result
        5. Return response
        """
        # Step 1: Check suppression list
        if self._is_suppressed(to_email):
            raise ValueError(
                f"Cannot send to {to_email}: recipient is suppressed "
                "(unsubscribed, bounced, or complained)"
            )
        
        # Use defaults if not provided
        from_email = from_email or settings.DEFAULT_FROM_EMAIL
        from_name = from_name or settings.DEFAULT_FROM_NAME
        
        # Step 2: Create email record (status = PENDING)
        email_record = Email(
            to_email=to_email,
            from_email=from_email,
            from_name=from_name,
            reply_to=reply_to,
            subject=subject,
            html_content=html_content,
            text_content=text_content,
            status=EmailStatus.PENDING,
            provider=settings.EMAIL_PROVIDER,
            tags=tags,
            template_id=template_id,
            campaign_id=campaign_id,
        )
        self.db.add(email_record)
        self.db.commit()
        self.db.refresh(email_record)
        
        # Step 3: Send via provider
        try:
            provider_response = await self.provider.send(
                to_email=to_email,
                from_email=from_email,
                from_name=from_name,
                reply_to=reply_to,
                subject=subject,
                html_content=html_content,
                text_content=text_content,
            )
            
            # Step 4: Update record with success
            email_record.status = EmailStatus.SENT
            email_record.sent_at = datetime.utcnow()
            email_record.provider_message_id = provider_response.get("message_id")
            self.db.commit()
            
            return EmailSendResponse(
                id=email_record.id,
                status=EmailStatus.SENT.value,
                message="Email sent successfully",
                provider_message_id=email_record.provider_message_id,
            )
            
        except Exception as e:
            # Step 4 (failure): Update record with failure
            email_record.status = EmailStatus.FAILED
            self.db.commit()
            
            # Re-raise to let the route handle it
            raise Exception(f"Provider error: {str(e)}")
    
    def _is_suppressed(self, email: str) -> bool:
        """
        Check if an email address is in the suppression list.
        
        Returns True if we should NOT send to this address.
        """
        subscriber = self.db.query(Subscriber).filter(
            Subscriber.email == email.lower()
        ).first()
        
        if not subscriber:
            # Not in suppression list, OK to send
            return False
        
        # Suppressed if not active
        return subscriber.status != SubscriptionStatus.ACTIVE
    
    def get_email_by_id(self, email_id: UUID) -> Optional[EmailStatusSchema]:
        """Get email details by ID."""
        email = self.db.query(Email).filter(Email.id == email_id).first()
        
        if not email:
            return None
        
        return EmailStatusSchema.model_validate(email)
    
    def list_emails(
        self,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[str] = None,
    ) -> Tuple[List[EmailStatusSchema], int]:
        """
        List emails with pagination and optional filtering.
        
        Returns:
            Tuple of (list of emails, total count)
        """
        query = self.db.query(Email)
        
        # Apply status filter if provided
        if status_filter:
            try:
                status_enum = EmailStatus(status_filter)
                query = query.filter(Email.status == status_enum)
            except ValueError:
                pass  # Invalid status, ignore filter
        
        # Get total count before pagination
        total = query.count()
        
        # Apply pagination and ordering
        emails = query.order_by(Email.created_at.desc()).offset(skip).limit(limit).all()
        
        return (
            [EmailStatusSchema.model_validate(e) for e in emails],
            total,
        )
