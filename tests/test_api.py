"""
API Endpoint Tests

Tests for the REST API endpoints.
Uses pytest fixtures from conftest.py.
"""

import pytest
from fastapi.testclient import TestClient
from fastapi import status


class TestHealthEndpoints:
    """Tests for health check endpoints."""
    
    def test_health_check(self, client: TestClient):
        """Basic health check should return 200."""
        response = client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "healthy"
    
    def test_readiness_check(self, client: TestClient):
        """Readiness check should return database status."""
        response = client.get("/api/v1/health/ready")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "checks" in data
        assert "database" in data["checks"]


class TestEmailEndpoints:
    """Tests for email sending endpoints."""
    
    def test_send_email_requires_auth(self, client: TestClient, sample_email_data: dict):
        """Sending email without API key should fail."""
        response = client.post(
            "/api/v1/email/send",
            json=sample_email_data,
            # No API key header
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_send_email_invalid_api_key(
        self, 
        client: TestClient, 
        sample_email_data: dict,
    ):
        """Sending email with wrong API key should fail."""
        response = client.post(
            "/api/v1/email/send",
            json=sample_email_data,
            headers={"X-API-Key": "wrong-key"},
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_send_email_missing_required_fields(
        self, 
        client: TestClient, 
        api_headers: dict,
    ):
        """Sending email without required fields should fail with 422."""
        response = client.post(
            "/api/v1/email/send",
            json={"to_email": "test@example.com"},  # Missing subject and content
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_send_email_invalid_email_format(
        self, 
        client: TestClient, 
        api_headers: dict,
    ):
        """Sending to invalid email address should fail."""
        response = client.post(
            "/api/v1/email/send",
            json={
                "to_email": "not-an-email",
                "subject": "Test",
                "html_content": "<p>Test</p>",
            },
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_get_email_not_found(self, client: TestClient, api_headers: dict):
        """Getting non-existent email should return 404."""
        fake_uuid = "00000000-0000-0000-0000-000000000000"
        response = client.get(
            f"/api/v1/email/{fake_uuid}",
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_list_emails_empty(self, client: TestClient, api_headers: dict):
        """Listing emails when none exist should return empty list."""
        response = client.get(
            "/api/v1/email/",
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["emails"] == []
        assert data["total"] == 0


class TestTemplateEndpoints:
    """Tests for template management endpoints."""
    
    def test_create_template(
        self, 
        client: TestClient, 
        api_headers: dict,
        sample_template_data: dict,
    ):
        """Creating a template should work."""
        response = client.post(
            "/api/v1/templates/",
            json=sample_template_data,
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == sample_template_data["name"]
        assert "id" in data
    
    def test_create_duplicate_template(
        self, 
        client: TestClient, 
        api_headers: dict,
        sample_template_data: dict,
    ):
        """Creating template with duplicate name should fail."""
        # Create first
        client.post(
            "/api/v1/templates/",
            json=sample_template_data,
            headers=api_headers,
        )
        
        # Try to create duplicate
        response = client.post(
            "/api/v1/templates/",
            json=sample_template_data,
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    def test_list_templates(
        self, 
        client: TestClient, 
        api_headers: dict,
        sample_template_data: dict,
    ):
        """Listing templates should include created templates."""
        # Create a template
        client.post(
            "/api/v1/templates/",
            json=sample_template_data,
            headers=api_headers,
        )
        
        # List templates
        response = client.get(
            "/api/v1/templates/",
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["total"] == 1
        assert len(data["templates"]) == 1
    
    def test_get_template_not_found(self, client: TestClient, api_headers: dict):
        """Getting non-existent template should return 404."""
        fake_uuid = "00000000-0000-0000-0000-000000000000"
        response = client.get(
            f"/api/v1/templates/{fake_uuid}",
            headers=api_headers,
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestWebhookEndpoints:
    """Tests for webhook endpoints."""
    
    def test_webhook_test_endpoint(self, client: TestClient):
        """Webhook test endpoint should be accessible without auth."""
        response = client.get("/api/v1/webhooks/test")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "ok"
