"""
Email Campaign (Bulk Email) Endpoints

Campaigns are for sending the same email to many recipients.
Examples: newsletters, product announcements, promotions.

KEY DIFFERENCES FROM TRANSACTIONAL:
- Transactional: One email, triggered by user action, sent immediately
- Campaign: One email, many recipients, often scheduled

LEGAL REQUIREMENTS (CAN-SPAM, GDPR):
1. Must have unsubscribe link in every email
2. Must honor unsubscribes within 10 days (CAN-SPAM)
3. Must identify as advertisement if applicable
4. Must include physical mailing address
5. No misleading subject lines or "from" addresses
"""

from typing import Optional, List
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_api_key
from app.schemas.campaign import (
    CampaignCreate,
    CampaignUpdate,
    CampaignResponse,
    CampaignListResponse,
    CampaignStats,
)
from app.services.campaign_service import CampaignService

router = APIRouter()


@router.post(
    "/",
    response_model=CampaignResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_campaign(
    request: CampaignCreate,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Create a new email campaign.

    A campaign is created in 'draft' status.
    You must explicitly start it with POST /campaigns/{id}/start.
    """
    campaign_service = CampaignService(db)

    try:
        campaign = campaign_service.create_campaign(
            name=request.name,
            subject=request.subject,
            template_id=request.template_id,
            recipient_list=request.recipient_list,
            scheduled_at=request.scheduled_at,
        )
        return campaign
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(
    "/",
    response_model=CampaignListResponse,
)
async def list_campaigns(
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status_filter: Optional[str] = Query(None),
):
    """List all campaigns with pagination."""
    campaign_service = CampaignService(db)
    campaigns, total = campaign_service.list_campaigns(
        skip=skip,
        limit=limit,
        status_filter=status_filter,
    )

    return CampaignListResponse(
        campaigns=campaigns,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{campaign_id}",
    response_model=CampaignResponse,
)
async def get_campaign(
    campaign_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """Get a specific campaign by ID."""
    campaign_service = CampaignService(db)
    campaign = campaign_service.get_campaign_by_id(campaign_id)

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign with ID {campaign_id} not found",
        )

    return campaign


@router.get(
    "/{campaign_id}/stats",
    response_model=CampaignStats,
)
async def get_campaign_stats(
    campaign_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Get detailed statistics for a campaign.

    Returns:
    - Total recipients
    - Sent count
    - Delivered count
    - Open rate
    - Click rate
    - Bounce rate
    - Unsubscribe rate
    """
    campaign_service = CampaignService(db)
    stats = campaign_service.get_campaign_stats(campaign_id)

    if not stats:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign with ID {campaign_id} not found",
        )

    return stats


@router.post(
    "/{campaign_id}/start",
    response_model=CampaignResponse,
)
async def start_campaign(
    campaign_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Start sending a campaign.

    This queues all recipient emails for sending.
    Campaign status changes from 'draft' to 'sending'.

    CANNOT BE UNDONE once started!
    """
    campaign_service = CampaignService(db)

    try:
        campaign = campaign_service.start_campaign(campaign_id)
        if not campaign:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Campaign with ID {campaign_id} not found",
            )
        return campaign
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/{campaign_id}/pause",
    response_model=CampaignResponse,
)
async def pause_campaign(
    campaign_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Pause a running campaign.

    Emails already queued will still be sent.
    New emails won't be queued until resumed.
    """
    campaign_service = CampaignService(db)
    campaign = campaign_service.pause_campaign(campaign_id)

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign with ID {campaign_id} not found",
        )

    return campaign


@router.delete(
    "/{campaign_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_campaign(
    campaign_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Delete a campaign.

    Only draft campaigns can be deleted.
    Started campaigns are kept for audit trail.
    """
    campaign_service = CampaignService(db)

    try:
        deleted = campaign_service.delete_campaign(campaign_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Campaign with ID {campaign_id} not found",
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
