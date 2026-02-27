"""
Campaign API Schemas

Pydantic models for campaign management.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RecipientInput(BaseModel):
    """A single recipient in a campaign."""
    email: EmailStr
    context_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Personalization data for this recipient",
        json_schema_extra={"example": {"first_name": "John"}},
    )


class CampaignCreate(BaseModel):
    """Request body for creating a campaign."""
    name: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Campaign name (for internal reference)",
        json_schema_extra={"example": "February Newsletter"},
    )
    subject: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Email subject line",
    )
    template_id: UUID = Field(
        ...,
        description="Template to use for this campaign",
    )
    recipient_list: List[RecipientInput] = Field(
        ...,
        min_length=1,
        description="List of recipients",
    )
    scheduled_at: Optional[datetime] = Field(
        None,
        description="When to start sending (null = manual start)",
    )


class CampaignUpdate(BaseModel):
    """Request body for updating a campaign (draft only)."""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    subject: Optional[str] = Field(None, min_length=1, max_length=500)
    scheduled_at: Optional[datetime] = None


class CampaignResponse(BaseModel):
    """Campaign details returned from API."""
    id: UUID
    name: str
    subject: str
    status: str
    template_id: Optional[UUID]
    scheduled_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    total_recipients: int
    sent_count: int
    delivered_count: int
    bounced_count: int
    opened_count: int
    clicked_count: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    model_config = {"from_attributes": True}


class CampaignListResponse(BaseModel):
    """Paginated list of campaigns."""
    campaigns: List[CampaignResponse]
    total: int
    skip: int
    limit: int


class CampaignStats(BaseModel):
    """Detailed campaign statistics."""
    id: UUID
    name: str
    status: str
    
    # Counts
    total_recipients: int
    sent_count: int
    delivered_count: int
    bounced_count: int
    opened_count: int
    clicked_count: int
    unsubscribed_count: int
    
    # Rates (calculated)
    delivery_rate: float = Field(..., description="Percentage delivered of sent")
    open_rate: float = Field(..., description="Percentage opened of delivered")
    click_rate: float = Field(..., description="Percentage clicked of opened")
    bounce_rate: float = Field(..., description="Percentage bounced of sent")
    unsubscribe_rate: float = Field(..., description="Percentage unsubscribed")
