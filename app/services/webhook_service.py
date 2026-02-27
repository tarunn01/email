"""
Webhook Service

Processes webhook events from email providers.
Updates email status and records events.
"""

from datetime import datetime
from typing import Dict, Any, Optional
import json

from sqlalchemy.orm import Session

from app.models.email import Email, EmailEvent, EmailStatus, EmailEventType
from app.models.subscriber import (
    Subscriber,
    SubscriptionStatus,
    UnsubscribeRecord,
    UnsubscribeReason,
)
from app.models.campaign import Campaign


class WebhookService:
    """Service for processing email provider webhooks."""

    def __init__(self, db: Session):
        self.db = db

    async def process_sendgrid_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a single SendGrid webhook event.

        SendGrid event structure:
        {
            "email": "recipient@example.com",
            "event": "delivered",
            "sg_message_id": "abc123.xyz",
            "timestamp": 1234567890,
            ...
        }
        """
        event_type = event.get("event", "").lower()
        email_address = event.get("email")
        message_id = event.get("sg_message_id", "").split(".")[0]  # Remove suffix
        timestamp = event.get("timestamp", 0)

        # Find the email record
        email_record = self._find_email_by_provider_id(message_id)

        if not email_record:
            return {
                "status": "ignored",
                "reason": f"Email with provider_message_id {message_id} not found",
            }

        # Map SendGrid events to our event types
        event_mapping = {
            "delivered": EmailEventType.DELIVERED,
            "open": EmailEventType.OPENED,
            "click": EmailEventType.CLICKED,
            "bounce": EmailEventType.BOUNCED,
            "spamreport": EmailEventType.COMPLAINED,
            "unsubscribe": EmailEventType.UNSUBSCRIBED,
            "dropped": EmailEventType.DROPPED,
        }

        our_event_type = event_mapping.get(event_type)

        if not our_event_type:
            return {
                "status": "ignored",
                "reason": f"Unknown event type: {event_type}",
            }

        # Record the event
        email_event = EmailEvent(
            email_id=email_record.id,
            event_type=our_event_type,
            event_data=event,
            occurred_at=(
                datetime.fromtimestamp(timestamp) if timestamp else datetime.utcnow()
            ),
            raw_payload=event,
        )
        self.db.add(email_event)

        # Update email status based on event
        await self._update_email_status(email_record, our_event_type, event)

        # Handle suppression events (bounces, complaints, unsubscribes)
        if our_event_type in [
            EmailEventType.BOUNCED,
            EmailEventType.COMPLAINED,
            EmailEventType.UNSUBSCRIBED,
        ]:
            await self._handle_suppression(
                email_address, our_event_type, event, email_record
            )

        self.db.commit()

        return {
            "status": "processed",
            "event_type": our_event_type.value,
            "email_id": str(email_record.id),
        }

    async def process_ses_event(self, notification: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process an AWS SES webhook event via SNS.

        SNS notification structure:
        {
            "Type": "Notification",
            "Message": "{...SES event JSON...}",
            ...
        }
        """
        # Parse the SES event from the SNS message
        message = notification.get("Message", "{}")
        if isinstance(message, str):
            message = json.loads(message)

        event_type = message.get(
            "eventType", message.get("notificationType", "")
        ).lower()
        mail_info = message.get("mail", {})
        message_id = mail_info.get("messageId")

        # Get recipient email
        recipients = mail_info.get("destination", [])
        email_address = recipients[0] if recipients else None

        # Find the email record
        email_record = self._find_email_by_provider_id(message_id)

        if not email_record:
            return {
                "status": "ignored",
                "reason": f"Email with message_id {message_id} not found",
            }

        # Map SES events to our event types
        event_mapping = {
            "delivery": EmailEventType.DELIVERED,
            "bounce": EmailEventType.BOUNCED,
            "complaint": EmailEventType.COMPLAINED,
            "open": EmailEventType.OPENED,
            "click": EmailEventType.CLICKED,
        }

        our_event_type = event_mapping.get(event_type)

        if not our_event_type:
            return {
                "status": "ignored",
                "reason": f"Unknown event type: {event_type}",
            }

        # Record the event
        event_data = message.get(event_type, {})
        email_event = EmailEvent(
            email_id=email_record.id,
            event_type=our_event_type,
            event_data=event_data,
            occurred_at=datetime.utcnow(),
            raw_payload=notification,
        )
        self.db.add(email_event)

        # Update email status
        await self._update_email_status(email_record, our_event_type, event_data)

        # Handle suppression events
        if our_event_type in [EmailEventType.BOUNCED, EmailEventType.COMPLAINED]:
            await self._handle_suppression(
                email_address, our_event_type, event_data, email_record
            )

        self.db.commit()

        return {
            "status": "processed",
            "event_type": our_event_type.value,
            "email_id": str(email_record.id),
        }

    def _find_email_by_provider_id(self, provider_message_id: str) -> Optional[Email]:
        """Find an email record by the provider's message ID."""
        if not provider_message_id:
            return None

        return (
            self.db.query(Email)
            .filter(Email.provider_message_id == provider_message_id)
            .first()
        )

    async def _update_email_status(
        self,
        email: Email,
        event_type: EmailEventType,
        event_data: Dict[str, Any],
    ):
        """Update email status based on event."""
        status_mapping = {
            EmailEventType.DELIVERED: EmailStatus.DELIVERED,
            EmailEventType.BOUNCED: EmailStatus.BOUNCED,
            EmailEventType.DROPPED: EmailStatus.DROPPED,
        }

        new_status = status_mapping.get(event_type)

        if new_status:
            email.status = new_status

            if new_status == EmailStatus.DELIVERED:
                email.delivered_at = datetime.utcnow()

        # Update campaign stats if this is a campaign email
        if email.campaign_id:
            await self._update_campaign_stats(email.campaign_id, event_type)

    async def _update_campaign_stats(self, campaign_id, event_type: EmailEventType):
        """Update campaign statistics based on event."""
        campaign = self.db.query(Campaign).filter(Campaign.id == campaign_id).first()

        if not campaign:
            return

        # Increment the appropriate counter
        if event_type == EmailEventType.DELIVERED:
            campaign.delivered_count += 1
        elif event_type == EmailEventType.BOUNCED:
            campaign.bounced_count += 1
        elif event_type == EmailEventType.OPENED:
            campaign.opened_count += 1
        elif event_type == EmailEventType.CLICKED:
            campaign.clicked_count += 1
        elif event_type == EmailEventType.UNSUBSCRIBED:
            campaign.unsubscribed_count += 1

    async def _handle_suppression(
        self,
        email_address: str,
        event_type: EmailEventType,
        event_data: Dict[str, Any],
        email_record: Email,
    ):
        """
        Handle suppression events (bounces, complaints, unsubscribes).

        CRITICAL: This ensures we don't send to addresses that bounced,
        complained (spam), or unsubscribed. Ignoring this damages deliverability.
        """
        if not email_address:
            return

        email_address = email_address.lower()

        # Map event types to subscription status
        status_mapping = {
            EmailEventType.BOUNCED: SubscriptionStatus.BOUNCED,
            EmailEventType.COMPLAINED: SubscriptionStatus.COMPLAINED,
            EmailEventType.UNSUBSCRIBED: SubscriptionStatus.UNSUBSCRIBED,
        }

        reason_mapping = {
            EmailEventType.BOUNCED: UnsubscribeReason.BOUNCE,
            EmailEventType.COMPLAINED: UnsubscribeReason.COMPLAINT,
            EmailEventType.UNSUBSCRIBED: UnsubscribeReason.USER_REQUEST,
        }

        new_status = status_mapping.get(event_type)
        reason = reason_mapping.get(event_type)

        if not new_status:
            return

        # Find or create subscriber record
        subscriber = (
            self.db.query(Subscriber).filter(Subscriber.email == email_address).first()
        )

        if subscriber:
            subscriber.status = new_status
            subscriber.unsubscribed_at = datetime.utcnow()
        else:
            subscriber = Subscriber(
                email=email_address,
                status=new_status,
                unsubscribed_at=datetime.utcnow(),
            )
            self.db.add(subscriber)

        # Record the unsubscribe event for audit trail
        unsubscribe_record = UnsubscribeRecord(
            email=email_address,
            reason=reason,
            details=json.dumps(event_data),
            campaign_id=email_record.campaign_id,
            email_id=email_record.id,
        )
        self.db.add(unsubscribe_record)
