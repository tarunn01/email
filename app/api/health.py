"""
Health Check Endpoint

Every production service needs health checks for:
- Load balancers to know if the service is alive
- Kubernetes liveness/readiness probes
- Monitoring systems
- Quick debugging ("is it even running?")
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.database import get_db

router = APIRouter()


@router.get("/health")
async def health_check():
    """
    Basic health check - is the API responding?
    
    Returns 200 if the service is running.
    Does NOT check dependencies (use /health/ready for that).
    """
    return {"status": "healthy"}


@router.get("/health/ready")
async def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness check - can the service handle requests?
    
    Checks all critical dependencies:
    - Database connection
    - (Later: Redis, email provider, etc.)
    
    Use this for load balancer health checks.
    """
    checks = {
        "database": "unhealthy",
        "redis": "unchecked",  # TODO: Add Redis check in Phase 3
    }
    
    # Check database connection
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"
    
    # Determine overall status
    all_healthy = all(
        status == "healthy" or status == "unchecked" 
        for status in checks.values()
    )
    
    return {
        "status": "ready" if all_healthy else "not ready",
        "checks": checks,
    }
