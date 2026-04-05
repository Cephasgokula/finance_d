# Architecture Overview

## System Purpose

Finance Dashboard is a role-based financial operations system. It lets admins manage users and financial records, gives analysts read/search access to the ledger, and gives viewers dashboard access only.

The project is implemented as one FastAPI service that:

- exposes JSON APIs under `/api/v1`
- serves the SPA shell at `/`
- serves static assets from `/static/styles.css` and `/static/app.js`
- initializes the database and seed accounts during application startup

## Technology Stack

| Layer | Implementation |
|------|----------------|
| Language | Python 3.12 runtime in this workspace, Python 3.10+ compatible code style |
| Web framework | FastAPI `0.115.12` |
| ASGI server | Uvicorn `0.34.0` |
| ORM | SQLAlchemy `2.0.40` with async sessions |
| Default database | SQLite via `aiosqlite` |
| Optional database path | PostgreSQL URLs are rewritten to `postgresql+asyncpg://` in the DB session layer |
| Validation | Pydantic `2.11.3` |
| Auth | JWT via `python-jose` |
| Password hashing | `bcrypt` |
| Frontend | Vanilla HTML, CSS, and JavaScript |
| Tests | `pytest`, `httpx`, `anyio` |

## Repository Structure

```text
app/
  api/
    deps.py              # auth + RBAC dependencies
    routes/
      auth.py            # login, refresh, me, change-password
      dashboard.py       # summary, monthly, weekly
      records.py         # list, detail, create, update, patch, delete
      users.py           # create, list, reset password, status, delete
  core/
    config.py            # env loading and Settings
    security.py          # password hashing and JWT helpers
  db/
    session.py           # engine, session factory, init_db
  models/
    user.py              # User, UserRole, UserStatus
    record.py            # FinancialRecord, RecordType
  schemas/
    auth.py              # auth request/response models
    dashboard.py         # dashboard response models
    record.py            # record request/response models
    user.py              # user request/response models
  static/
    index.html           # SPA shell
    app.js               # SPA state, routing, rendering, API client
    styles.css           # visual system and responsive layout
  main.py                # app factory, startup lifecycle, static routes
  seed.py                # demo users and sample records
scripts/
  create_admin.py        # admin bootstrap helper
tests/
  conftest.py
  test_auth_flow.py
  test_frontend.py
  test_records.py
specs/
  finance_dashboard_reverse_spec.md
```

## Runtime Architecture

### High-level shape

```text
Browser SPA
  -> FastAPI route handlers
  -> dependency-based auth and role checks
  -> SQLAlchemy async session
  -> SQLite by default
```

### Request lifecycle

1. The browser loads `/`, which returns `app/static/index.html`.
2. The SPA calls JSON endpoints under `/api/v1/...`.
3. Protected endpoints use `OAuth2PasswordBearer` to read the `Authorization: Bearer <token>` header.
4. `get_current_user()` decodes the JWT, validates token type and `token_version`, and loads the user record.
5. Role dependencies such as `viewer_required`, `analyst_required`, and `admin_required` enforce authorization.
6. For `ANALYST` and `VIEWER`, `enforce_password_change_requirement()` blocks most routes until the temporary password is replaced.
7. Route handlers run database queries through an async SQLAlchemy session and serialize results with Pydantic schemas.

## Application Startup

The FastAPI lifespan in `app/main.py` performs four startup tasks:

1. Warn if `SECRET_KEY` still uses the insecure default.
2. Run `init_db()` to create tables and apply a SQLite compatibility migration for `token_version`.
3. Create the default admin account if it does not exist.
4. Seed analyst/viewer demo users and sample financial records when `ENABLE_SEED_DATA=true`.

This makes local startup self-bootstrapping. A fresh database becomes usable without running migrations manually.

## Configuration Model

`app/core/config.py` reads `.env` manually, then builds a cached `Settings` dataclass.

### Important settings

| Variable | Default | Purpose |
|---------|---------|---------|
| `DATABASE_URL` | `sqlite:///./finance_dashboard.db` | Database connection string |
| `SECRET_KEY` | insecure placeholder | JWT signing secret |
| `ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `APP_NAME` | `Finance Dashboard API` | FastAPI application title |
| `DEBUG` | `false` | FastAPI debug flag |
| `LOG_LEVEL` | `info` | Server log level |
| `ALLOWED_ORIGINS` | localhost list | CORS allowlist |
| `DEFAULT_ADMIN_NAME` | `System Administrator` | Bootstrap admin display name |
| `DEFAULT_ADMIN_EMAIL` | `admin@company.com` | Bootstrap admin email |
| `DEFAULT_ADMIN_PASSWORD` | `admin123` | Bootstrap admin password |
| `ENABLE_SEED_DATA` | `true` | Enables demo user and record seeding |

## Authentication and Session Design

### Token model

The security layer creates two JWT types:

- access tokens for API access
- refresh tokens for token rotation

Each token includes:

- `sub`: user ID
- `type`: `access` or `refresh`
- `ver`: user `token_version`
- `iat`: issued-at timestamp
- `exp`: expiration timestamp

### Token invalidation

The app invalidates all older tokens for a user by incrementing `token_version`. This happens when:

- a user changes their own password
- an admin resets a user's password
- an admin deactivates a user

Because both access and refresh tokens carry the version, existing sessions are rejected after these events.

### Password-change gate

New `ANALYST` and `VIEWER` users receive `must_change_password=true`. Until they change that temporary password:

- they can log in
- they can call `/api/v1/auth/me`
- they can call `/api/v1/auth/change-password`
- they can refresh tokens
- they cannot access dashboard, records, or user-management resources

This gate is enforced centrally in `app/api/deps.py`, not duplicated in each route.

## Authorization Model

| Area | VIEWER | ANALYST | ADMIN |
|------|--------|---------|-------|
| `GET /api/v1/auth/me` | Yes | Yes | Yes |
| `PUT /api/v1/auth/change-password` | Yes | Yes | Yes |
| Dashboard endpoints | Yes | Yes | Yes |
| Record list/detail | No | Yes | Yes |
| Record create/update/delete | No | No | Yes |
| User management | No | No | Yes |

The frontend matches this by hiding inaccessible routes from navigation and redirecting invalid hash routes back to the dashboard.

## Data Model

### `users`

| Field | Type | Notes |
|------|------|-------|
| `id` | integer | Primary key |
| `name` | string(100) | Required |
| `email` | string(255) | Unique, indexed, normalized to lowercase |
| `password_hash` | string(255) | `bcrypt` hash |
| `role` | enum | `VIEWER`, `ANALYST`, `ADMIN` |
| `status` | enum | `ACTIVE`, `INACTIVE` |
| `token_version` | integer | Session invalidation counter, default `1` |
| `must_change_password` | boolean | First-login gate for non-admin temp accounts |
| `is_deleted` | boolean | Soft-delete flag |
| `created_at` | datetime | UTC naive timestamp |
| `updated_at` | datetime | Auto-updated UTC naive timestamp |
| `last_login` | datetime or null | Updated on successful login |

### `financial_records`

| Field | Type | Notes |
|------|------|-------|
| `id` | integer | Primary key |
| `amount` | numeric(12,2) | Must be greater than `0` at schema level |
| `type` | enum | `INCOME` or `EXPENSE` |
| `category` | string(50) | Indexed |
| `date` | date | Indexed |
| `description` | text nullable | Optional free text |
| `created_by` | integer | Foreign key to `users.id` |
| `is_deleted` | boolean | Soft-delete flag |
| `created_at` | datetime | UTC naive timestamp |
| `updated_at` | datetime | Auto-updated UTC naive timestamp |

## Analytics Design

The dashboard layer computes aggregates from active records only (`is_deleted = false`).

### Summary

`GET /api/v1/dashboard/summary` returns:

- total income
- total expense
- net balance
- record count
- the five most recent records
- category-level income, expense, and net totals

### Monthly series

`GET /api/v1/dashboard/monthly` returns exactly 12 monthly buckets in chronological order. Missing months are filled with zeros in Python.

### Weekly series

`GET /api/v1/dashboard/weekly` returns the last 12 ISO week buckets. The backend supports this endpoint even though the current SPA only renders the monthly chart.

## Frontend Architecture

The frontend is a small, framework-free SPA:

- `index.html` provides the screen containers, modals, and forms
- `app.js` manages session state, hash routing, rendering, and API requests
- `styles.css` defines the visual system and responsive layout

### Frontend state model

`app/static/app.js` stores:

- access token and refresh token
- current user profile
- dashboard payloads
- paginated users and records data
- record filter state
- current route
- modal state for password resets and record editing

### Session behavior

The SPA stores session data in `localStorage` under `finance_dashboard_session`. On `401` responses it attempts one refresh-token exchange before logging the user out and returning to the auth view.

## Testing Strategy

The automated tests use an isolated SQLite database per run and disable seed data.

### Covered behaviors

- bootstrap admin login
- admin-created users with forced password change
- password-change gate enforcement
- token invalidation after password changes and resets
- inactive-user refresh blocking
- record CRUD and dashboard aggregate updates
- record filtering
- static frontend asset serving

### Not heavily covered

- full frontend browser interactions
- weekly dashboard endpoint behavior
- admin user delete/status UX from the SPA
- PostgreSQL-specific runtime behavior

## Deployment Notes

### Local development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

### Production considerations

Before production deployment:

- replace the default `SECRET_KEY`
- move from SQLite to PostgreSQL if you need multi-user durability and stronger production concurrency
- place the app behind a production ASGI stack and reverse proxy
- review CORS origins and admin bootstrap credentials
- disable demo seed data unless you explicitly want it
