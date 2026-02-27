# Database Models Package
# Each file defines SQLAlchemy ORM models for a specific domain

from app.models.email import Email, EmailEvent
from app.models.template import Template
from app.models.campaign import Campaign, CampaignRecipient
from app.models.subscriber import Subscriber, UnsubscribeRecord

# Export all models for easy importing
__all__ = [
    "Email",
    "EmailEvent", 
    "Template",
    "Campaign",
    "CampaignRecipient",
    "Subscriber",
    "UnsubscribeRecord",
]
