"""
Email Sending API Endpoints

This is the core of your email service - the endpoints for sending emails.

ENDPOINT STRUCTURE:
- POST /email/send         - Send a single transactional email (sync)
- POST /email/send-async   - Queue an email for async sending (Phase 3)
- GET  /email/{id}         - Get email status by ID
- GET  /email/             - List sent emails (with pagination)
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_api_key
from app.schemas.email import (
    EmailSendRequest,
    EmailSendResponse,
    EmailStatus,
    EmailListResponse,
)
from app.services.email_service import EmailService

router = APIRouter()


@router.post(
    "/send",
    response_model=EmailSendResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_email(
    request: EmailSendRequest,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),  # Require API key
):
    """
    Send a single transactional email.
    
    This endpoint:
    1. Validates the request
    2. Stores the email record in DB
    3. Sends via your email provider (SES/SendGrid)
    4. Returns the email ID for tracking
    
    NOTE: In Phase 3, you'll want to use /send-async instead
    to avoid blocking on the email provider response.
    """
    email_service = EmailService(db)
    
    try:
        result = await email_service.send_email(
            to_email=request.to_email,
            subject=request.subject,
            html_content=request.html_content,
            text_content=request.text_content,
            from_email=request.from_email,
            from_name=request.from_name,
            reply_to=request.reply_to,
            tags=request.tags,
        )
        return result
    except ValueError as e:
        # Validation errors (bad email format, etc.)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        # Provider errors, network issues, etc.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send email: {str(e)}",
        )


@router.post(
    "/send-async",
    response_model=EmailSendResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_email_async(
    request: EmailSendRequest,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Queue an email for asynchronous sending.
    
    This endpoint returns immediately after queuing.
    The email is sent in the background by Celery workers.
    
    WHY ASYNC?
    - API responds in ~10ms instead of ~500ms
    - Automatic retries if provider fails
    - Better handling of rate limits
    - More reliable under load
    
    This will be implemented in Phase 3.
    """
    # TODO: Implement in Phase 3 with Celery
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Async sending will be implemented in Phase 3. Use /send for now.",
    )


@router.get(
    "/{email_id}",
    response_model=EmailStatus,
)
async def get_email_status(
    email_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Get the status of a sent email.
    
    Returns:
    - pending: Queued but not yet sent
    - sent: Successfully sent to provider
    - delivered: Provider confirmed delivery
    - bounced: Email bounced (hard or soft)
    - failed: Failed to send
    """
    email_service = EmailService(db)
    email_record = email_service.get_email_by_id(email_id)
    
    if not email_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Email with ID {email_id} not found",
        )
    
    return email_record


@router.get(
    "/",
    response_model=EmailListResponse,
)
async def list_emails(
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(50, ge=1, le=100, description="Max records to return"),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
):
    """
    List sent emails with pagination.
    
    Useful for:
    - Debugging delivery issues
    - Building admin dashboards
    - Auditing email history
    """
    email_service = EmailService(db)
    emails, total = email_service.list_emails(
        skip=skip,
        limit=limit,
        status_filter=status_filter,
    )
    
    return EmailListResponse(
        emails=emails,
        total=total,
        skip=skip,
        limit=limit,
    )
