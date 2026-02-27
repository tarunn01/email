"""
Main FastAPI Application Entry Point

This is where your FastAPI app is created and configured.
All routers (API endpoints) are registered here.
Middleware, CORS, and startup/shutdown events are configured here.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import email, health, templates, webhooks, campaigns
from app.core.config import settings
from app.core.database import engine, Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup/shutdown events.
    
    Startup: Initialize DB connections, warm up caches, etc.
    Shutdown: Close connections gracefully.
    """
    # Startup: Create database tables if they don't exist
    # In production, you'd use Alembic migrations instead
    # Base.metadata.create_all(bind=engine)  # Uncomment for dev only
    print("🚀 Starting Email Service...")
    yield
    # Shutdown: Cleanup resources
    print("👋 Shutting down Email Service...")


# Create the FastAPI application instance
app = FastAPI(
    title=settings.APP_NAME,
    description="Production-grade backend email service for transactional and marketing emails",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",      # Swagger UI
    redoc_url="/redoc",    # ReDoc alternative docs
)

# CORS Middleware - allows your frontend test harness to call the API
# WARNING: In production, restrict origins to your actual domains
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,  # List of allowed origins
    allow_credentials=True,
    allow_methods=["*"],    # Allow all HTTP methods
    allow_headers=["*"],    # Allow all headers
)

# Register API routers
# Each router handles a specific domain of functionality
app.include_router(health.router, prefix="/api/v1", tags=["Health"])
app.include_router(email.router, prefix="/api/v1/email", tags=["Email"])
app.include_router(templates.router, prefix="/api/v1/templates", tags=["Templates"])
app.include_router(webhooks.router, prefix="/api/v1/webhooks", tags=["Webhooks"])
app.include_router(campaigns.router, prefix="/api/v1/campaigns", tags=["Campaigns"])


@app.get("/")
async def root():
    """Root endpoint - useful for quick health checks."""
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "docs": "/docs"
    }
