import os
import tempfile

TEST_DIR = tempfile.mkdtemp(prefix="finance-dashboard-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DIR}/test.db"
os.environ["DEFAULT_ADMIN_NAME"] = "System Administrator"
os.environ["DEFAULT_ADMIN_EMAIL"] = "admin@company.com"
os.environ["DEFAULT_ADMIN_PASSWORD"] = "admin123"
os.environ["ENABLE_SEED_DATA"] = "false"

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.session import Base, engine, init_db
from app.main import app, ensure_default_admin


@pytest.fixture
def anyio_backend():
    """Pin all async tests to asyncio; aiosqlite is not trio-compatible."""
    return "asyncio"


@pytest.fixture(autouse=True)
async def reset_database():
    await init_db()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await ensure_default_admin()
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as test_client:
        yield test_client
