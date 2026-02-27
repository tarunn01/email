"""
Email Template Management Endpoints

Templates allow you to:
- Reuse email layouts across many sends
- Let non-developers edit email content
- A/B test different versions
- Keep email content out of your application code

ENDPOINT STRUCTURE:
- POST   /templates/          - Create a new template
- GET    /templates/          - List all templates
- GET    /templates/{id}      - Get a specific template
- PUT    /templates/{id}      - Update a template
- DELETE /templates/{id}      - Delete a template
- POST   /templates/{id}/preview - Render template with sample data
"""

from typing import Optional, Dict, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_api_key
from app.schemas.template import (
    TemplateCreate,
    TemplateUpdate,
    TemplateResponse,
    TemplateListResponse,
    TemplatePreviewRequest,
    TemplatePreviewResponse,
)
from app.services.template_service import TemplateService

router = APIRouter()


@router.post(
    "/",
    response_model=TemplateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_template(
    request: TemplateCreate,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Create a new email template.

    Templates use Jinja2 syntax for variables:
    - {{ variable_name }} - Insert a variable
    - {% if condition %}...{% endif %} - Conditionals
    - {% for item in items %}...{% endfor %} - Loops
    """
    template_service = TemplateService(db)

    try:
        template = template_service.create_template(
            name=request.name,
            subject=request.subject,
            html_content=request.html_content,
            text_content=request.text_content,
            description=request.description,
        )
        return template
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(
    "/",
    response_model=TemplateListResponse,
)
async def list_templates(
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    """List all email templates with pagination."""
    template_service = TemplateService(db)
    templates, total = template_service.list_templates(skip=skip, limit=limit)

    return TemplateListResponse(
        templates=templates,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{template_id}",
    response_model=TemplateResponse,
)
async def get_template(
    template_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """Get a specific template by ID."""
    template_service = TemplateService(db)
    template = template_service.get_template_by_id(template_id)

    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template with ID {template_id} not found",
        )

    return template


@router.put(
    "/{template_id}",
    response_model=TemplateResponse,
)
async def update_template(
    template_id: UUID,
    request: TemplateUpdate,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """Update an existing template."""
    template_service = TemplateService(db)

    try:
        template = template_service.update_template(
            template_id=template_id,
            **request.model_dump(exclude_unset=True),
        )
        if not template:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Template with ID {template_id} not found",
            )
        return template
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.delete(
    "/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_template(
    template_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """Delete a template."""
    template_service = TemplateService(db)
    deleted = template_service.delete_template(template_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template with ID {template_id} not found",
        )


@router.post(
    "/{template_id}/preview",
    response_model=TemplatePreviewResponse,
)
async def preview_template(
    template_id: UUID,
    request: TemplatePreviewRequest,
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    """
    Render a template with sample data.

    Useful for:
    - Testing templates before sending
    - Showing previews in your admin UI
    - Validating that all variables are provided
    """
    template_service = TemplateService(db)

    try:
        rendered = template_service.render_template(
            template_id=template_id,
            context=request.context,
        )
        return rendered
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
