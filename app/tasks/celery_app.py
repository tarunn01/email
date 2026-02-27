"""
Celery Configuration

This module sets up Celery for async task processing.

WHY CELERY?
1. Non-blocking: API responds immediately, email sends in background
2. Retries: Automatic retry on failure with exponential backoff
3. Rate limiting: Control how fast you send (respect provider limits)
4. Visibility: Monitor queued/running/failed tasks
5. Scalability: Add workers as volume increases

ARCHITECTURE:
┌─────────┐     ┌─────────┐     ┌─────────┐     ┌───────────┐
│ FastAPI │ --> │  Redis  │ --> │ Celery  │ --> │ SendGrid/ │
│   API   │     │ (Queue) │     │ Worker  │     │    SES    │
└─────────┘     └─────────┘     └─────────┘     └───────────┘

The API puts tasks in Redis, workers pick them up and execute.
"""

from celery import Celery

from app.core.config import settings

# Create the Celery application
celery_app = Celery(
    "email_service",
    broker=settings.REDIS_URL,           # Where tasks are queued
    backend=settings.REDIS_URL,          # Where results are stored
    include=["app.tasks.email_tasks"],   # Task modules to load
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    
    # Retry settings
    task_acks_late=True,  # Acknowledge after completion (safer)
    task_reject_on_worker_lost=True,  # Re-queue if worker dies
    
    # Rate limiting (global)
    # Individual tasks can override this
    task_default_rate_limit=f"{settings.EMAIL_RATE_LIMIT}/s",
    
    # Result expiration (don't keep forever)
    result_expires=3600,  # 1 hour
    
    # Concurrency (can also set via command line: celery -A ... -c 4)
    # Start with 4 workers, adjust based on load
    worker_concurrency=4,
    
    # Prefetch multiplier (how many tasks to reserve)
    # Lower = more fair distribution, higher = faster processing
    worker_prefetch_multiplier=1,
)

# Task routes - send different tasks to different queues
# Useful for prioritization (email vs analytics vs etc)
celery_app.conf.task_routes = {
    "app.tasks.email_tasks.send_email_task": {"queue": "email"},
    "app.tasks.email_tasks.send_campaign_batch": {"queue": "campaign"},
}
