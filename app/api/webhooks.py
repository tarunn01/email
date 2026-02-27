"""
Webhook Endpoints for Email Provider Events

Email providers (SES, SendGrid) send webhooks to notify you about:
- Bounces: Email couldn't be delivered
- Complaints: Recipient marked as spam
- Opens: Recipient opened the email (if tracking enabled)
- Clicks: Recipient clicked a link
- Unsubscribes: Recipient clicked unsubscribe

WHY WEBHOOKS MATTER:
1. Reputation: Too many bounces/complaints = you get blocked
2. Legal: Must honor unsubscribes (CAN-SPAM, GDPR)
3. Analytics: Know what's working
4. Hygiene: Remove bad addresses from your lists

SECURITY CRITICAL:
Always verify webhook signatures! Without verification,
attackers could send fake events to manipulate your data.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.services.webhook_service import WebhookService

router = APIRouter()


@router.post("/sendgrid")
async def handle_sendgrid_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Handle webhook events from SendGrid.

    SendGrid sends events as a JSON array.
    Each event has an 'event' field indicating the type.

    Event types we care about:
    - delivered: Email accepted by recipient's server
    - bounce: Hard bounce (bad address) or soft bounce (temp issue)
    - dropped: SendGrid won't send (previous bounce, unsubscribe, etc.)
    - spamreport: Recipient marked as spam
    - unsubscribe: Clicked unsubscribe link (if using SendGrid's)
    - open: Opened the email
    - click: Clicked a link
    """
    # Get raw body for signature verification
    body = await request.body()

    # Verify signature (SendGrid uses X-Twilio-Email-Event-Webhook-Signature)
    # TODO: Implement SendGrid signature verification
    # For now, we'll process events but add verification in production

    try:
        events = await request.json()
        webhook_service = WebhookService(db)

        # Process each event
        results = []
        for event in events:
            result = await webhook_service.process_sendgrid_event(event)
            results.append(result)

        return {"processed": len(results), "results": results}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process webhook: {str(e)}",
        )


@router.post("/ses")
async def handle_ses_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Handle webhook events from AWS SES via SNS.

    SES sends events through SNS (Simple Notification Service).
    First, you'll receive a SubscriptionConfirmation message.
    After confirming, you'll receive Notification messages.

    Event types:
    - Bounce: Hard or soft bounce
    - Complaint: Spam report
    - Delivery: Successfully delivered
    - Open: Email opened (requires configuration)
    - Click: Link clicked (requires configuration)
    """
    try:
        body = await request.json()
        webhook_service = WebhookService(db)

        # Handle SNS subscription confirmation
        if body.get("Type") == "SubscriptionConfirmation":
            # You need to visit the SubscribeURL to confirm
            subscribe_url = body.get("SubscribeURL")
            return {
                "message": "Subscription confirmation required",
                "subscribe_url": subscribe_url,
                "action": "Visit this URL to confirm the subscription",
            }

        # Handle actual notification
        if body.get("Type") == "Notification":
            result = await webhook_service.process_ses_event(body)
            return result

        return {"message": "Unknown message type", "type": body.get("Type")}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process webhook: {str(e)}",
        )


@router.get("/test")
async def test_webhook():
    """
    Test endpoint to verify webhook URL is accessible.

    Email providers often check if your webhook URL responds
    before allowing you to register it.
    """
    return {
        "status": "ok",
        "message": "Webhook endpoint is accessible",
        "supported_providers": ["sendgrid", "ses"],
    }
