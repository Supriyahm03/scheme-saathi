"""Flask Application Factory for SchemeSaathi."""

import os
import sys
from pathlib import Path
from flask import Flask, jsonify, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config
from app.extensions import cors, db


def create_app(config_class=Config):
    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(PROJECT_ROOT / "database", exist_ok=True)

    db.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    from app.routes.auth import auth_bp
    from app.routes.profile import profile_bp
    from app.routes.ai import ai_bp
    from app.routes.documents import documents_bp
    from app.routes.schemes import schemes_bp
    from app.routes.eligibility import eligibility_bp
    from app.routes.family import family_bp
    from app.routes.tracker import tracker_bp
    from app.admin.routes import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(schemes_bp)
    app.register_blueprint(eligibility_bp)
    app.register_blueprint(family_bp)
    app.register_blueprint(tracker_bp)
    app.register_blueprint(admin_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "service": "SchemeSaathi Backend"}), 200

    @app.errorhandler(RequestEntityTooLarge)
    def handle_request_too_large(_error):
        return jsonify({"error": "Upload exceeds the configured maximum request size."}), 413

    # Serve built React frontend if dist exists (single-server production option)
    frontend_dist = PROJECT_ROOT / "frontend" / "dist"
    if frontend_dist.is_dir():
        @app.route("/", defaults={"path": ""})
        @app.route("/<path:path>")
        def serve_frontend(path):
            if path.startswith("api/"):
                return jsonify({"error": "Not found"}), 404
            target = frontend_dist / path
            if path and target.is_file():
                return send_from_directory(str(frontend_dist), path)
            return send_from_directory(str(frontend_dist), "index.html")

    return app
