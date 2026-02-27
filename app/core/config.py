"""
Application Configuration

Uses Pydantic Settings for type-safe configuration management.
All settings are loaded from environment variables or .env file.

WHY Pydantic Settings?
- Type validation (catches config errors at startup, not runtime)
- Automatic .env file loading
- Clear documentation of what config is needed
- No more typos in os.getenv() calls scattered everywhere
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    All values have sensible defaults for development.
    In production, override via environment variables.
    """
    
    # === Application Settings ===
    APP_NAME: str = "Email Service"
    DEBUG: bool = False  # Never True in production!
    ENVIRONMENT: str = "development"  # development | staging | production
    
    # === API Settings ===
    API_KEY: str = "dev-api-key-change-me"  # SECURITY: Change in production!
    
    # === CORS Settings ===
    # List of origins allowed to call your API
    # In production: ["https://yourdomain.com"]
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:5500"]
    
    # === Database Settings ===
    # Format: postgresql://user:password@host:port/database
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/email_service"
    
    # === Redis Settings (for Celery) ===
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # === Email Provider Settings ===
    # We'll support both SES and SendGrid - choose one
    EMAIL_PROVIDER: str = "sendgrid"  # "sendgrid" or "ses"
    
    # SendGrid settings
    SENDGRID_API_KEY: str = ""
    
    # AWS SES settings
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "us-east-1"
    
    # === Email Defaults ===
    DEFAULT_FROM_EMAIL: str = "noreply@yourdomain.com"
    DEFAULT_FROM_NAME: str = "Email Service"
    
    # === Rate Limiting ===
    # Emails per second (SES sandbox: 1/sec, Production: 14+/sec)
    EMAIL_RATE_LIMIT: int = 10
    
    # === Webhook Settings ===
    WEBHOOK_SECRET: str = "webhook-secret-change-me"  # For verifying provider callbacks
    
    # Pydantic Settings configuration
    model_config = SettingsConfigDict(
        env_file=".env",           # Load from .env file
        env_file_encoding="utf-8",
        case_sensitive=True,       # ENV_VAR must match exactly
        extra="ignore",            # Ignore extra env vars
    )


# Create a global settings instance
# This is imported throughout the app: from app.core.config import settings
settings = Settings()
