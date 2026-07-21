"""Create (or reset the password of) the admin user.

Usage:
    python scripts/create_admin.py admin@example.com
    python scripts/create_admin.py admin@example.com --password-stdin < secret.txt

Without --password-stdin the password is prompted interactively so it never
lands in shell history.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import User
from app.db.session import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args()

    if args.password_stdin:
        password = sys.stdin.readline().strip()
    else:
        password = getpass.getpass("Password for new admin: ")

    if len(password) < 8:
        print("Password must be at least 8 characters.")
        sys.exit(1)

    email = args.email.strip().lower()
    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        if user is None:
            user = User(email=email, password_hash=hash_password(password))
            db.add(user)
            db.commit()
            print(f"Created user {email}.")
        else:
            user.password_hash = hash_password(password)
            db.commit()
            print(f"Updated password for {email}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
