import argparse
import asyncio
from pathlib import Path
import sys

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.security import get_password_hash  # noqa: E402
from app.db.session import AsyncSessionLocal, init_db  # noqa: E402
from app.models import User, UserRole, UserStatus  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create the initial admin user.")
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    return parser.parse_args()


async def _create_admin(name: str, email: str, password: str) -> int:
    await init_db()
    async with AsyncSessionLocal() as db:
        email = email.strip().lower()
        existing_user = await db.scalar(
            select(User).where(User.email == email, User.is_deleted.is_(False))
        )
        if existing_user is not None:
            print(f"Admin user already exists for {email}.")
            return 0

        admin_user = User(
            name=name.strip(),
            email=email,
            password_hash=get_password_hash(password),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            must_change_password=False,
        )
        db.add(admin_user)
        await db.commit()
        print(f"Admin user created for {email}.")
        return 0


def main() -> int:
    args = parse_args()
    return asyncio.run(_create_admin(args.name, args.email, args.password))


if __name__ == "__main__":
    raise SystemExit(main())
