"""
Email Database Models

These models track every email sent through the system.

WHY TRACK EMAILS?
1. Debugging: "Did that email actually send?"
2. Analytics: Open rates, click rates, delivery rates
3. Compliance: Audit trail for legal requirements
4. Retry logic: Know which emails need resending
5. Deduplication: Prevent sending the same email twice
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Column, String, Text, DateTime, ForeignKey, Enum as SQLEnum, JSON, Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class EmailStatus(str, Enum):
    """
    Possible states of an email.
    
    Lifecycle: pending -> sent -> delivered
                      \-> bounced
                      \-> failed
    """
    PENDING = "pending"      # Queued, not yet sent to provider
    SENT = "sent"            # Sent to provider, awaiting confirmation
    DELIVERED = "delivered"  # Provider confirmed delivery
    BOUNCED = "bounced"      # Email bounced (hard or soft)
    FAILED = "failed"        # Failed to send (provider error, etc.)
    DROPPED = "dropped"      # Not sent (unsubscribed, suppressed, etc.)


class Email(Base):
    """
    Record of a sent email.
    
    Every email you send creates one row here.
    Updated as webhook events come in.
    """
    __tablename__ = "emails"
    
    # Primary key - UUID is better than auto-increment for distributed systems
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Email content
    to_email = Column(String(255), nullable=False, index=True)
    from_email = Column(String(255), nullable=False)
    from_name = Column(String(255))
    reply_to = Column(String(255))
    subject = Column(String(500), nullable=False)
    html_content = Column(Text)
    text_content = Column(Text)
    
    # Tracking
    status = Column(
        SQLEnum(EmailStatus),
        default=EmailStatus.PENDING,
        nullable=False,
        index=True,
    )
    
    # Provider info (for debugging and correlation)
    provider = Column(String(50))  # "sendgrid" or "ses"
    provider_message_id = Column(String(255), index=True)  # ID from provider
    
    # Metadata
    tags = Column(JSON)  # Custom tags for categorization ["onboarding", "welcome"]
    template_id = Column(UUID(as_uuid=True), ForeignKey("templates.id"))
    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id"))
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    sent_at = Column(DateTime)  # When actually sent to provider
    delivered_at = Column(DateTime)  # When provider confirmed delivery
    
    # Relationships
    events = relationship("EmailEvent", back_populates="email", lazy="dynamic")
    template = relationship("Template", back_populates="emails")
    campaign = relationship("Campaign", back_populates="emails")
    
    # Indexes for common queries
    __table_args__ = (
        Index("ix_emails_created_at", "created_at"),
        Index("ix_emails_campaign_status", "campaign_id", "status"),
    )


class EmailEventType(str, Enum):
    """Types of events that can happen to an email."""
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    CLICKED = "clicked"
    BOUNCED = "bounced"
    COMPLAINED = "complained"  # Marked as spam
    UNSUBSCRIBED = "unsubscribed"
    DROPPED = "dropped"


class EmailEvent(Base):
    """
    Individual events that happen to an email.
    
    One email can have many events:
    - sent (1)
    - delivered (1)
    - opened (many - each open is tracked)
    - clicked (many - each click is tracked)
    
    WHY SEPARATE TABLE?
    The Email table stores the current state.
    This table stores the full history.
    """
    __tablename__ = "email_events"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email_id = Column(
        UUID(as_uuid=True),
        ForeignKey("emails.id"),
        nullable=False,
        index=True,
    )
    
    event_type = Column(SQLEnum(EmailEventType), nullable=False)
    
    # Event details (varies by event type)
    # For clicks: {"url": "https://...", "user_agent": "..."}
    # For bounces: {"bounce_type": "hard", "reason": "..."}
    event_data = Column(JSON)
    
    # When the event occurred (according to the provider)
    occurred_at = Column(DateTime, nullable=False)
    
    # When we received the webhook
    received_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Raw webhook payload (for debugging)
    raw_payload = Column(JSON)
    
    # Relationships
    email = relationship("Email", back_populates="events")
    
    __table_args__ = (
        Index("ix_email_events_type_occurred", "event_type", "occurred_at"),
    )
