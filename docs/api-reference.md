# API Reference

## Base URL and Format

- Base path: `/api/v1`
- Content type: `application/json`
- Protected endpoints require `Authorization: Bearer <access_token>`

## Authentication Rules

- Access tokens default to 30 minutes.
- Refresh tokens default to 7 days.
- Tokens are invalidated when a user's `token_version` changes.
- Inactive users receive `403` on login refresh and protected access.
- `ANALYST` and `VIEWER` users with `must_change_password=true` receive `403` on role-protected routes until they change their password.

## Common Response Shapes

### User object

```json
{
  "id": 1,
  "name": "System Administrator",
  "email": "admin@company.com",
  "role": "ADMIN",
  "status": "ACTIVE",
  "must_change_password": false,
  "created_at": "2026-04-05T09:00:00",
  "last_login": "2026-04-05T10:15:00"
}
```

### Token response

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
    "created_at": "2026-04-05T09:00:00",
    "last_login": "2026-04-05T10:15:00"
  }
}
```

### Paginated list response

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "limit": 20,
  "pages": 0,
  "has_next": false,
  "has_prev": false
}
```

## Authentication Endpoints

### `POST /auth/login`

Authenticate with email and password.

**Request**

```json
{
  "email": "admin@company.com",
  "password": "admin123"
}
```

**Success**

- `200 OK`
- returns a token response

**Important behavior**

- normalizes the email to lowercase
- updates `last_login`
- returns `401` for invalid credentials
- returns `403` for inactive accounts

### `POST /auth/refresh`

Exchange a refresh token for a fresh token pair.

**Request**

```json
{
  "refresh_token": "<jwt>"
}
```

**Success**

- `200 OK`
- returns a token response

**Failure cases**

- `401 Invalid refresh token.`
- `401 User no longer exists.`
- `401 Refresh token has been invalidated.`
- `403 Account is inactive.`

### `GET /auth/me`

Return the authenticated user profile.

**Authorization**

- any authenticated role

**Success**

- `200 OK`
- returns a user object

### `PUT /auth/change-password`

Change the current user's password.

**Request**

```json
{
  "current_password": "TempPass123!",
  "new_password": "NewSecurePass123!"
}
```

**Success**

- `200 OK`
- returns the updated user object

**Important behavior**

- clears `must_change_password`
- increments `token_version`
- invalidates older tokens

**Failure cases**

- `400 Current password is incorrect.`
- `400 New password must be different from the current password.`

## User Management Endpoints

All user-management routes are admin-only.

### `POST /users`

Create a user account.

**Authorization**

- `ADMIN`

**Request**

```json
{
  "name": "Jane Analyst",
  "email": "jane@company.com",
  "password": "TempPass123!",
  "role": "ANALYST"
}
```

**Success**

- `201 Created`
- returns a user object

**Important behavior**

- normalizes the email to lowercase
- sets `status` to `ACTIVE`
- sets `must_change_password=true` for `ANALYST` and `VIEWER`

**Failure cases**

- `400 A user with this email already exists.`

### `GET /users`

List non-deleted users.

**Authorization**

- `ADMIN`

**Query parameters**

| Name | Type | Default | Notes |
|------|------|---------|-------|
| `page` | integer | `1` | 1-based |
| `limit` | integer | `10` | max `100` |

**Success**

- `200 OK`
- returns a paginated user list ordered by `created_at ASC`

### `POST /users/{user_id}/reset-password`

Reset a user's password to a temporary value.

**Authorization**

- `ADMIN`

**Request**

```json
{
  "temporary_password": "ResetPass123!"
}
```

**Success**

- `200 OK`
- returns the updated user object

**Important behavior**

- increments `token_version`
- invalidates existing sessions
- sets `must_change_password=true` for analysts and viewers

**Failure cases**

- `404 User not found.`

### `PATCH /users/{user_id}/status`

Activate or deactivate a user account.

**Authorization**

- `ADMIN`

**Request**

```json
{
  "status": "INACTIVE"
}
```

**Success**

- `200 OK`
- returns the updated user object

**Important behavior**

- increments `token_version` when setting `INACTIVE`
- blocks an admin from deactivating their own account

**Failure cases**

- `400 You cannot deactivate your own account.`
- `404 User not found.`

### `DELETE /users/{user_id}`

Soft-delete a user account.

**Authorization**

- `ADMIN`

**Success**

- `204 No Content`

**Important behavior**

- sets `is_deleted=true`
- blocks an admin from deleting their own account

**Failure cases**

- `400 You cannot delete your own account.`
- `404 User not found.`

## Record Endpoints

### Record object

```json
{
  "id": 10,
  "amount": "125000.00",
  "type": "INCOME",
  "category": "Enterprise Sales",
  "date": "2026-04-01",
  "description": "Annual contract",
  "created_by": 1,
  "created_at": "2026-04-01T09:00:00",
  "updated_at": "2026-04-01T09:00:00"
}
```

### `GET /records`

List active financial records.

**Authorization**

- `ADMIN`
- `ANALYST`

**Query parameters**

| Name | Type | Default | Notes |
|------|------|---------|-------|
| `page` | integer | `1` | 1-based |
| `limit` | integer | `20` | max `100` |
| `sort_by` | enum | `date` | `date`, `amount`, `category`, `created_at` |
| `sort_order` | enum | `desc` | `asc`, `desc` |
| `type` | enum | none | `INCOME`, `EXPENSE` |
| `category` | string | none | exact match after trim |
| `description` | string | none | case-insensitive partial match |
| `date_from` | date | none | inclusive lower bound |
| `date_to` | date | none | inclusive upper bound |
| `amount_min` | number | none | inclusive lower bound, `>= 0` |
| `amount_max` | number | none | inclusive upper bound, `>= 0` |

**Success**

- `200 OK`
- returns a paginated record list

**Sorting details**

- the selected sort field is primary
- `id DESC` is always added as a secondary sort

### `GET /records/{record_id}`

Return one active record.

**Authorization**

- `ADMIN`
- `ANALYST`

**Success**

- `200 OK`
- returns a record object

**Failure cases**

- `404 Record not found.`

### `POST /records`

Create a record.

**Authorization**

- `ADMIN`

**Request**

```json
{
  "amount": "43000.00",
  "type": "EXPENSE",
  "category": "Operations",
  "date": "2026-04-02",
  "description": "Platform and staffing"
}
```

**Success**

- `201 Created`
- returns the created record

**Important behavior**

- trims category and description
- stores `created_by` from the authenticated admin

### `PUT /records/{record_id}`

Replace all mutable fields on a record.

**Authorization**

- `ADMIN`

**Success**

- `200 OK`
- returns the updated record

**Failure cases**

- `404 Record not found.`

### `PATCH /records/{record_id}`

Update selected fields on a record.

**Authorization**

- `ADMIN`

**Important behavior**

- only updates fields included in the request
- lets clients explicitly clear `description` by sending `"description": null`

**Success**

- `200 OK`
- returns the updated record

**Failure cases**

- `404 Record not found.`

### `DELETE /records/{record_id}`

Soft-delete a record.

**Authorization**

- `ADMIN`

**Success**

- `204 No Content`

**Important behavior**

- sets `is_deleted=true`
- hides the record from subsequent list, detail, and dashboard queries

**Failure cases**

- `404 Record not found.`

## Dashboard Endpoints

All dashboard routes are available to all authenticated roles after password-rotation requirements are satisfied.

### `GET /dashboard/summary`

Return top-level dashboard data.

**Success**

- `200 OK`

**Response**

```json
{
  "welcome": "Welcome, System Administrator",
  "role": "ADMIN",
  "total_income": "130000.00",
  "total_expense": "43000.00",
  "net_balance": "87000.00",
  "record_count": 2,
  "recent_records": [
    {
      "id": 2,
      "amount": "43000.00",
      "type": "EXPENSE",
      "category": "Operations",
      "date": "2026-04-02",
      "description": "Platform and staffing"
    }
  ],
  "category_totals": [
    {
      "category": "Enterprise Sales",
      "income": "130000.00",
      "expense": "0",
      "net": "130000.00"
    }
  ]
}
```

### `GET /dashboard/monthly`

Return monthly income and expense totals for the last 12 months.

**Success**

- `200 OK`
- returns exactly 12 items in chronological order

**Response**

```json
[
  { "month": "2025-05", "income": 0.0, "expense": 0.0 },
  { "month": "2026-04", "income": 130000.0, "expense": 43000.0 }
]
```

### `GET /dashboard/weekly`

Return weekly income and expense totals for the last 12 ISO weeks.

**Success**

- `200 OK`
- returns 12 week buckets in chronological order, with zero-filled gaps

**Response**

```json
[
  { "week": "2026-W13", "income": 0.0, "expense": 0.0 },
  { "week": "2026-W14", "income": 130000.0, "expense": 43000.0 }
]
```

## System Endpoint

### `GET /health`

Unauthenticated health check.

**Success**

```json
{
  "status": "ok"
}
```

## Error Handling Summary

Common API error patterns:

| Status | Meaning |
|------|---------|
| `400` | Validation failure or business rule violation |
| `401` | Missing, invalid, expired, or invalidated credentials |
| `403` | Authenticated but not allowed, inactive account, or password change required |
| `404` | Resource not found or soft-deleted |
| `422` | FastAPI request validation error |

## Frontend Integration Notes

The SPA in `app/static/app.js` relies on these API behaviors:

- a `401` may be recoverable with `/auth/refresh`
- a password reset or password change invalidates older tokens
- dashboard summary and monthly endpoints are loaded in parallel on app start
- the records screen always requests `sort_by=date&sort_order=desc`
- the current SPA does not call `/dashboard/weekly`, `PATCH /records/{id}`, or `DELETE /users/{id}` yet, even though the backend supports them
