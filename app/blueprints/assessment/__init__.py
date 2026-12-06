from flask import Blueprint

bp = Blueprint("assessment", __name__)

from app.blueprints.assessment import routes  # noqa: E402,F401