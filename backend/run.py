"""Entry point to run the SchemeSaathi Flask API server."""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import create_app
from app.extensions import db
from database.seed.schemes_seed import seed_schemes

app = create_app()


def bootstrap_if_empty():
    with app.app_context():
        db.create_all()
        from app.models import Scheme
        if Scheme.query.count() == 0:
            seed_schemes()


if __name__ == "__main__":
    bootstrap_if_empty()
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_ENV", "development") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
