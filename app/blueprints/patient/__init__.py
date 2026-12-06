from flask import Blueprint, render_template

from app.models import ROLE_PATIENT
from app.services.permissions import role_required

bp = Blueprint("patient", __name__)


@bp.route("/dashboard")
@role_required(ROLE_PATIENT)
def dashboard():
    return render_template("patient/dashboard.html")