"""
URL Shortener API - Tests for main endpoints
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
import os

# Set test environment variables
os.environ["GRIST_API_KEY"] = "test_api_key"
os.environ["GRIST_DOC_ID"] = "test_doc_id"
os.environ["GRIST_TABLE_NAME"] = "test_table"

from app.main import app
from app.services.grist_service import GristService

client = TestClient(app)


@pytest.fixture
def mock_grist_service():
    """Mock GristService for testing"""
    with patch.object(GristService, 'create_url_record', new_callable=AsyncMock) as mock_create, \
         patch.object(GristService, 'get_url_by_short_id', new_callable=AsyncMock) as mock_get, \
         patch.object(GristService, 'increment_clicks', new_callable=AsyncMock) as mock_increment:
        
        # Setup mock responses
        mock_create.return_value = {
            "id": "rec_123",
            "fields": {
                "short_id": "test123",
                "original_url": "https://example.com",
                "short_url": "https://links.bs.team/test123",
                "created_at": "2024-01-15T10:30:00Z",
                "clicks": 0
            }
        }
        
        mock_get.return_value = {
            "short_id": "test123",
            "original_url": "https://example.com",
            "short_url": "https://links.bs.team/test123",
            "created_at": "2024-01-15T10:30:00Z",
            "clicks": 5
        }
        
        mock_increment.return_value = True
        
        yield mock_create, mock_get, mock_increment


def test_health_check():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "URL Shortener API"
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_create_short_url(mock_grist_service):
    """Test creating a short URL"""
    mock_create, _, _ = mock_grist_service
    
    test_data = {
        "original_url": "https://example.com/very/long/url"
    }
    
    response = client.post("/shorten", json=test_data)
    assert response.status_code == 200
    
    data = response.json()
    assert "short_id" in data
    assert "short_url" in data
    assert data["original_url"] == test_data["original_url"]
    assert data["short_url"].startswith("https://links.bs.team/")
    assert "created_at" in data
    
    # Verify Grist service was called
    mock_create.assert_called_once()


@pytest.mark.asyncio
async def test_redirect_to_original(mock_grist_service):
    """Test redirection to original URL"""
    _, mock_get, mock_increment = mock_grist_service
    
    short_id = "test123"
    
    response = client.get(f"/{short_id}", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://example.com"
    
    # Verify Grist service was called
    mock_get.assert_called_once_with(short_id)
    mock_increment.assert_called_once_with(short_id)


@pytest.mark.asyncio
async def test_redirect_not_found(mock_grist_service):
    """Test redirection with non-existent short ID"""
    _, mock_get, _ = mock_grist_service
    
    # Mock not found response
    mock_get.return_value = None
    
    short_id = "nonexistent"
    
    response = client.get(f"/{short_id}")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_url_stats(mock_grist_service):
    """Test getting URL statistics"""
    _, mock_get, _ = mock_grist_service
    
    short_id = "test123"
    
    response = client.get(f"/stats/{short_id}")
    assert response.status_code == 200
    
    data = response.json()
    assert data["short_id"] == short_id
    assert data["original_url"] == "https://example.com"
    assert data["clicks"] == 5
    assert "created_at" in data
    
    # Verify Grist service was called
    mock_get.assert_called_once_with(short_id)


@pytest.mark.asyncio
async def test_get_url_stats_not_found(mock_grist_service):
    """Test getting stats for non-existent URL"""
    _, mock_get, _ = mock_grist_service
    
    # Mock not found response
    mock_get.return_value = None
    
    short_id = "nonexistent"
    
    response = client.get(f"/stats/{short_id}")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_redirect_adds_https_scheme(mock_grist_service):
    """Test that https:// is added when original URL has no scheme"""
    _, mock_get, _ = mock_grist_service

    mock_get.return_value = {
        "short_id": "test123",
        "original_url": "example.com/page",
        "clicks": 0
    }

    response = client.get("/test123", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://example.com/page"


@pytest.mark.asyncio
async def test_create_short_url_grist_failure(mock_grist_service):
    """Test that a Grist failure returns 500"""
    mock_create, _, _ = mock_grist_service

    mock_create.side_effect = Exception("Grist is down")

    response = client.post("/shorten", json={"original_url": "https://example.com"})
    assert response.status_code == 500
    assert "Failed to create short URL" in response.json()["detail"]


@pytest.mark.asyncio
async def test_get_url_stats_internal_error(mock_grist_service):
    """Test that an unexpected Grist error returns 500"""
    _, mock_get, _ = mock_grist_service

    mock_get.side_effect = Exception("Connection error")

    response = client.get("/stats/test123")
    assert response.status_code == 500
    assert "Failed to get URL stats" in response.json()["detail"]


def test_create_short_url_invalid_url():
    """Test creating short URL with invalid URL"""
    test_data = {
        "original_url": "not-a-valid-url"
    }
    
    response = client.post("/shorten", json=test_data)
    assert response.status_code == 422  # Validation error
    
    errors = response.json()["detail"]
    assert len(errors) > 0


def test_openapi_schema():
    """Test that OpenAPI schema is accessible"""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    
    schema = response.json()
    assert "info" in schema
    assert schema["info"]["title"] == "URL Shortener API"


def test_swagger_ui():
    """Test that Swagger UI is accessible"""
    response = client.get("/docs")
    assert response.status_code == 200
    assert "html" in response.headers["content-type"]


def test_redoc():
    """Test that ReDoc is accessible"""
    response = client.get("/redoc")
    assert response.status_code == 200
    assert "html" in response.headers["content-type"]
