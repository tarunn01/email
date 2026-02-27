"""
Template Service

Handles email template management and rendering.
"""

from datetime import datetime
from typing import Optional, List, Tuple, Dict, Any
from uuid import UUID

from jinja2 import Environment, BaseLoader, TemplateSyntaxError, UndefinedError
from sqlalchemy.orm import Session

from app.models.template import Template
from app.schemas.template import TemplateResponse, TemplatePreviewResponse


class TemplateService:
    """Service for managing email templates."""

    def __init__(self, db: Session):
        self.db = db
        # Create Jinja2 environment for rendering
        # BaseLoader since we load templates from DB, not files
        self.jinja_env = Environment(
            loader=BaseLoader(),
            autoescape=True,  # Security: escape HTML by default
        )

    def create_template(
        self,
        name: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None,
        description: Optional[str] = None,
    ) -> TemplateResponse:
        """Create a new email template."""

        # Validate template syntax before saving
        try:
            self.jinja_env.from_string(subject)
            self.jinja_env.from_string(html_content)
            if text_content:
                self.jinja_env.from_string(text_content)
        except TemplateSyntaxError as e:
            raise ValueError(f"Invalid Jinja2 syntax: {e.message}")

        # Check for duplicate name
        existing = self.db.query(Template).filter(Template.name == name).first()
        if existing:
            raise ValueError(f"Template with name '{name}' already exists")

        template = Template(
            name=name,
            subject=subject,
            html_content=html_content,
            text_content=text_content,
            description=description,
        )

        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)

        return TemplateResponse.model_validate(template)

    def get_template_by_id(self, template_id: UUID) -> Optional[TemplateResponse]:
        """Get a template by ID."""
        template = self.db.query(Template).filter(Template.id == template_id).first()
        return TemplateResponse.model_validate(template) if template else None

    def get_template_by_name(self, name: str) -> Optional[Template]:
        """Get a template by name (returns ORM object for internal use)."""
        return self.db.query(Template).filter(Template.name == name).first()

    def list_templates(
        self,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[TemplateResponse], int]:
        """List all templates with pagination."""
        query = self.db.query(Template).filter(Template.is_active == True)
        total = query.count()
        templates = (
            query.order_by(Template.created_at.desc()).offset(skip).limit(limit).all()
        )

        return (
            [TemplateResponse.model_validate(t) for t in templates],
            total,
        )

    def update_template(
        self,
        template_id: UUID,
        **kwargs,
    ) -> Optional[TemplateResponse]:
        """Update an existing template."""
        template = self.db.query(Template).filter(Template.id == template_id).first()

        if not template:
            return None

        # Validate new content if provided
        for field in ["subject", "html_content", "text_content"]:
            if field in kwargs and kwargs[field]:
                try:
                    self.jinja_env.from_string(kwargs[field])
                except TemplateSyntaxError as e:
                    raise ValueError(f"Invalid Jinja2 syntax in {field}: {e.message}")

        # Update fields
        for key, value in kwargs.items():
            if hasattr(template, key):
                setattr(template, key, value)

        template.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(template)

        return TemplateResponse.model_validate(template)

    def delete_template(self, template_id: UUID) -> bool:
        """Delete a template (soft delete by deactivating)."""
        template = self.db.query(Template).filter(Template.id == template_id).first()

        if not template:
            return False

        # Soft delete - keep for audit trail
        template.is_active = False
        self.db.commit()

        return True

    def render_template(
        self,
        template_id: UUID,
        context: Dict[str, Any],
    ) -> TemplatePreviewResponse:
        """
        Render a template with the given context.

        Args:
            template_id: Template to render
            context: Variables to substitute

        Returns:
            Rendered subject, html, and text

        Raises:
            ValueError: If template not found or render fails
        """
        template = self.db.query(Template).filter(Template.id == template_id).first()

        if not template:
            raise ValueError(f"Template with ID {template_id} not found")

        try:
            subject_template = self.jinja_env.from_string(template.subject)
            html_template = self.jinja_env.from_string(template.html_content)

            rendered_subject = subject_template.render(**context)
            rendered_html = html_template.render(**context)

            rendered_text = None
            if template.text_content:
                text_template = self.jinja_env.from_string(template.text_content)
                rendered_text = text_template.render(**context)

            return TemplatePreviewResponse(
                subject=rendered_subject,
                html_content=rendered_html,
                text_content=rendered_text,
            )

        except UndefinedError as e:
            raise ValueError(f"Missing template variable: {e.message}")
