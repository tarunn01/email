"""
Email API Schemas

Pydantic models for validating email API requests and responses.

WHY PYDANTIC?
- Automatic validation (email format, required fields, etc.)
- Type hints work with FastAPI for auto-documentation
- Clear error messages when validation fails
- Serialization to/from JSON automatically
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class EmailSendRequest(BaseModel):
    """
    Request body for sending an email.
    
    Example:
    {
        "to_email": "user@example.com",
        "subject": "Welcome!",
        "html_content": "<h1>Hello!</h1>"
    }
    """
    to_email: EmailStr = Field(
        ...,  # ... means required
        description="Recipient email address",
        json_schema_extra={"example": "user@example.com"},
    )
    subject: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Email subject line",
        json_schema_extra={"example": "Welcome to our service!"},
    )
    html_content: Optional[str] = Field(
        None,
        description="HTML body of the email",
    )
    text_content: Optional[str] = Field(
        None,
        description="Plain text body (fallback)",
    )
    from_email: Optional[EmailStr] = Field(
        None,
        description="Sender email (defaults to system default)",
    )
    from_name: Optional[str] = Field(
        None,
        max_length=255,
        description="Sender display name",
    )
    reply_to: Optional[EmailStr] = Field(
        None,
        description="Reply-to address",
    )
    template_id: Optional[UUID] = Field(
        None,
        description="Use a template instead of html_content",
    )
    template_context: Optional[Dict[str, Any]] = Field(
        None,
        description="Variables to render in template",
    )
    tags: Optional[List[str]] = Field(
        None,
        description="Tags for categorization",
        json_schema_extra={"example": ["onboarding", "welcome"]},
    )
    
    @field_validator("html_content", "text_content", mode="before")
    @classmethod
    def at_least_one_content(cls, v, info):
        """Ensure at least one content type is provided."""
        # This validator runs for each field, actual check is in model_validator
        return v
    
    def model_post_init(self, __context):
        """Validate that either html_content, text_content, or template_id is provided."""
        if not self.html_content and not self.text_content and not self.template_id:
            raise ValueError(
                "Must provide at least one of: html_content, text_content, or template_id"
            )


class EmailSendResponse(BaseModel):
    """Response after sending/queuing an email."""
    id: UUID = Field(..., description="Unique email ID for tracking")
    status: str = Field(..., description="Current status (pending, sent, etc.)")
    message: str = Field(..., description="Human-readable status message")
    provider_message_id: Optional[str] = Field(
        None,
        description="ID from the email provider",
    )
    
    model_config = {"from_attributes": True}


class EmailStatus(BaseModel):
    """Detailed status of an email."""
    id: UUID
    to_email: str
    from_email: str
    subject: str
    status: str
    provider: Optional[str]
    provider_message_id: Optional[str]
    created_at: datetime
    sent_at: Optional[datetime]
    delivered_at: Optional[datetime]
    tags: Optional[List[str]]
    
    model_config = {"from_attributes": True}


class EmailListResponse(BaseModel):
    """Paginated list of emails."""
    emails: List[EmailStatus]
    total: int = Field(..., description="Total number of emails matching filters")
    skip: int = Field(..., description="Number of records skipped")
    limit: int = Field(..., description="Max records per page")
