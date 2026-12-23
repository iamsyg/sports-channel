"""Bootstrap an initial admin account without exposing public admin signup.

Usage (PowerShell):
    $env:ADMIN_EMAIL = "admin@example.com"
    $env:ADMIN_NAME = "Site Admin"
    $env:ADMIN_PASSWORD = "ReplaceWithStrongPassword123!"
    .\\.venv\\Scripts\\python.exe -m app.cli.create_admin
"""

import argparse
import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.user import User
from app.services.auth_service import normalize_email


def bootstrap_admin(
    db: Session,
    *,
    email: str,
    name: str,
    password: str,
    promote_existing: bool = False,
) -> tuple[User, str]:
    """Create or safely verify an initial admin account.

    Returns (user, action) where action is 'created', 'exists', or 'promoted'.
    Raises ValueError if inputs are invalid or an existing fan would be promoted
    without promote_existing=True.
    """
    normalized_email = normalize_email(email)
    cleaned_name = name.strip()

    if not normalized_email or "@" not in normalized_email:
        raise ValueError("A valid ADMIN_EMAIL is required.")
    if not cleaned_name:
        raise ValueError("ADMIN_NAME must not be blank.")
    if len(password) < 8:
        raise ValueError("ADMIN_PASSWORD must be at least 8 characters.")

    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        if existing.role == "admin":
            return existing, "exists"
        if not promote_existing:
            raise ValueError(
                "A non-admin account already exists with this email. "
                "Re-run with --promote to explicitly elevate it to admin."
            )
        existing.role = "admin"
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return existing, "promoted"

    admin = User(
        email=normalized_email,
        display_name=cleaned_name,
        password_hash=hash_password(password),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin, "created"


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the initial admin account.")
    parser.add_argument(
        "--promote",
        action="store_true",
        help="Explicitly promote an existing non-admin account matching ADMIN_EMAIL.",
    )
    args = parser.parse_args()

    email = os.getenv("ADMIN_EMAIL", "")
    name = os.getenv("ADMIN_NAME", "Admin")
    password = os.getenv("ADMIN_PASSWORD", "")

    session_factory = get_session_factory()
    with session_factory() as db:
        try:
            user, action = bootstrap_admin(
                db,
                email=email,
                name=name,
                password=password,
                promote_existing=args.promote,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    print(f"Admin account {action}: {user.email} (role={user.role})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
