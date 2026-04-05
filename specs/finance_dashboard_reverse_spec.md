# Reverse-Engineered Specification: Finance Dashboard API

> Extracted from source code on 2026-04-05. All observations are grounded in actual code evidence.

---

## Overview

Finance Dashboard is a role-based financial ledger web application. It provides a REST API built with FastAPI that supports income/expense record tracking, monthly/weekly analytics, and user account management. A single-page frontend (`app/static/`) is served directly from the same process. On first startup the system creates a default admin account and optionally seeds sample data.

---

## Architecture Summary

### Technology Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Language | Python | 3.10+ (uses `match`, union types) |
| Framework | FastAPI | 0.115.12 |
| ASGI Server | Uvicorn | 0.34.0 |
| ORM | SQLAlchemy | 2.0.40 (async-style `Mapped`) |
| Database | SQLite (default) / any SQLAlchemy-compatible DB | — |
| Auth Tokens | python-jose (JWT) | 3.4.0 |
| Password Hashing | bcrypt | 4.1.3 |
| Validation | Pydantic | 2.11.3 |

### Module Structure

```
app/
├── main.py            # App factory, lifespan hooks, static routes
├── seed.py            # Optional seed data (demo users + records)
├── core/
│   ├── config.py      # Settings dataclass, env-var driven
│   └── security.py    # JWT creation/decoding, bcrypt hashing
├── db/
│   └── session.py     # SQLAlchemy engine, session factory, init_db
├── models/
│   ├── user.py        # User, UserRole, UserStatus
│   └── record.py      # FinancialRecord, RecordType
├── schemas/
│   ├── auth.py        # Login/token/change-password schemas
│   ├── user.py        # User CRUD schemas
│   ├── record.py      # Record CRUD schemas
│   └── dashboard.py   # Dashboard response schemas
└── api/
    ├── deps.py        # Auth dependencies, role guards
    └── routes/
        ├── auth.py    # /api/v1/auth/*
        ├── users.py   # /api/v1/users/*
        ├── records.py # /api/v1/records/*
        └── dashboard.py # /api/v1/dashboard/*
```

### Data Flow

```
HTTP Request
    │
    └─► FastAPI Router
            │
            ├─► OAuth2PasswordBearer (extract Bearer token)
            │       │
            │       └─► decode_token() → verify JWT type + subject
            │               │
            │               └─► get_current_user() → load User from DB
            │                       │
            │                       └─► require_roles() → enforce role + password-change gate
            │
            └─► Route Handler
                    │
                    └─► SQLAlchemy Session (get_db dependency)
                            │
                            └─► Database (SQLite / Postgres)
```

---

## Data Models

### `users` table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | INTEGER | PK, indexed | Auto-increment |
| `name` | VARCHAR(100) | NOT NULL | |
| `email` | VARCHAR(255) | UNIQUE, indexed, NOT NULL | Stored lowercase |
| `password_hash` | VARCHAR(255) | NOT NULL | bcrypt |
| `role` | ENUM | NOT NULL | `VIEWER`, `ANALYST`, `ADMIN` |
| `status` | ENUM | NOT NULL, default `ACTIVE` | `ACTIVE`, `INACTIVE` |
| `must_change_password` | BOOLEAN | NOT NULL, default `false` | |
| `is_deleted` | BOOLEAN | NOT NULL, default `false` | Soft-delete flag |
| `created_at` | DATETIME | NOT NULL | UTC naive |
| `updated_at` | DATETIME | NOT NULL, auto-updated | UTC naive |
| `last_login` | DATETIME | nullable | Updated on each successful login |

### `financial_records` table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | INTEGER | PK, indexed | Auto-increment |
| `amount` | NUMERIC(12,2) | NOT NULL | Must be > 0 |
| `type` | ENUM | NOT NULL | `INCOME`, `EXPENSE` |
| `category` | VARCHAR(50) | indexed, NOT NULL | |
| `date` | DATE | indexed, NOT NULL | |
| `description` | TEXT | nullable | |
| `created_by` | INTEGER | FK → `users.id`, NOT NULL | |
| `is_deleted` | BOOLEAN | NOT NULL, default `false` | Soft-delete flag |
| `created_at` | DATETIME | NOT NULL | UTC naive |
| `updated_at` | DATETIME | NOT NULL, auto-updated | UTC naive |

---

## Observed Functional Requirements

### Authentication (`/api/v1/auth`)

**OBS-AUTH-001**: Login  
When a POST request is made to `/api/v1/auth/login` with valid email and password, the system shall return an access token, a refresh token, token type `"bearer"`, expiry in seconds, and the authenticated user's profile.

**OBS-AUTH-002**: Login — invalid credentials  
When the email is not found or the password does not match, the system shall return HTTP 401 with detail `"Invalid email or password."`.

**OBS-AUTH-003**: Login — inactive account  
When a valid user with `status = INACTIVE` attempts to log in, the system shall return HTTP 403 with detail `"Account is inactive."`.

**OBS-AUTH-004**: Login — last login update  
When a user logs in successfully, the system shall update the `last_login` timestamp on the user record to the current UTC time.

**OBS-AUTH-005**: Token refresh  
When a POST request is made to `/api/v1/auth/refresh` with a valid refresh token, the system shall return a new access + refresh token pair along with the user profile.

**OBS-AUTH-006**: Get current user  
When a GET request is made to `/api/v1/auth/me` with a valid access token, the system shall return the authenticated user's profile.

**OBS-AUTH-007**: Change password  
When a PUT request is made to `/api/v1/auth/change-password` with the correct current password and a different new password, the system shall hash and store the new password and set `must_change_password = false`.

**OBS-AUTH-008**: Change password — wrong current password  
When the supplied `current_password` does not match the stored hash, the system shall return HTTP 400 with detail `"Current password is incorrect."`.

**OBS-AUTH-009**: Change password — same password  
When the new password is identical to the current password, the system shall return HTTP 400 with detail `"New password must be different from the current password."`.

---

### User Management (`/api/v1/users`) — ADMIN only

**OBS-USR-001**: Create user  
When an ADMIN POSTs to `/api/v1/users`, the system shall create a new user with the provided name, email (normalized to lowercase), hashed password, and role.

**OBS-USR-002**: Create user — forced password change  
When a new user is created with role `ANALYST` or `VIEWER`, the system shall set `must_change_password = true`.

**OBS-USR-003**: Create user — duplicate email  
When a POST to `/api/v1/users` uses an email that already exists (and is not soft-deleted), the system shall return HTTP 400 with detail `"A user with this email already exists."`.

**OBS-USR-004**: List users  
When an ADMIN GETs `/api/v1/users`, the system shall return a paginated list of all non-deleted users ordered by `created_at` ascending. Default page size is 10 (max 100).

**OBS-USR-005**: Reset password  
When an ADMIN POSTs to `/api/v1/users/{user_id}/reset-password`, the system shall hash and set the provided `temporary_password` and set `must_change_password = true` for `ANALYST`/`VIEWER` role users.

**OBS-USR-006**: Reset password — user not found  
When the target user does not exist or is soft-deleted, the system shall return HTTP 404 with detail `"User not found."`.

---

### Financial Records (`/api/v1/records`)

**OBS-REC-001**: List records — ANALYST, ADMIN  
When an authenticated ANALYST or ADMIN GETs `/api/v1/records`, the system shall return a paginated list of active (non-deleted) records. Default page is 1, default limit is 20 (max 100).

**OBS-REC-002**: List records — filtering  
The system shall support the following independent query filters on the list endpoint:
- `type` — exact match (`INCOME` or `EXPENSE`)
- `category` — exact match (trimmed)
- `description` — case-insensitive partial match (ILIKE)
- `date_from` / `date_to` — inclusive date range
- `amount_min` / `amount_max` — inclusive amount range (≥ 0)

**OBS-REC-003**: List records — sorting  
The system shall support sorting by `date`, `amount`, `category`, or `created_at` in `asc` or `desc` order. Default is `date desc`. A secondary sort on `id desc` is always applied.

**OBS-REC-004**: Get single record — ANALYST, ADMIN  
When an authenticated ANALYST or ADMIN GETs `/api/v1/records/{record_id}`, the system shall return the record if it exists and is not soft-deleted, otherwise HTTP 404.

**OBS-REC-005**: Create record — ADMIN  
When an ADMIN POSTs to `/api/v1/records`, the system shall create a record and set `created_by` to the requesting admin's user ID.

**OBS-REC-006**: Full update — ADMIN  
When an ADMIN PUTs `/api/v1/records/{record_id}`, the system shall replace all mutable fields of the record.

**OBS-REC-007**: Partial update — ADMIN  
When an ADMIN PATCHes `/api/v1/records/{record_id}`, the system shall update only the provided fields. Omitted fields retain their existing values. `description` may be explicitly set to `null` if included in the request.

**OBS-REC-008**: Delete record — ADMIN  
When an ADMIN DELETEs `/api/v1/records/{record_id}`, the system shall soft-delete the record (set `is_deleted = true`) and return HTTP 204. The record is hidden from all subsequent responses but retained in the database.

---

### Dashboard (`/api/v1/dashboard`) — All roles

**OBS-DASH-001**: Summary  
When any authenticated user GETs `/api/v1/dashboard/summary`, the system shall return:
- `welcome` — personalized greeting using the user's name
- `role` — the user's role string
- `total_income` — sum of all active INCOME records
- `total_expense` — sum of all active EXPENSE records
- `net_balance` — income minus expense
- `record_count` — count of active records
- `recent_records` — the 5 most recent active records (ordered by date desc, id desc)
- `category_totals` — per-category breakdown of income, expense, and net, sorted alphabetically

**OBS-DASH-002**: Monthly chart  
When any authenticated user GETs `/api/v1/dashboard/monthly`, the system shall return exactly 12 entries (one per calendar month) covering the last 12 months in chronological order. Months with no records shall have `income: 0` and `expense: 0`. Month labels are `"YYYY-MM"` strings.

**OBS-DASH-003**: Weekly chart  
When any authenticated user GETs `/api/v1/dashboard/weekly`, the system shall return exactly 12 entries covering the last 12 ISO weeks in chronological order (oldest first). Weeks with no records shall have `income: 0` and `expense: 0`. Week labels use ISO-8601 format `"YYYY-Www"`.

---

### Health Check

**OBS-SYS-001**: Health endpoint  
The system shall expose `GET /health` (unauthenticated) that returns `{"status": "ok"}` when the server is running.

---

## Observed Non-Functional Requirements

### Security

| Aspect | Observed Behavior |
|--------|------------------|
| Password hashing | bcrypt with auto-generated salt (via `bcrypt.gensalt()`) |
| JWT algorithm | HS256 (configurable via `ALGORITHM` env var) |
| Access token lifetime | 30 minutes (default; configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`) |
| Refresh token lifetime | 7 days (default; configurable via `REFRESH_TOKEN_EXPIRE_DAYS`) |
| Token type validation | Tokens carry a `type` claim (`"access"` / `"refresh"`); wrong type → rejected |
| Email normalization | Emails are lowercased and trimmed before storage and lookup |
| Default secret key | Insecure default `"your-super-secret-key-change-this-in-production"`; logged as `WARNING` at startup if unchanged |
| CORS | Configurable via `ALLOWED_ORIGINS` env var; defaults to `localhost:3000`, `localhost:8000`, `localhost:8080`; credentials allowed |
| Soft-delete | Deleted users and records are excluded from all queries via `is_deleted.is_(False)` |

### Role-Based Access Control (RBAC)

| Endpoint Group | VIEWER | ANALYST | ADMIN |
|----------------|--------|---------|-------|
| `GET /dashboard/*` | ✓ | ✓ | ✓ |
| `GET /records` / `GET /records/{id}` | ✗ | ✓ | ✓ |
| `POST/PUT/PATCH/DELETE /records` | ✗ | ✗ | ✓ |
| `GET/POST /users`, `POST /users/{id}/reset-password` | ✗ | ✗ | ✓ |
| `GET /auth/me`, `PUT /auth/change-password` | ✓ | ✓ | ✓ |

### Password-Change Gate

While a user's `must_change_password` flag is `true` and their role is `ANALYST` or `VIEWER`, the system shall return HTTP 403 with `"Password change required before accessing this resource."` for all endpoints except `GET /auth/me`, `PUT /auth/change-password`, and `POST /auth/refresh`.

### Validation

| Field | Constraints |
|-------|------------|
| `UserCreate.name` | min 2, max 100 chars |
| `UserCreate.email` | min 5, max 255 chars; must contain `@` |
| `UserCreate.password` | min 8, max 128 chars |
| `LoginRequest.password` | min 6, max 128 chars |
| `RecordCreate.amount` | must be > 0 |
| `RecordCreate.category` | min 2, max 50 chars |
| `RecordCreate.description` | max 1000 chars |
| `FinancialRecord.amount` | stored as `NUMERIC(12,2)` |

### Configuration (Environment Variables)

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./finance_dashboard.db` | SQLAlchemy connection string |
| `SECRET_KEY` | `your-super-secret-key-change-this-in-production` | JWT signing key |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token TTL |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token TTL |
| `APP_NAME` | `Finance Dashboard API` | OpenAPI title |
| `DEBUG` | `false` | FastAPI debug mode |
| `LOG_LEVEL` | `info` | Uvicorn log level |
| `ALLOWED_ORIGINS` | `http://localhost:3000,...` | CORS allowed origins (comma-separated) |
| `DEFAULT_ADMIN_NAME` | `System Administrator` | Bootstrap admin's display name |
| `DEFAULT_ADMIN_EMAIL` | `admin@company.com` | Bootstrap admin's email |
| `DEFAULT_ADMIN_PASSWORD` | `admin123` | Bootstrap admin's password |
| `ENABLE_SEED_DATA` | `true` | Creates demo analyst/viewer + sample records on startup |

### Performance / Pagination

- Pagination is 1-based (`page` starts at 1)
- Records list: default 20 per page, max 100
- Users list: default 10 per page, max 100
- Dashboard `recent_records`: fixed at 5 most recent
- Monthly chart: always exactly 12 months; monthly aggregation done in Python to avoid DB-specific date functions
- Weekly chart: always exactly 12 ISO weeks; aggregated in Python

### Error Handling

| HTTP Code | Conditions |
|-----------|-----------|
| 400 | Duplicate email on create, wrong current password, same new password |
| 401 | Invalid/expired token, invalid credentials, refresh token for deleted user |
| 403 | Inactive account, wrong role, password change required |
| 404 | Record or user not found (or soft-deleted) |
| 422 | Pydantic validation failure (FastAPI default) |

---

## Inferred Acceptance Criteria

### AC-001: First-login password change enforcement
Given an ANALYST or VIEWER account with `must_change_password = true`  
When the user authenticates and calls any protected endpoint other than `/auth/change-password` or `/auth/me`  
Then the system shall return HTTP 403 with `"Password change required before accessing this resource."`

### AC-002: Soft-delete isolation
Given a financial record that has been soft-deleted  
When any user calls `GET /records`, `GET /records/{id}`, or `GET /dashboard/summary`  
Then the deleted record shall not appear in any response body  

### AC-003: Admin bootstrap idempotency
Given the system starts and the admin email already exists in the database  
When `ensure_default_admin()` runs  
Then no duplicate admin user shall be created  

### AC-004: Role-revenue isolation
Given a VIEWER user who has changed their password  
When the user calls `GET /records`  
Then the system shall return HTTP 403 (VIEWER role excluded from records)  

### AC-005: Partial update field isolation
Given an existing financial record  
When an ADMIN sends `PATCH /records/{id}` with only `amount` specified  
Then only the `amount` field shall change; all other fields retain their previous values  

---

## Uncertainties and Questions

- [ ] **User deactivation**: `UserStatus.INACTIVE` is defined and checked on login/request, but no endpoint to set a user's status to `INACTIVE` was found. `UserStatusUpdate` schema exists in `schemas/user.py` but no route uses it. Is there a missing endpoint?
- [ ] **User deletion**: `is_deleted` flag exists on users but no endpoint to soft-delete a user was found. Is this intentional?
- [ ] **Record `created_by` visibility**: `RecordResponse` exposes `created_by` (admin user ID). Is this intentional, or should it be hidden from ANALYST/VIEWER?
- [ ] **Frontend**: A static SPA lives at `app/static/` (`index.html`, `app.js`, `styles.css`). Its route mounting was not observed in `main.py` (only `/health` is explicitly registered). The static file serving mechanism needs confirmation.
- [ ] **Seed data categories**: The seed data uses several specific categories (`Enterprise Sales`, `Consulting`, `Operations`, etc.). Are these the only valid categories, or is the category field free-text?
- [ ] **Concurrency**: The SQLAlchemy session is synchronous (`SessionLocal`) injected into async route handlers. Under high load this will block the event loop. Is async SQLAlchemy (`AsyncSession`) planned?
- [ ] **Token revocation**: No token blacklist or revocation mechanism was observed. Refresh tokens remain valid for 7 days even after a password change.
- [ ] **Rate limiting**: No rate-limiting middleware was observed on any endpoint, including login.
- [ ] **`WeeklyBarPoint` schema**: Defined in `schemas/dashboard.py` and used in `GET /dashboard/weekly`, but was not present in the initial route file scan — confirmed at line 188 of `dashboard.py`.

---

## Recommendations

1. **Security — Default credentials**: Default `SECRET_KEY`, `DEFAULT_ADMIN_PASSWORD` (`admin123`), and seed user passwords (`analyst123`, `viewer123`) are hardcoded insecure defaults. Enforce non-default values before allowing production deployment.
2. **Security — Rate limiting**: The `/api/v1/auth/login` endpoint has no rate limiting. A brute-force attack is trivially possible. Add `slowapi` or similar middleware.
3. **Security — Token revocation**: Password changes do not invalidate outstanding refresh tokens. Consider storing a per-user token version or using a short-lived token store.
4. **Missing endpoint**: `UserStatusUpdate` schema is defined but unused. If deactivating users is a business requirement, the corresponding `PATCH /users/{user_id}/status` endpoint is missing.
5. **Missing endpoint**: No user soft-delete endpoint exists despite the `is_deleted` field on `User`.
6. **Async DB sessions**: Sync SQLAlchemy sessions inside async FastAPI handlers will block the event loop under concurrent load. Migrate to `AsyncSession` with `asyncpg` or similar.
7. **Pagination `pages` edge case**: When `total = 0`, `pages` is set to `0`, and `has_prev` is always `false`. Consistent behavior, but document in API spec.
8. **`created_by` field exposure**: `RecordResponse.created_by` exposes an internal admin user ID to lower-privilege roles. Review whether this is intentional.
