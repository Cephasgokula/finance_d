# Finance Dashboard Documentation

This documentation set describes the Finance Dashboard as it exists in the codebase on 2026-04-05. It combines:

- the implemented backend and frontend in `app/`
- the automated behavior covered by `tests/`
- the design intent described in `Finance_Dashboard_Requirements.pdf`
- the UI direction described in `Finance_Dashboard_UXUI_Design.pdf`

Use these guides in the following order:

- [`architecture-overview.md`](./architecture-overview.md): system structure, request flow, data model, configuration, and deployment notes
- [`api-reference.md`](./api-reference.md): endpoint-by-endpoint reference for authentication, users, records, dashboard, and health
- [`ux-guidelines.md`](./ux-guidelines.md): role-based UX rules, page behavior, visual language, accessibility guidance, and known implementation gaps

## Project Summary

Finance Dashboard is a FastAPI application with a vanilla JavaScript single-page frontend. It supports:

- JWT-based authentication with access and refresh tokens
- role-based access control for `ADMIN`, `ANALYST`, and `VIEWER`
- forced password rotation for non-admin temporary accounts
- financial record CRUD for admins and read/search access for analysts
- dashboard summaries and time-series analytics for all authenticated roles
- admin-managed user creation, password resets, status changes, and soft deletion

## Primary User Roles

| Role | Dashboard | Records | User Management |
|------|-----------|---------|-----------------|
| `VIEWER` | Summary and analytics | No access | No access |
| `ANALYST` | Summary and analytics | Read, search, filter, paginate | No access |
| `ADMIN` | Summary and analytics | Full CRUD | Create, reset password, change status, soft-delete |

## Documentation Notes

- Architecture and API sections describe the implemented system.
- UX guidance distinguishes between:
  - current behavior in `app/static/`
  - design intent from the UX PDF where it goes beyond the current frontend
- Where the PDFs and code differ, the docs call that out directly so you can use them for both onboarding and future planning.
