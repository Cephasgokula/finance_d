from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select

from app.api.routes import auth, dashboard, records, users
from app.core.config import get_settings
from app.core.security import get_password_hash
from app.db.session import AsyncSessionLocal, init_db
from app.models import User, UserRole, UserStatus
from app.seed import ensure_seed_data

settings = get_settings()
STATIC_DIR = Path(__file__).resolve().parent / "static"


async def ensure_default_admin() -> None:
    async with AsyncSessionLocal() as db:
        admin_email = settings.default_admin_email.strip().lower()
        existing_admin = await db.scalar(
            select(User).where(User.email == admin_email, User.is_deleted.is_(False))
        )
        if existing_admin is not None:
            return

        admin_user = User(
            name=settings.default_admin_name.strip(),
            email=admin_email,
            password_hash=get_password_hash(settings.default_admin_password),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            must_change_password=False,
        )
        db.add(admin_user)
        await db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    import logging
    _logger = logging.getLogger("app.startup")
    if settings.secret_key == "your-super-secret-key-change-this-in-production":
        _logger.warning(
            "SECRET_KEY is set to the insecure default. "
            "Set the SECRET_KEY environment variable before deploying."
        )
    await init_db()
    await ensure_default_admin()
    async with AsyncSessionLocal() as db:
        await ensure_seed_data(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description=(
            "REST API for the **Finance Dashboard** — a role-based financial ledger "
            "supporting income/expense tracking, monthly analytics, and user management.\n\n"
            "## Authentication\n"
            "All protected endpoints require a **Bearer token** obtained from `POST /api/v1/auth/login`.\n\n"
            "## Roles\n"
            "| Role | Access |\n"
            "|------|--------|\n"
            "| `ADMIN` | Full access — create/edit/delete records and manage users |\n"
            "| `ANALYST` | Read-only access to records and dashboard |\n"
            "| `VIEWER` | Dashboard summary only |\n\n"
            "## Notes\n"
            "- Deleted records are soft-deleted and excluded from all responses.\n"
            "- ANALYST and VIEWER accounts must change their temporary password on first login.\n"
        ),
        version="1.0.0",
        openapi_tags=[
            {
                "name": "Authentication",
                "description": "Login, token refresh, current user info, and password management.",
            },
            {
                "name": "Records",
                "description": "Create, read, update, and soft-delete financial records. Supports filtering and pagination.",
            },
            {
                "name": "Users",
                "description": "Admin-only user management — create accounts and reset passwords.",
            },
            {
                "name": "Dashboard",
                "description": "Aggregated financial summaries and monthly income/expense breakdown.",
            },
        ],
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(users.router, prefix="/api/v1")
    app.include_router(records.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1")

    @app.get("/health", summary="Health check", tags=["Health"])
    async def health() -> dict:
        """Returns `{"status": "ok"}` when the server is running."""
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    async def index() -> HTMLResponse:
        return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))

    @app.get("/static/styles.css", include_in_schema=False)
    async def styles() -> Response:
        return Response(
            content=(STATIC_DIR / "styles.css").read_text(encoding="utf-8"),
            media_type="text/css",
        )

    @app.get("/static/app.js", include_in_schema=False)
    async def app_js() -> Response:
        return Response(
            content=(STATIC_DIR / "app.js").read_text(encoding="utf-8"),
            media_type="application/javascript",
        )

    return app


app = create_app()
