from flask import Blueprint

bp = Blueprint("physio", __name__)

from app.blueprints.physio import routes  # noqa: E402,F401