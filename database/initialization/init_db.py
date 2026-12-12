"""Database initialization script: creates tables and seeds the 30 official schemes."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
for p in (str(ROOT_DIR), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import create_app
from app.extensions import db
from database.seed.schemes_seed import seed_schemes


def main():
    app = create_app()
    with app.app_context():
        db.create_all()
        result = seed_schemes(force_update=False)
        print(f"Database initialized successfully: {result}")


if __name__ == "__main__":
    main()
