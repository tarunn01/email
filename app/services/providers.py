"""
Email Provider Abstraction Layer

This module provides a unified interface for different email providers.
Currently supports: SendGrid, AWS SES

WHY ABSTRACT PROVIDERS?
1. Swap providers without changing business logic
2. Test with mock provider
3. Use different providers for different email types
4. Fallback to secondary provider if primary fails

CHOOSING BETWEEN SES AND SENDGRID:

SendGrid Pros:
- Easier setup (just an API key)
- Better analytics dashboard
- Built-in unsubscribe handling
- More intuitive webhook events

AWS SES Pros:
- Cheaper at scale ($0.10 per 1000 emails)
- Already in AWS ecosystem
- No third-party dependency
- Better for transactional-heavy workloads

RECOMMENDATION:
- If already on AWS and cost-sensitive: SES
- If you want easier setup and better analytics: SendGrid
- For your learning project: SendGrid (easier to debug)
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

from app.core.config import settings


class EmailProvider(ABC):
    """
    Abstract base class for email providers.
    
    All providers must implement the send() method.
    """
    
    @abstractmethod
    async def send(
        self,
        to_email: str,
        from_email: str,
        subject: str,
        html_content: Optional[str] = None,
        text_content: Optional[str] = None,
        from_name: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send an email.
        
        Returns:
            Dict with at least {"message_id": "..."} on success
        
        Raises:
            Exception on failure
        """
        pass


class SendGridProvider(EmailProvider):
    """
    SendGrid email provider implementation.
    
    Uses SendGrid's Web API v3.
    Docs: https://docs.sendgrid.com/api-reference/mail-send/mail-send
    """
    
    def __init__(self):
        self.api_key = settings.SENDGRID_API_KEY
        if not self.api_key:
            raise ValueError("SENDGRID_API_KEY is not configured")
    
    async def send(
        self,
        to_email: str,
        from_email: str,
        subject: str,
        html_content: Optional[str] = None,
        text_content: Optional[str] = None,
        from_name: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send email via SendGrid API."""
        
        # Import here to avoid loading if not using SendGrid
        # This is a common pattern for optional dependencies
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import (
                Mail, Email, To, Content, ReplyTo,
            )
        except ImportError:
            raise ImportError(
                "SendGrid library not installed. Run: pip install sendgrid"
            )
        
        # Build the email message
        from_email_obj = Email(from_email, from_name) if from_name else Email(from_email)
        to_email_obj = To(to_email)
        
        message = Mail(
            from_email=from_email_obj,
            to_emails=to_email_obj,
            subject=subject,
        )
        
        # Add content
        if html_content:
            message.add_content(Content("text/html", html_content))
        if text_content:
            message.add_content(Content("text/plain", text_content))
        
        # Add reply-to if specified
        if reply_to:
            message.reply_to = ReplyTo(reply_to)
        
        # Send via SendGrid
        sg = SendGridAPIClient(self.api_key)
        response = sg.send(message)
        
        # Check for success (2xx status)
        if response.status_code >= 300:
            raise Exception(
                f"SendGrid error: status={response.status_code}, body={response.body}"
            )
        
        # Extract message ID from headers
        message_id = response.headers.get("X-Message-Id", "unknown")
        
        return {
            "message_id": message_id,
            "status_code": response.status_code,
        }


class SESProvider(EmailProvider):
    """
    AWS SES email provider implementation.
    
    Uses boto3 to call SES API.
    Docs: https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/ses.html
    """
    
    def __init__(self):
        self.region = settings.AWS_REGION
        self.access_key = settings.AWS_ACCESS_KEY_ID
        self.secret_key = settings.AWS_SECRET_ACCESS_KEY
        
        if not self.access_key or not self.secret_key:
            raise ValueError("AWS credentials are not configured")
    
    async def send(
        self,
        to_email: str,
        from_email: str,
        subject: str,
        html_content: Optional[str] = None,
        text_content: Optional[str] = None,
        from_name: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send email via AWS SES."""
        
        try:
            import boto3
            from botocore.exceptions import ClientError
        except ImportError:
            raise ImportError(
                "boto3 library not installed. Run: pip install boto3"
            )
        
        # Create SES client
        ses_client = boto3.client(
            "ses",
            region_name=self.region,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
        )
        
        # Format the "From" address
        source = f"{from_name} <{from_email}>" if from_name else from_email
        
        # Build message body
        body = {}
        if html_content:
            body["Html"] = {"Charset": "UTF-8", "Data": html_content}
        if text_content:
            body["Text"] = {"Charset": "UTF-8", "Data": text_content}
        
        # Build the message
        message = {
            "Subject": {"Charset": "UTF-8", "Data": subject},
            "Body": body,
        }
        
        # Send email
        try:
            response = ses_client.send_email(
                Source=source,
                Destination={"ToAddresses": [to_email]},
                Message=message,
                ReplyToAddresses=[reply_to] if reply_to else [],
            )
            
            return {
                "message_id": response["MessageId"],
                "request_id": response["ResponseMetadata"]["RequestId"],
            }
            
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            error_message = e.response["Error"]["Message"]
            raise Exception(f"SES error ({error_code}): {error_message}")


class MockProvider(EmailProvider):
    """
    Mock provider for testing.
    
    Doesn't actually send emails, just logs them.
    Useful for development and testing.
    """
    
    async def send(
        self,
        to_email: str,
        from_email: str,
        subject: str,
        html_content: Optional[str] = None,
        text_content: Optional[str] = None,
        from_name: Optional[str] = None,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Simulate sending an email."""
        import uuid
        
        # Log the email (in real scenario, might write to file or DB)
        print(f"[MOCK EMAIL] To: {to_email}, Subject: {subject}")
        
        return {
            "message_id": f"mock-{uuid.uuid4()}",
            "mock": True,
        }


def get_email_provider() -> EmailProvider:
    """
    Factory function to get the configured email provider.
    
    Returns the provider instance based on EMAIL_PROVIDER setting.
    """
    provider_name = settings.EMAIL_PROVIDER.lower()
    
    if provider_name == "sendgrid":
        return SendGridProvider()
    elif provider_name == "ses":
        return SESProvider()
    elif provider_name == "mock":
        return MockProvider()
    else:
        raise ValueError(f"Unknown email provider: {provider_name}")
