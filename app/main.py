"""
URL Shortener API - Main FastAPI application

This API provides:
- Creation of short HTTPS links from long URLs
- Automatic redirection when accessing short links
- Data storage in Grist tables
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
import shortuuid
import os
from typing import Optional
from datetime import datetime

from .config import settings
from .services.grist_service import GristService
from .models.url_models import URLCreateRequest, URLResponse

# Initialize FastAPI app
app = FastAPI(
    title="URL Shortener API",
    description="API for creating and managing short HTTPS links with redirection",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Grist service
grist_service = GristService(
    api_key=settings.GRIST_API_KEY,
    doc_id=settings.GRIST_DOC_ID,
    table_name=settings.GRIST_TABLE_NAME
)


@app.post("/shorten", response_model=URLResponse, summary="Create a short URL")
async def create_short_url(url_request: URLCreateRequest):
    """
    Create a short URL from a long URL.
    
    Args:
        url_request: Contains the original URL to shorten
        
    Returns:
        URLResponse: Contains the short ID and full short URL
    """
    try:
        # Generate unique short ID
        short_id = shortuuid.uuid()[:8]
        
        # Create the short URL
        short_url = f"https://links.bs.team/{short_id}"
        
        # Prepare data for Grist
        url_data = {
            "short_id": short_id,
            "original_url": url_request.original_url,
            "short_url": short_url,
            "created_at": datetime.utcnow().isoformat(),
            "clicks": 0
        }
        
        # Save to Grist
        record = await grist_service.create_url_record(url_data)
        
        return URLResponse(
            short_id=short_id,
            short_url=short_url,
            original_url=url_request.original_url,
            created_at=url_data["created_at"]
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create short URL: {str(e)}"
        )


@app.get("/health", summary="Health check endpoint")
async def health_check():
    """
    Health check endpoint to verify API is running.
    
    Returns:
        dict: Simple health status
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "URL Shortener API"
    }


@app.get("/{short_id}", summary="Redirect to original URL")
async def redirect_to_original(short_id: str, request: Request):
    """
    Redirect to the original URL when accessing a short link.
    
    Args:
        short_id: The short ID of the URL
        request: FastAPI request object
        
    Returns:
        RedirectResponse: Redirects to the original URL
    """
    try:
        # Get the URL record from Grist
        url_record = await grist_service.get_url_by_short_id(short_id)
        
        if not url_record:
            raise HTTPException(
                status_code=404,
                detail="Short URL not found"
            )
        
        original_url = url_record.get("original_url")
        if not original_url:
            raise HTTPException(
                status_code=400,
                detail="Invalid URL record"
            )
        
        # Update click count
        await grist_service.increment_clicks(short_id)
        
        # Ensure the URL starts with http:// or https://
        if not original_url.startswith(("http://", "https://")):
            original_url = f"https://{original_url}"
        
        return RedirectResponse(
            url=original_url,
            status_code=301
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to redirect: {str(e)}"
        )


@app.get("/stats/{short_id}", response_model=dict, summary="Get URL statistics")
async def get_url_stats(short_id: str):
    """
    Get statistics for a specific short URL.
    
    Args:
        short_id: The short ID of the URL
        
    Returns:
        dict: Statistics including click count and creation date
    """
    try:
        url_record = await grist_service.get_url_by_short_id(short_id)
        
        if not url_record:
            raise HTTPException(
                status_code=404,
                detail="Short URL not found"
            )
        
        return {
            "short_id": short_id,
            "original_url": url_record.get("original_url"),
            "short_url": url_record.get("short_url"),
            "created_at": url_record.get("created_at"),
            "clicks": url_record.get("clicks", 0)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get URL stats: {str(e)}"
        )
