"""Flask application entry point for ZaikaBox."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, send_from_directory

from backend.config import DB_PATH, FRONTEND_DIR, get_gemini_api_key, get_gemini_model
from backend.database import init_db
from backend.routes.recipe_routes import recipe_bp
from backend.routes.shopping_routes import shopping_bp


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the ZaikaBox Flask application."""
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )
    app.config["DB_PATH"] = Path(DB_PATH)

    if test_config:
        app.config.update(test_config)

    init_db(app.config["DB_PATH"])

    app.register_blueprint(recipe_bp)
    app.register_blueprint(shopping_bp)

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        return response

    @app.route("/api/health", methods=["GET"])
    def health_check():
        return jsonify(
            {
                "status": "ok",
                "gemini_configured": bool(get_gemini_api_key()),
                "gemini_model": get_gemini_model(),
                "database": "sqlite",
            }
        ), 200

    @app.route("/")
    def serve_index():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.route("/images/<path:filename>")
    def serve_images(filename: str):
        images_dir = FRONTEND_DIR.parent / "images"
        return send_from_directory(str(images_dir), filename)

    @app.route("/<path:filename>")
    def serve_frontend(filename: str):
        target = FRONTEND_DIR / filename
        if target.is_file():
            return send_from_directory(str(FRONTEND_DIR), filename)
        # Support clean routes from _redirects (/profile, /login)
        html_candidate = FRONTEND_DIR / f"{filename}.html"
        if html_candidate.is_file():
            return send_from_directory(str(FRONTEND_DIR), f"{filename}.html")
        return jsonify({"error": "Not found"}), 404

    return app


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug)
