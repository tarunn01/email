"""
Campaign Database Models

Campaigns send one email to many recipients (bulk/marketing emails).

CAMPAIGN LIFECYCLE:
1. draft: Created but not started
2. scheduled: Will start at a specific time
3. sending: Currently sending emails
4. paused: Temporarily stopped
5. completed: All emails sent
6. cancelled: Stopped before completion

IMPORTANT CONSIDERATIONS:
- Track individual recipient status (not just campaign status)
- Support pausing/resuming mid-campaign
- Rate limiting to avoid hitting provider limits
- Exclude unsubscribed users automatically
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    ForeignKey,
    Enum as SQLEnum,
    Integer,
    JSON,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class CampaignStatus(str, Enum):
    """Campaign lifecycle states."""

    DRAFT = "draft"
    SCHEDULED = "scheduled"
    SENDING = "sending"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class RecipientStatus(str, Enum):
    """Status of an individual recipient in a campaign."""

    PENDING = "pending"  # Not yet sent
    QUEUED = "queued"  # In Celery queue
    SENT = "sent"  # Sent to provider
    DELIVERED = "delivered"  # Confirmed delivery
    BOUNCED = "bounced"  # Bounced
    FAILED = "failed"  # Failed to send
    SKIPPED = "skipped"  # Skipped (unsubscribed, invalid, etc.)


class Campaign(Base):
    """
    Email campaign (bulk send).

    A campaign sends one email template to many recipients.
    """

    __tablename__ = "campaigns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Campaign info
    name = Column(String(200), nullable=False)
    subject = Column(String(500), nullable=False)

    # Content source
    template_id = Column(UUID(as_uuid=True), ForeignKey("templates.id"))

    # Status tracking
    status = Column(
        SQLEnum(CampaignStatus),
        default=CampaignStatus.DRAFT,
        nullable=False,
        index=True,
    )

    # Scheduling
    scheduled_at = Column(DateTime)  # When to start sending
    started_at = Column(DateTime)  # When actually started
    completed_at = Column(DateTime)  # When finished

    # Statistics (denormalized for performance)
    # These are updated as emails are sent
    total_recipients = Column(Integer, default=0)
    sent_count = Column(Integer, default=0)
    delivered_count = Column(Integer, default=0)
    bounced_count = Column(Integer, default=0)
    opened_count = Column(Integer, default=0)
    clicked_count = Column(Integer, default=0)
    unsubscribed_count = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    template = relationship("Template")
    recipients = relationship(
        "CampaignRecipient",
        back_populates="campaign",
        lazy="dynamic",
    )
    emails = relationship("Email", back_populates="campaign", lazy="dynamic")

    __table_args__ = (Index("ix_campaigns_status_scheduled", "status", "scheduled_at"),)


class CampaignRecipient(Base):
    """
    Individual recipient in a campaign.

    WHY SEPARATE TABLE?
    - Track status per recipient (not all succeed/fail together)
    - Support resume after pause (know who already received)
    - Store personalization data per recipient
    - Analytics at recipient level
    """

    __tablename__ = "campaign_recipients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    campaign_id = Column(
        UUID(as_uuid=True),
        ForeignKey("campaigns.id"),
        nullable=False,
        index=True,
    )

    # Recipient info
    email = Column(String(255), nullable=False)

    # Personalization data (merged with template context)
    # {"first_name": "John", "subscription_plan": "Pro"}
    context_data = Column(JSON)

    # Tracking
    status = Column(
        SQLEnum(RecipientStatus),
        default=RecipientStatus.PENDING,
        nullable=False,
        index=True,
    )

    # Link to the actual email sent
    email_id = Column(UUID(as_uuid=True), ForeignKey("emails.id"))

    # Timestamps
    queued_at = Column(DateTime)
    sent_at = Column(DateTime)

    # Error info if failed
    error_message = Column(Text)

    # Relationships
    campaign = relationship("Campaign", back_populates="recipients")

    __table_args__ = (
        Index("ix_campaign_recipients_campaign_status", "campaign_id", "status"),
        Index("ix_campaign_recipients_email", "email"),
    )
