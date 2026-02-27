"""
Subscriber and Unsubscribe Database Models

These models manage who can receive emails and who has opted out.

LEGAL REQUIREMENTS (CAN-SPAM, GDPR):
- Must track unsubscribes and NEVER send to unsubscribed users
- Must provide working unsubscribe mechanism in every email
- Must honor unsubscribe requests within 10 days (CAN-SPAM)
- GDPR: Must have consent before sending marketing emails in EU

TYPES OF UNSUBSCRIBES:
1. Global: Don't want ANY emails
2. List-specific: Unsubbed from one campaign but not others
3. Category-specific: No marketing, but keep transactional
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Column, String, Text, DateTime, Boolean, Enum as SQLEnum, Index,
)
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class SubscriptionStatus(str, Enum):
    """Subscription status for a subscriber."""
    ACTIVE = "active"          # Can receive emails
    UNSUBSCRIBED = "unsubscribed"  # Global unsubscribe
    BOUNCED = "bounced"        # Hard bounce - don't send
    COMPLAINED = "complained"  # Marked as spam - NEVER send again


class Subscriber(Base):
    """
    A person who can receive emails.
    
    This is your master suppression list. Before sending ANY email,
    check if the recipient is in this list and their status allows sending.
    
    CRITICAL: Never send to status != ACTIVE
    """
    __tablename__ = "subscribers"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Email is the unique identifier
    email = Column(String(255), unique=True, nullable=False, index=True)
    
    # Subscription status
    status = Column(
        SQLEnum(SubscriptionStatus),
        default=SubscriptionStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    
    # Preferences (for category-based unsubscribes)
    # {"marketing": false, "transactional": true, "newsletter": false}
    # If null, use global status
    preferences = Column(Text)  # JSON stored as text
    
    # Source tracking (where did they sign up?)
    source = Column(String(100))  # "website", "api", "import", etc.
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # When they unsubscribed (if applicable)
    unsubscribed_at = Column(DateTime)
    
    __table_args__ = (
        Index("ix_subscribers_status_email", "status", "email"),
    )


class UnsubscribeReason(str, Enum):
    """Why someone unsubscribed (for analytics)."""
    USER_REQUEST = "user_request"      # Clicked unsubscribe link
    BOUNCE = "bounce"                  # Hard bounce
    COMPLAINT = "complaint"            # Marked as spam
    ADMIN = "admin"                    # Manually removed by admin
    IMPORT = "import"                  # Imported as unsubscribed
    API = "api"                        # Via API call


class UnsubscribeRecord(Base):
    """
    Audit log of unsubscribe events.
    
    WHY KEEP THIS LOG?
    1. Compliance: Prove you honored unsubscribe requests
    2. Analytics: Understand why people unsubscribe
    3. Debugging: Track down "I never signed up" complaints
    4. Re-subscription: Know what they unsubbed from if they come back
    """
    __tablename__ = "unsubscribe_records"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    email = Column(String(255), nullable=False, index=True)
    
    # What triggered the unsubscribe
    reason = Column(SQLEnum(UnsubscribeReason), nullable=False)
    
    # Additional context
    # For bounces: {"bounce_type": "hard", "smtp_code": "550"}
    # For complaints: {"feedback_type": "abuse"}
    # For user requests: {"campaign_id": "...", "ip_address": "..."}
    details = Column(Text)  # JSON stored as text
    
    # Which campaign triggered this (if applicable)
    campaign_id = Column(UUID(as_uuid=True))
    email_id = Column(UUID(as_uuid=True))
    
    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        Index("ix_unsubscribe_records_email_created", "email", "created_at"),
    )
