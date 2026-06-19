# Slotwise — Consultant Booking & Availability API

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-blue)](https://python.org)
[![Docker](https://img.shields.io/badge/Docker-Compose-blueviolet)](https://docs.docker.com/compose/)

A production-ready backend for independent consultants to manage availability and let clients book paid slots.  
Features real‑time Google Calendar sync, Stripe payments, a robust booking state machine, and idempotent webhooks.

## Features

- Consultant profiles & availability (CRUD slots/blocks)
- Booking flow: check → reserve → pay → confirm
- Google Calendar webhooks for create/update/delete events
- Stripe Checkout + webhook payment confirmation
- Booking state machine: `requested` → `paid` → `confirmed` → `cancelled`
- Idempotency on all webhooks (Redis)
- Async FastAPI with Pydantic v2, SQLAlchemy 2.0, Alembic
- Docker + docker-compose for full-stack dev environment
- pytest suite for state transitions and webhook flows

## Tech Stack

- **API**: FastAPI, Pydantic v2, Uvicorn
- **Database**: PostgreSQL (SQLAlchemy 2.0 async, Alembic)
- **Cache/Idempotency**: Redis (redis-py async)
- **Payments**: Stripe
- **Calendar**: Google Calendar API (webhooks)
- **Infrastructure**: Docker, docker-compose, pydantic-settings

## Quick Start

1. Clone and enter the repository:
   ```bash
   git clone https://github.com/your-org/slotwise.git
   cd slotwise

2. Copy the environment example and fill in your keys:
    ```bash
    cp .env.example .env
    # Edit .env with STRIPE_SECRET_KEY, GOOGLE_CLIENT_ID, etc.

3. Start everything with Docker Compose:
    ```bash
    docker-compose up -d

4. The API will be available at http://localhost:8000.
OpenAPI docs: http://localhost:8000/docs

## Documentation

Architecture deep dive: docs/Architecture.md
API examples: available in the interactive Swagger UI
Webhook setup: see app/routers/webhooks.py and inline comments

## Running Tests
    ```bash
    docker-compose run app pytest


### 2. `.env.example`
```bash
# Database
DATABASE_URL=postgresql+asyncpg://slotwise:slotwise@db:5432/slotwise

# Redis
REDIS_URL=redis://redis:6379/0

# Stripe
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...

# Google Calendar
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_WEBHOOK_SECRET=your-random-string

# App
APP_ENV=development
APP_PORT=8000