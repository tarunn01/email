# Email Service

A production-grade backend email service built with FastAPI, supporting transactional emails, marketing campaigns, and event tracking.

## Features

- 📧 **Transactional Emails** - API-driven email sending
- 📮 **Email Campaigns** - Bulk email with recipient management
- 📝 **Template Management** - Jinja2-powered email templates
- 🔄 **Async Processing** - Celery + Redis for background sending
- 📊 **Event Tracking** - Opens, clicks, bounces, unsubscribes
- 🛡️ **Suppression List** - Automatic handling of bounces/complaints
- 🔐 **API Security** - API key authentication

## Tech Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL + SQLAlchemy
- **Queue**: Celery + Redis
- **Email Providers**: SendGrid / AWS SES
- **Templates**: Jinja2

## Quick Start

### 1. Prerequisites

- Python 3.11+
- PostgreSQL
- Redis

### 2. Installation

```bash
# Clone the repository
cd email-service

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration

```bash
# Copy example environment file
copy .env.example .env  # Windows
# cp .env.example .env  # Linux/Mac

# Edit .env with your settings (database, email provider keys, etc.)
```

### 4. Database Setup

```bash
# Create the database
# (Make sure PostgreSQL is running)

# Run migrations
alembic upgrade head
```

### 5. Run the Service

```bash
# Start the API server
uvicorn app.main:app --reload --port 8000

# In a separate terminal, start Celery worker
celery -A app.tasks.celery_app worker --loglevel=info
```

### 6. Test the API

Visit: http://localhost:8000/docs

## Project Structure

```
email/
├── app/
│   ├── api/              # API route handlers
│   ├── core/             # Config, database, security
│   ├── models/           # SQLAlchemy ORM models
│   ├── schemas/          # Pydantic request/response models
│   ├── services/         # Business logic
│   └── tasks/            # Celery background tasks
├── alembic/              # Database migrations
├── templates/            # Jinja2 email templates
├── tests/                # Pytest test files
├── frontend/             # Minimal test UI
└── requirements.txt      # Python dependencies
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/health` | GET | Health check |
| `/api/v1/email/send` | POST | Send transactional email |
| `/api/v1/email/{id}` | GET | Get email status |
| `/api/v1/templates/` | CRUD | Manage email templates |
| `/api/v1/campaigns/` | CRUD | Manage email campaigns |
| `/api/v1/webhooks/sendgrid` | POST | SendGrid webhook handler |
| `/api/v1/webhooks/ses` | POST | AWS SES webhook handler |

## Development Phases

- [x] Phase 1: Project setup + basic transactional email
- [ ] Phase 2: HTML email templating with Jinja2
- [ ] Phase 3: Async email queue with Celery + Redis
- [ ] Phase 4: Webhook event tracking
- [ ] Phase 5: Unsubscribe management
- [ ] Phase 6: Bulk email campaigns
- [ ] Phase 7: Logging, retries, observability

## License

MIT
