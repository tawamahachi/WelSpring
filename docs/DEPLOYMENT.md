# WelSpring Deployment Guide

## Prerequisites

- Docker & Docker Compose (v2.0+)
- Domain name with SSL certificate
- At least 2GB RAM, 20GB disk

## Quick Start (Docker Compose)

### 1. Clone and Configure

```bash
git clone <repository-url>
cd WelSpring

# Copy environment template and fill in values
cp .env.example .env
```

### 2. Configure Environment

Edit `.env` with production values:

```bash
# REQUIRED — Generate with: python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
SECRET_KEY=<generated-50+-char-key>
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# Database (docker-compose handles this, but override if using external DB)
DATABASE_URL=postgresql://welspring:welspring_pass@db:5432/welspring_db

# Security cookies (MUST be True with HTTPS)
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
CSRF_TRUSTED_ORIGINS=https://yourdomain.com
CORS_ALLOWED_ORIGINS=https://yourdomain.com
```

### 3. Launch

```bash
# Build and start all services
docker compose up -d

# Run migrations
docker compose exec web python manage.py migrate

# Create superuser
docker compose exec web python manage.py createsuperuser

# Seed permissions
docker compose exec web python manage.py seed_permissions

# (Optional) Load test data
docker compose exec web python manage.py generate_test_data
```

### 4. Verify

```bash
# Check health
curl http://localhost:8000/api/health/

# Check all services
docker compose ps

# View logs
docker compose logs -f web
```

## Services Architecture

```
┌─────────────────────────────────────────────────┐
│                   NGINX (Reverse Proxy)          │
│                   Port 80/443                    │
└──────────┬──────────────────────────────────────┘
           │
┌──────────▼──────────────────────────────────────┐
│               Django/Gunicorn                    │
│               Port 8000 (internal)               │
│               4 workers × 2 threads              │
└──┬───────────────────┬──────────────────────────┘
   │                   │
┌──▼───────┐    ┌──────▼──────┐    ┌──────────────┐
│PostgreSQL│    │    Redis    │    │ Celery Worker │
│Port 5432 │    │  Port 6379  │    │   (async)     │
└──────────┘    └─────────────┘    └──────────────┘
                                   ┌──────────────┐
                                   │ Celery Beat  │
                                   │ (scheduler)  │
                                   └──────────────┘
```

## Nginx Configuration

Create `/etc/nginx/sites-available/welspring`:

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    # Proxy to Django
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }

    # Static files (served by whitenoise, but nginx can cache)
    location /static/ {
        proxy_pass http://127.0.0.1:8000;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    # Media files
    location /media/ {
        proxy_pass http://127.0.0.1:8000;
    }

    # Health check (no auth)
    location /api/health/ {
        proxy_pass http://127.0.0.1:8000;
    }

    client_max_body_size 10M;
}
```

## Backup & Restore

### Automated Backups

```bash
# Add to crontab for daily backups at 2 AM
0 2 * * * docker compose exec -T db pg_dump -U welspring welspring_db | gzip > /backups/welspring_$(date +\%Y\%m\%d).sql.gz
```

### Manual Backup

```bash
docker compose exec db pg_dump -U welspring welspring_db > backup.sql
```

### Restore

```bash
docker compose exec -T db psql -U welspring welspring_db < backup.sql
```

## Monitoring

### Health Check
- **Endpoint**: `GET /api/health/`
- **Checks**: Database connectivity, cache connectivity
- **Returns**: HTTP 200 (healthy) or 500 (unhealthy)

### Logs
- Application logs: `docker compose logs web`
- Celery logs: `docker compose logs celery_worker`
- Database logs: `docker compose logs db`
- JSON-structured logs in production at `/app/logs/welspring.log`

### Sentry (Error Monitoring)
Set `SENTRY_DSN` in `.env` to enable automatic error reporting.

## Scaling

### Horizontal Scaling (Gunicorn Workers)
Adjust in `docker-compose.yml` or Dockerfile:
```bash
gunicorn welspring.wsgi:application --workers 8 --threads 4
```

Rule of thumb: `workers = (2 × CPU cores) + 1`

### Database Connection Pooling
Already configured via `conn_max_age=600` in settings.

## Troubleshooting

| Issue | Solution |
|-------|---------|
| 502 Bad Gateway | Check `docker compose ps`, restart web service |
| Database connection error | Verify PostgreSQL is running: `docker compose logs db` |
| Static files 404 | Run `docker compose exec web python manage.py collectstatic` |
| Migrations out of sync | Run `docker compose exec web python manage.py migrate` |
| Rate limiting in tests | Set `DISABLE_RATE_LIMITING=True` in test environment |
