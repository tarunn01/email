"""
Service Layer Tests

Unit tests for business logic in the services layer.
"""

import pytest
from sqlalchemy.orm import Session

from app.services.template_service import TemplateService


class TestTemplateService:
    """Tests for TemplateService."""

    def test_create_template(self, db: Session, sample_template_data: dict):
        """Creating a template should persist to database."""
        service = TemplateService(db)

        result = service.create_template(**sample_template_data)

        assert result.name == sample_template_data["name"]
        assert result.subject == sample_template_data["subject"]
        assert result.id is not None

    def test_create_template_invalid_jinja_syntax(self, db: Session):
        """Creating template with invalid Jinja2 should fail."""
        service = TemplateService(db)

        with pytest.raises(ValueError, match="Invalid Jinja2 syntax"):
            service.create_template(
                name="bad_template",
                subject="Hello {{ name }",  # Missing closing braces
                html_content="<p>Test</p>",
            )

    def test_render_template(self, db: Session, sample_template_data: dict):
        """Rendering template should substitute variables."""
        service = TemplateService(db)

        # Create template
        template = service.create_template(**sample_template_data)

        # Render it
        context = {"name": "John", "company": "Acme Inc"}
        rendered = service.render_template(template.id, context)

        assert "John" in rendered.subject
        assert "John" in rendered.html_content
        assert "Acme Inc" in rendered.html_content

    def test_render_template_missing_variable(
        self, db: Session, sample_template_data: dict
    ):
        """Rendering with missing variable should raise error."""
        service = TemplateService(db)

        # Create template
        template = service.create_template(**sample_template_data)

        # Try to render without required variables
        with pytest.raises(ValueError, match="Missing template variable"):
            service.render_template(template.id, {"name": "John"})  # Missing 'company'

    def test_list_templates_pagination(self, db: Session):
        """Listing templates should support pagination."""
        service = TemplateService(db)

        # Create multiple templates
        for i in range(5):
            service.create_template(
                name=f"template_{i}",
                subject=f"Subject {i}",
                html_content=f"<p>Content {i}</p>",
            )

        # Get first page
        templates, total = service.list_templates(skip=0, limit=2)

        assert total == 5
        assert len(templates) == 2

        # Get second page
        templates, total = service.list_templates(skip=2, limit=2)

        assert total == 5
        assert len(templates) == 2
