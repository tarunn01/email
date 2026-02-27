"""
Template API Schemas

Pydantic models for template management.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field


class TemplateCreate(BaseModel):
    """Request body for creating a template."""
    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Unique template name (slug-style recommended)",
        json_schema_extra={"example": "welcome_email"},
    )
    subject: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Email subject (supports {{ variables }})",
        json_schema_extra={"example": "Welcome, {{ first_name }}!"},
    )
    html_content: str = Field(
        ...,
        min_length=1,
        description="HTML content (Jinja2 syntax)",
    )
    text_content: Optional[str] = Field(
        None,
        description="Plain text version (recommended for deliverability)",
    )
    description: Optional[str] = Field(
        None,
        description="Internal description of what this template is for",
    )


class TemplateUpdate(BaseModel):
    """Request body for updating a template (all fields optional)."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    subject: Optional[str] = Field(None, min_length=1, max_length=500)
    html_content: Optional[str] = Field(None, min_length=1)
    text_content: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class TemplateResponse(BaseModel):
    """Template details returned from API."""
    id: UUID
    name: str
    subject: str
    html_content: str
    text_content: Optional[str]
    description: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]
    
    model_config = {"from_attributes": True}


class TemplateListResponse(BaseModel):
    """Paginated list of templates."""
    templates: List[TemplateResponse]
    total: int
    skip: int
    limit: int


class TemplatePreviewRequest(BaseModel):
    """Request to preview a rendered template."""
    context: Dict[str, Any] = Field(
        ...,
        description="Variables to substitute in the template",
        json_schema_extra={"example": {"first_name": "John", "company": "Acme Inc"}},
    )


class TemplatePreviewResponse(BaseModel):
    """Rendered template preview."""
    subject: str = Field(..., description="Rendered subject line")
    html_content: str = Field(..., description="Rendered HTML content")
    text_content: Optional[str] = Field(None, description="Rendered plain text")
