"""
Bootstrap CLI: create the first admin user from environment variables.

Usage:
    ADMIN_USERNAME=admin ADMIN_PASSWORD=securepass \
    uv run --directory backend python -m app.scripts.create_admin

Behavior:
    - If users table is empty: creates user with is_admin=True, exits 0.
    - If users table already has rows: prints a warning and exits 1 (no changes made).
    - ADMIN_USERNAME defaults to "admin" if not set.
    - ADMIN_PASSWORD must be set (no default -- fail loudly if missing).
"""
import os
import sys
from datetime import datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, User
from app.auth.password import get_password_hash

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/personalsearch.db")


def main() -> None:
    admin_username = os.getenv("ADMIN_USERNAME", "admin")
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    if not admin_password:
        print("ERROR: ADMIN_PASSWORD environment variable must be set.", file=sys.stderr)
        sys.exit(2)

    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
    # Ensure tables exist (idempotent -- no-op if already migrated by alembic)
    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(bind=engine)
    with Session() as session:
        existing = session.execute(select(User)).first()
        if existing is not None:
            print(
                "Users table already has rows. Skipping bootstrap to avoid accidental overwrites.\n"
                "Create additional users via POST /api/admin/users.",
                file=sys.stderr,
            )
            sys.exit(1)

        user = User(
            username=admin_username,
            hashed_password=get_password_hash(admin_password),
            is_admin=True,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        session.add(user)
        session.commit()
        print(f"Admin user '{admin_username}' created successfully.")


if __name__ == "__main__":
    main()
