"""
URL Shortener API - Tests for GristService
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx
from app.services.grist_service import GristService


@pytest.fixture
def grist_service():
    """Create a GristService instance for testing"""
    return GristService(
        api_key="test_api_key",
        doc_id="test_doc_id",
        table_name="test_table"
    )


@pytest.fixture
def mock_async_client():
    """Mock httpx.AsyncClient with async HTTP methods"""
    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = MagicMock()
        mock_instance.post = AsyncMock()
        mock_instance.get = AsyncMock()
        mock_instance.patch = AsyncMock()
        mock_instance.delete = AsyncMock()
        mock_client.return_value.__aenter__.return_value = mock_instance
        yield mock_instance


@pytest.mark.asyncio
async def test_create_url_record_success(grist_service, mock_async_client):
    """Test successful URL record creation"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "records": [{
            "id": "rec_123",
            "fields": {
                "short_id": "test123",
                "original_url": "https://example.com"
            }
        }]
    }
    mock_response.raise_for_status = MagicMock()
    
    mock_async_client.post.return_value = mock_response
    
    url_data = {
        "short_id": "test123",
        "original_url": "https://example.com"
    }
    
    result = await grist_service.create_url_record(url_data)
    
    assert result is not None
    assert result["id"] == "rec_123"
    assert result["fields"]["short_id"] == "test123"
    mock_async_client.post.assert_called_once()


@pytest.mark.asyncio
async def test_create_url_record_failure(grist_service, mock_async_client):
    """Test URL record creation failure"""
    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"
    mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Internal Server Error", request=MagicMock(), response=mock_response
    )
    
    mock_async_client.post.return_value = mock_response
    
    url_data = {
        "short_id": "test123",
        "original_url": "https://example.com"
    }
    
    with pytest.raises(Exception) as exc_info:
        await grist_service.create_url_record(url_data)
    
    assert "Grist API error" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_url_by_short_id_success(grist_service, mock_async_client):
    """Test successful retrieval of URL by short ID"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "records": [{
            "id": "rec_123",
            "fields": {
                "short_id": "test123",
                "original_url": "https://example.com",
                "clicks": 5
            }
        }]
    }
    mock_response.raise_for_status = MagicMock()
    
    mock_async_client.get.return_value = mock_response
    
    result = await grist_service.get_url_by_short_id("test123")
    
    assert result is not None
    assert result["short_id"] == "test123"
    assert result["original_url"] == "https://example.com"
    assert result["clicks"] == 5
    mock_async_client.get.assert_called_once()


@pytest.mark.asyncio
async def test_get_url_by_short_id_not_found(grist_service, mock_async_client):
    """Test retrieval of non-existent URL"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "records": []
    }
    mock_response.raise_for_status = MagicMock()
    
    mock_async_client.get.return_value = mock_response
    
    result = await grist_service.get_url_by_short_id("nonexistent")
    
    assert result is None


@pytest.mark.asyncio
async def test_increment_clicks_success(grist_service, mock_async_client):
    """Test successful click increment"""
    # Mock get_url_by_short_id
    with patch.object(grist_service, 'get_url_by_short_id', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = {
            "id": "rec_123",
            "short_id": "test123",
            "original_url": "https://example.com",
            "clicks": 5
        }
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        
        mock_async_client.patch.return_value = mock_response
        
        result = await grist_service.increment_clicks("test123")
        
        assert result is True
        mock_async_client.patch.assert_called_once()


@pytest.mark.asyncio
async def test_increment_clicks_not_found(grist_service, mock_async_client):
    """Test click increment with non-existent URL"""
    # Mock get_url_by_short_id to return None
    with patch.object(grist_service, 'get_url_by_short_id', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = None
        
        with pytest.raises(Exception) as exc_info:
            await grist_service.increment_clicks("nonexistent")
        
        assert "not found" in str(exc_info.value)


@pytest.mark.asyncio
async def test_list_all_urls_success(grist_service, mock_async_client):
    """Test successful listing of all URLs"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "records": [
            {
                "id": "rec_1",
                "fields": {
                    "short_id": "test1",
                    "original_url": "https://example1.com"
                }
            },
            {
                "id": "rec_2",
                "fields": {
                    "short_id": "test2",
                    "original_url": "https://example2.com"
                }
            }
        ]
    }
    mock_response.raise_for_status = MagicMock()
    
    mock_async_client.get.return_value = mock_response
    
    result = await grist_service.list_all_urls(limit=10)
    
    assert len(result) == 2
    assert result[0]["short_id"] == "test1"
    assert result[1]["short_id"] == "test2"


@pytest.mark.asyncio
async def test_delete_url_record_success(grist_service, mock_async_client):
    """Test successful URL record deletion"""
    # Mock get_url_by_short_id
    with patch.object(grist_service, 'get_url_by_short_id', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = {
            "id": "rec_123",
            "short_id": "test123",
            "original_url": "https://example.com"
        }
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()
        
        mock_async_client.delete.return_value = mock_response
        
        result = await grist_service.delete_url_record("test123")
        
        assert result is True
        mock_async_client.delete.assert_called_once()


def test_grist_service_initialization():
    """Test GristService initialization"""
    service = GristService(
        api_key="my_api_key",
        doc_id="my_doc_id",
        table_name="my_table"
    )
    
    assert service.api_key == "my_api_key"
    assert service.doc_id == "my_doc_id"
    assert service.table_name == "my_table"
    assert service.base_url == "https://api.getgrist.com/api/docs/my_doc_id"
    assert "Authorization" in service.headers
    assert service.headers["Authorization"] == "Bearer my_api_key"


def test_grist_service_default_table():
    """Test GristService with default table name"""
    service = GristService(
        api_key="my_api_key",
        doc_id="my_doc_id"
    )
    
    assert service.table_name == "url_shortener"
