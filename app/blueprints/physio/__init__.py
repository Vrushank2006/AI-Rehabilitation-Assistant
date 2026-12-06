from flask import Blueprint, render_template

from app.services.permissions import approved_physio_required

bp = Blueprint("physio", __name__)


@bp.route("/dashboard")
@approved_physio_required
def dashboard():
    return render_template("physio/dashboard.html")