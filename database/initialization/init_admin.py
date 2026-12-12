"""Safe first-administrator creation script.

Usage:
  python database/initialization/init_admin.py --username <user> --email <email>
  (Prompts securely for password if INITIAL_ADMIN_PASSWORD env var is not set.)
Never embeds a publicly known default password in code!
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
for p in (str(ROOT_DIR), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import create_app
from app.extensions import db
from app.models import AdminUser, AuditLog


def create_first_admin(username: str, email: str, password: str, role: str = "super_admin"):
    if len(password) < 10:
        raise ValueError("Administrator password must be at least 10 characters long.")

    existing = AdminUser.query.filter(
        (AdminUser.username == username) | (AdminUser.email == email)
    ).first()
    if existing:
        print(f"Admin '{existing.username}' already exists. No duplicate created.")
        return existing

    admin = AdminUser(username=username, email=email, role=role, is_active=True)
    admin.set_password(password)
    db.session.add(admin)
    db.session.flush()

    db.session.add(
        AuditLog(
            admin_id=admin.id,
            admin_username=admin.username,
            action="ADMIN_CREATED",
            record_type="AdminUser",
            record_id=str(admin.id),
            new_value_json=f'{{"username": "{admin.username}", "role": "{admin.role}"}}',
        )
    )
    db.session.commit()
    print(f"Administrator '{admin.username}' ({admin.role}) created successfully.")
    return admin


def main():
    parser = argparse.ArgumentParser(description="Create initial SchemeSaathi Administrator")
    parser.add_argument("--username", default=os.getenv("INITIAL_ADMIN_USERNAME", ""))
    parser.add_argument("--email", default=os.getenv("INITIAL_ADMIN_EMAIL", ""))
    parser.add_argument("--role", default="super_admin", choices=["super_admin", "verifier", "reviewer"])
    args = parser.parse_args()

    username = args.username.strip() or input("Admin username: ").strip()
    email = args.email.strip() or input("Admin email: ").strip()
    password = os.getenv("INITIAL_ADMIN_PASSWORD", "").strip()
    if not password:
        password = getpass.getpass("Admin password (min 10 chars): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            print("Error: Passwords do not match.")
            sys.exit(1)

    app = create_app()
    with app.app_context():
        db.create_all()
        create_first_admin(username, email, password, args.role)


if __name__ == "__main__":
    main()
