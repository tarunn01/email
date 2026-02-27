"""
Campaign Service

Handles campaign creation, management, and bulk sending.
"""

from datetime import datetime
from typing import Optional, List, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.campaign import Campaign, CampaignRecipient, CampaignStatus, RecipientStatus
from app.models.subscriber import Subscriber, SubscriptionStatus
from app.schemas.campaign import CampaignResponse, CampaignStats, RecipientInput


class CampaignService:
    """Service for managing email campaigns."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_campaign(
        self,
        name: str,
        subject: str,
        template_id: UUID,
        recipient_list: List[RecipientInput],
        scheduled_at: Optional[datetime] = None,
    ) -> CampaignResponse:
        """
        Create a new email campaign.
        
        Creates the campaign and adds all recipients.
        Does NOT start sending - use start_campaign() for that.
        """
        # Create the campaign
        campaign = Campaign(
            name=name,
            subject=subject,
            template_id=template_id,
            status=CampaignStatus.DRAFT,
            scheduled_at=scheduled_at,
            total_recipients=len(recipient_list),
        )
        
        self.db.add(campaign)
        self.db.flush()  # Get the campaign ID without committing
        
        # Add recipients (filtering out suppressed addresses)
        added_count = 0
        skipped_count = 0
        
        for recipient in recipient_list:
            # Check if address is suppressed
            if self._is_suppressed(recipient.email):
                skipped_count += 1
                continue
            
            campaign_recipient = CampaignRecipient(
                campaign_id=campaign.id,
                email=recipient.email.lower(),
                context_data=recipient.context_data,
                status=RecipientStatus.PENDING,
            )
            self.db.add(campaign_recipient)
            added_count += 1
        
        # Update total to reflect actual sendable recipients
        campaign.total_recipients = added_count
        
        self.db.commit()
        self.db.refresh(campaign)
        
        return CampaignResponse.model_validate(campaign)
    
    def _is_suppressed(self, email: str) -> bool:
        """Check if email is in suppression list."""
        subscriber = self.db.query(Subscriber).filter(
            Subscriber.email == email.lower()
        ).first()
        
        if not subscriber:
            return False
        
        return subscriber.status != SubscriptionStatus.ACTIVE
    
    def get_campaign_by_id(self, campaign_id: UUID) -> Optional[CampaignResponse]:
        """Get a campaign by ID."""
        campaign = self.db.query(Campaign).filter(Campaign.id == campaign_id).first()
        return CampaignResponse.model_validate(campaign) if campaign else None
    
    def list_campaigns(
        self,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[str] = None,
    ) -> Tuple[List[CampaignResponse], int]:
        """List campaigns with pagination."""
        query = self.db.query(Campaign)
        
        if status_filter:
            try:
                status_enum = CampaignStatus(status_filter)
                query = query.filter(Campaign.status == status_enum)
            except ValueError:
                pass
        
        total = query.count()
        campaigns = query.order_by(Campaign.created_at.desc()).offset(skip).limit(limit).all()
        
        return (
            [CampaignResponse.model_validate(c) for c in campaigns],
            total,
        )
    
    def get_campaign_stats(self, campaign_id: UUID) -> Optional[CampaignStats]:
        """Get detailed statistics for a campaign."""
        campaign = self.db.query(Campaign).filter(Campaign.id == campaign_id).first()
        
        if not campaign:
            return None
        
        # Calculate rates (avoid division by zero)
        def safe_rate(numerator: int, denominator: int) -> float:
            return round((numerator / denominator * 100) if denominator > 0 else 0, 2)
        
        return CampaignStats(
            id=campaign.id,
            name=campaign.name,
            status=campaign.status.value,
            total_recipients=campaign.total_recipients,
            sent_count=campaign.sent_count,
            delivered_count=campaign.delivered_count,
            bounced_count=campaign.bounced_count,
            opened_count=campaign.opened_count,
            clicked_count=campaign.clicked_count,
            unsubscribed_count=campaign.unsubscribed_count,
            delivery_rate=safe_rate(campaign.delivered_count, campaign.sent_count),
            open_rate=safe_rate(campaign.opened_count, campaign.delivered_count),
            click_rate=safe_rate(campaign.clicked_count, campaign.opened_count),
            bounce_rate=safe_rate(campaign.bounced_count, campaign.sent_count),
            unsubscribe_rate=safe_rate(campaign.unsubscribed_count, campaign.delivered_count),
        )
    
    def start_campaign(self, campaign_id: UUID) -> Optional[CampaignResponse]:
        """
        Start sending a campaign.
        
        This queues all recipients for sending via Celery.
        """
        campaign = self.db.query(Campaign).filter(Campaign.id == campaign_id).first()
        
        if not campaign:
            return None
        
        if campaign.status not in [CampaignStatus.DRAFT, CampaignStatus.SCHEDULED]:
            raise ValueError(
                f"Cannot start campaign in '{campaign.status.value}' status. "
                f"Only 'draft' or 'scheduled' campaigns can be started."
            )
        
        campaign.status = CampaignStatus.SENDING
        campaign.started_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(campaign)
        
        # TODO: Queue sending tasks in Celery (Phase 3)
        # For now, this just changes the status
        
        return CampaignResponse.model_validate(campaign)
    
    def pause_campaign(self, campaign_id: UUID) -> Optional[CampaignResponse]:
        """Pause a running campaign."""
        campaign = self.db.query(Campaign).filter(Campaign.id == campaign_id).first()
        
        if not campaign:
            return None
        
        if campaign.status != CampaignStatus.SENDING:
            raise ValueError("Can only pause campaigns that are currently sending")
        
        campaign.status = CampaignStatus.PAUSED
        self.db.commit()
        self.db.refresh(campaign)
        
        return CampaignResponse.model_validate(campaign)
    
    def delete_campaign(self, campaign_id: UUID) -> bool:
        """Delete a campaign (draft only)."""
        campaign = self.db.query(Campaign).filter(Campaign.id == campaign_id).first()
        
        if not campaign:
            return False
        
        if campaign.status != CampaignStatus.DRAFT:
            raise ValueError(
                "Can only delete campaigns in 'draft' status. "
                "Started campaigns are kept for audit trail."
            )
        
        # Delete recipients first (cascade)
        self.db.query(CampaignRecipient).filter(
            CampaignRecipient.campaign_id == campaign_id
        ).delete()
        
        self.db.delete(campaign)
        self.db.commit()
        
        return True
