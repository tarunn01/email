"""
Security Utilities

Handles API key validation, request signing, and other security concerns.

SECURITY CONSIDERATIONS:
- Always use constant-time comparison for secrets (prevents timing attacks)
- Never log API keys or secrets
- Rotate keys periodically in production
"""

import hashlib
import hmac
import secrets
from typing import Optional

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import settings

# API Key header scheme
# Clients must send: X-API-Key: <their-api-key>
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """
    Dependency to verify API key in request headers.

    Usage:
        @app.get("/protected")
        async def protected_route(api_key: str = Depends(verify_api_key)):
            return {"message": "You're authenticated!"}

    Raises HTTPException 401 if key is missing or invalid.
    """
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Include 'X-API-Key' header.",
        )

    # Use constant-time comparison to prevent timing attacks
    # Regular == comparison can leak info about how many chars matched
    if not secrets.compare_digest(api_key, settings.API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )

    return api_key


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """
    Verify webhook signatures from email providers (SendGrid, SES).

    WHY THIS MATTERS:
    Without signature verification, anyone could send fake webhook events
    to your endpoint, claiming emails bounced or were opened.

    Args:
        payload: Raw request body bytes
        signature: Signature from provider's header
        secret: Your webhook secret

    Returns:
        True if signature is valid, False otherwise
    """
    # Calculate expected signature using HMAC-SHA256
    expected_signature = hmac.new(
        key=secret.encode("utf-8"),
        msg=payload,
        digestmod=hashlib.sha256,
    ).hexdigest()

    # Constant-time comparison
    return secrets.compare_digest(expected_signature, signature)


def generate_unsubscribe_token(email: str) -> str:
    """
    Generate a secure token for unsubscribe links.

    WHY TOKENS?
    We can't just use ?email=user@example.com in unsubscribe links because:
    1. Anyone could unsubscribe anyone else
    2. Email addresses in URLs are a privacy concern

    Instead, we generate a signed token that proves the link came from us.
    """
    # Create HMAC of email with our secret
    token = hmac.new(
        key=settings.WEBHOOK_SECRET.encode("utf-8"),
        msg=email.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()

    return token


def verify_unsubscribe_token(email: str, token: str) -> bool:
    """Verify that an unsubscribe token is valid for the given email."""
    expected_token = generate_unsubscribe_token(email)
    return secrets.compare_digest(expected_token, token)
