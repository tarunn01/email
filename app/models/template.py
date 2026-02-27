"""
Email Template Database Model

Templates store reusable email content with Jinja2 placeholders.

TEMPLATE FEATURES:
- Subject line with variables (e.g., "Welcome, {{ first_name }}!")
- HTML content for rich emails
- Plain text fallback (important for accessibility and deliverability)
- Versioning support (future enhancement)
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class Template(Base):
    """
    Reusable email template.
    
    Example template:
        name: "welcome_email"
        subject: "Welcome to {{ company_name }}, {{ first_name }}!"
        html_content: "<h1>Hello {{ first_name }}</h1>..."
    """
    __tablename__ = "templates"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Template identification
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(Text)
    
    # Template content (Jinja2 syntax)
    subject = Column(String(500), nullable=False)
    html_content = Column(Text, nullable=False)
    text_content = Column(Text)  # Plain text fallback
    
    # Template state
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship - track which emails used this template
    emails = relationship("Email", back_populates="template")
