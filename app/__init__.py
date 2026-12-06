"""Application factory."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env BEFORE importing config, because config.py reads os.environ
# when it is imported.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from flask import Flask, render_template  # noqa: E402

from app.extensions import csrf, db, login_manager, migrate  # noqa: E402
from config import BASE_DIR, config_by_name  # noqa: E402


def create_app(config_name=None):
    config_name = config_name or os.environ.get("FLASK_ENV", "development")
    if config_name not in config_by_name:
        raise RuntimeError(
            f"Unknown config '{config_name}'. Use one of: {', '.join(config_by_name)}"
        )

    app = Flask(__name__, instance_path=str(BASE_DIR / "instance"))
    app.config.from_object(config_by_name[config_name])

    # Fail loudly rather than run with an insecure or missing secret.
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY is not set. Copy .env.example to .env and set a random value."
        )

    # Make sure required folders exist (all outside static/).
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["ASSESSMENT_UPLOAD_DIR"], exist_ok=True)
    os.makedirs(app.config["QUALIFICATION_UPLOAD_DIR"], exist_ok=True)

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Import models so Flask-Migrate can see them.
    from app import models  # noqa: F401

    register_blueprints(app)
    register_error_handlers(app)
    register_security_headers(app)

    from app.cli import register_cli  # NEW
    register_cli(app)                 # NEW

    return app


def register_blueprints(app):
    from app.blueprints.admin import bp as admin_bp
    from app.blueprints.auth import bp as auth_bp
    from app.blueprints.exercises import bp as exercises_bp
    from app.blueprints.files import bp as files_bp
    from app.blueprints.main import bp as main_bp
    from app.blueprints.patient import bp as patient_bp
    from app.blueprints.physio import bp as physio_bp
    from app.blueprints.assessment import bp as assessment_bp
    app.register_blueprint(assessment_bp, url_prefix="/assessment")

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(patient_bp, url_prefix="/patient")
    app.register_blueprint(physio_bp, url_prefix="/physio")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(exercises_bp, url_prefix="/exercises")
    app.register_blueprint(files_bp, url_prefix="/files")
    # The assessment blueprint is registered in a later phase.
def register_error_handlers(app):
    errors = {
        403: ("Access denied", "You do not have permission to view this page."),
        404: ("Page not found", "The page you are looking for does not exist."),
        413: ("File too large", "The uploaded data exceeds the allowed size."),
        500: ("Something went wrong", "An unexpected error occurred. Please try again."),
    }

    def make_handler(code, title, message):
        def handler(error):
            if code == 500:
                db.session.rollback()
            return render_template(
                "errors/error.html", code=code, title=title, message=message
            ), code

        return handler

    for code, (title, message) in errors.items():
        app.register_error_handler(code, make_handler(code, title, message))


def register_security_headers(app):
    @app.after_request
    def add_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response