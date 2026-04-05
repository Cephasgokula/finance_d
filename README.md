# Finance Dashboard

Full-stack **FastAPI + vanilla JS** application for financial record management with role-based access control, JWT authentication, and a canvas-based analytics dashboard.

---

## Documentation

Project documentation is available in `docs/`:

- `docs/index.md` - documentation hub
- `docs/architecture-overview.md` - architecture, configuration, data model, and deployment notes
- `docs/api-reference.md` - implemented endpoint reference
- `docs/ux-guidelines.md` - UX behavior, design intent, and frontend guidance

The documentation is grounded in the current codebase and the bundled system design PDFs:

- `Finance_Dashboard_Requirements.pdf`
- `Finance_Dashboard_UXUI_Design.pdf`

---

## Table of Contents

- [Features](#features)
- [Roles](#roles)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Running](#running)
- [Environment Variables](#environment-variables)
- [Default Credentials](#default-credentials)
- [API Reference](#api-reference)
  - [Authentication](#authentication-apiv1auth)
  - [Records](#records-apiv1records)
  - [Users](#users-apiv1users)
  - [Dashboard](#dashboard-apiv1dashboard)
- [Testing](#testing)

---

## Features

- JWT Bearer authentication — access token (30 min) + refresh token (7 days)
- Forced password-change gate on first login for ANALYST and VIEWER accounts
- Financial records — create, edit, soft-delete, filter, paginate
- Monthly income/expense bar chart (last 12 months)
- Admin user management — create accounts and reset passwords
- Interactive API docs at `/docs` (Swagger UI) and `/redoc` (ReDoc)

---

## Roles

| Role | Dashboard | Records | Users |
|------|-----------|---------|-------|
| `ADMIN` | ✓ read | ✓ full CRUD | ✓ create / reset |
| `ANALYST` | ✓ read | ✓ read + filter | — |
| `VIEWER` | ✓ read | — | — |

---

## Project Structure

```
app/
  api/routes/     # auth, dashboard, records, users
  core/           # config, security (JWT helpers)
  db/             # SQLAlchemy session + Base
  models/         # User, FinancialRecord ORM models
  schemas/        # Pydantic request/response schemas
  static/         # Single-page frontend (index.html, app.js, styles.css)
  seed.py         # Dev seed data (42 records across 6 months)
  main.py         # App factory + lifespan
scripts/
  create_admin.py # Bootstrap admin from env vars
tests/            # pytest test suite
```

---

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Copy the environment template and fill in your values:

```bash
cp .env.example .env
```

---

## Running

```bash
uvicorn app.main:app --reload
```

| URL | Description |
|-----|-------------|
| `http://127.0.0.1:8000/` | Frontend SPA |
| `http://127.0.0.1:8000/docs` | Swagger UI |
| `http://127.0.0.1:8000/redoc` | ReDoc |
| `http://127.0.0.1:8000/openapi.json` | OpenAPI schema |
| `http://127.0.0.1:8000/health` | Health check |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | *(insecure placeholder)* | JWT signing key — **must be changed in production** |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `DATABASE_URL` | `sqlite:///./finance_dashboard.db` | SQLAlchemy database URL |
| `DEBUG` | `false` | Enable FastAPI debug mode |
| `LOG_LEVEL` | `info` | Uvicorn log level |
| `ALLOWED_ORIGINS` | `http://localhost:8000,...` | Comma-separated CORS origins |
| `DEFAULT_ADMIN_EMAIL` | `admin@company.com` | Seeded admin email |
| `DEFAULT_ADMIN_PASSWORD` | `admin123` | Seeded admin password |
| `ENABLE_SEED_DATA` | `true` | Seed demo records on startup |

Generate a secure secret key:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## Default Credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@company.com` | `admin123` |
| Analyst | `analyst@company.com` | `analyst123` |
| Viewer | `viewer@company.com` | `viewer123` |

> ANALYST and VIEWER accounts are seeded with `must_change_password = true`.

---

## API Reference

All protected endpoints require:
```
Authorization: Bearer <access_token>
```

---

### Authentication `/api/v1/auth`

#### `POST /api/v1/auth/login`
Authenticate and receive a token pair.

**Request body**
```json
{
  "email": "admin@company.com",
  "password": "admin123"
}
```

**Response `200`**
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": 1,
    "name": "System Administrator",
    "email": "admin@company.com",
    "role": "ADMIN",
    "status": "ACTIVE",
    "must_change_password": false,
    "created_at": "2026-01-01T00:00:00",
    "last_login": "2026-04-03T10:00:00"
  }
}
```

| Status | Reason |
|--------|--------|
| `401` | Invalid email or password |
| `403` | Account is inactive |

---

#### `POST /api/v1/auth/refresh`
Exchange a refresh token for a new token pair.

**Request body**
```json
{ "refresh_token": "<jwt>" }
```

**Response `200`** — same shape as `/login`

| Status | Reason |
|--------|--------|
| `401` | Invalid or expired refresh token |

---

#### `GET /api/v1/auth/me`
Return the currently authenticated user's profile.

**Response `200`** — `UserResponse` object

---

#### `PUT /api/v1/auth/change-password`
Change the authenticated user's password. Required on first login for ANALYST/VIEWER.

**Request body**
```json
{
  "current_password": "oldpass",
  "new_password": "newpass123"
}
```

**Response `200`** — updated `UserResponse`

| Status | Reason |
|--------|--------|
| `400` | Current password incorrect, or new password same as old |

---

### Records `/api/v1/records`

> **Roles:** ADMIN and ANALYST can read. Only ADMIN can create, update, or delete.

#### `GET /api/v1/records`
Paginated, filterable list of active records.

**Query parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | int | `1` | Page number (1-based) |
| `limit` | int | `20` | Records per page (max 100) |
| `sort_by` | string | `date` | `date` \| `amount` \| `category` \| `created_at` |
| `sort_order` | string | `desc` | `asc` \| `desc` |
| `type` | string | — | `INCOME` \| `EXPENSE` |
| `category` | string | — | Exact category match |
| `description` | string | — | Partial match (case-insensitive) |
| `date_from` | date | — | `YYYY-MM-DD` — inclusive lower bound |
| `date_to` | date | — | `YYYY-MM-DD` — inclusive upper bound |
| `amount_min` | float | — | Minimum amount (inclusive) |
| `amount_max` | float | — | Maximum amount (inclusive) |

**Response `200`**
```json
{
  "items": [ { "id": 1, "amount": "1500.00", "type": "INCOME", "category": "Consulting", "date": "2026-03-15", "description": "Q1 retainer", "created_at": "...", "updated_at": "..." } ],
  "total": 42,
  "page": 1,
  "limit": 20,
  "pages": 3,
  "has_next": true,
  "has_prev": false
}
```

---

#### `GET /api/v1/records/{record_id}`
Get a single record by ID.

**Response `200`** — `RecordResponse`

| Status | Reason |
|--------|--------|
| `404` | Record not found or soft-deleted |

---

#### `POST /api/v1/records`
Create a new financial record. **ADMIN only.**

**Request body**
```json
{
  "amount": "2500.00",
  "type": "INCOME",
  "category": "Enterprise Sales",
  "date": "2026-04-01",
  "description": "Annual licence renewal"
}
```

**Response `201`** — created `RecordResponse`

---

#### `PUT /api/v1/records/{record_id}`
Replace all fields of a record. **ADMIN only.**

**Request body** — same shape as `POST`

**Response `200`** — updated `RecordResponse`

| Status | Reason |
|--------|--------|
| `404` | Record not found or soft-deleted |

---

#### `DELETE /api/v1/records/{record_id}`
Soft-delete a record (sets `is_deleted = true`). **ADMIN only.**

**Response `204`** — no content

| Status | Reason |
|--------|--------|
| `404` | Record not found or already deleted |

---

### Users `/api/v1/users`

> **All endpoints require ADMIN role.**

#### `GET /api/v1/users`
Paginated list of all non-deleted users ordered by creation date.

**Query parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | int | `1` | Page number |
| `limit` | int | `10` | Users per page (max 100) |

**Response `200`**
```json
{
  "items": [ { "id": 2, "name": "Alice", "email": "alice@company.com", "role": "ANALYST", "status": "ACTIVE", "must_change_password": false, "created_at": "...", "last_login": null } ],
  "total": 5,
  "page": 1,
  "limit": 10,
  "pages": 1,
  "has_next": false,
  "has_prev": false
}
```

---

#### `POST /api/v1/users`
Create a new user account.

**Request body**
```json
{
  "name": "Alice",
  "email": "alice@company.com",
  "password": "TempPass1!",
  "role": "ANALYST"
}
```

**Response `201`** — created `UserResponse`

> ANALYST and VIEWER accounts are created with `must_change_password = true`.

| Status | Reason |
|--------|--------|
| `400` | Email already registered |

---

#### `POST /api/v1/users/{user_id}/reset-password`
Set a new temporary password for a user.

**Request body**
```json
{ "temporary_password": "NewTemp99!" }
```

**Response `200`** — updated `UserResponse`

> `must_change_password` is reinstated for ANALYST and VIEWER roles.

| Status | Reason |
|--------|--------|
| `404` | User not found |

---

### Dashboard `/api/v1/dashboard`

> **All roles** (ADMIN, ANALYST, VIEWER) can access dashboard endpoints.

#### `GET /api/v1/dashboard/summary`
Aggregated financial totals plus the 5 most recent records.

**Response `200`**
```json
{
  "welcome": "Welcome, System Administrator",
  "role": "ADMIN",
  "total_income": "48500.00",
  "total_expense": "21300.00",
  "net_balance": "27200.00",
  "record_count": 42,
  "recent_records": [
    { "id": 42, "amount": "1200.00", "type": "EXPENSE", "category": "Travel", "date": "2026-03-28", "description": "Conference" }
  ]
}
```

---

#### `GET /api/v1/dashboard/monthly`
Income and expense totals grouped by month for the last 12 months.

**Response `200`**
```json
[
  { "month": "2025-04", "income": 0.0, "expense": 0.0 },
  { "month": "2025-05", "income": 8200.0, "expense": 3100.0 },
  "...",
  { "month": "2026-03", "income": 9500.0, "expense": 4200.0 }
]
```

Always returns exactly **12 entries** in chronological order. Months with no records have `income: 0` and `expense: 0`.

---

## Testing

```bash
pytest
```

Test files are in `tests/` and cover auth flow, record CRUD, and frontend smoke tests.
