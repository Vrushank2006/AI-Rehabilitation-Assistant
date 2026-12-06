"""Serves private uploaded files only after permission checks."""
from flask import Blueprint, abort, current_app, send_from_directory
from flask_login import current_user, login_required

from app.extensions import db
from app.models import PhysioProfile
from app.services.uploads import resolve_private_path

bp = Blueprint("files", __name__)


@bp.route("/qualification/<int:profile_id>")
@login_required
def qualification_document(profile_id):
    profile = db.session.get(PhysioProfile, profile_id)
    if profile is None:
        abort(404)
    # Only administrators and the physiotherapist who owns the document.
    if not (current_user.is_admin or profile.user_id == current_user.id):
        abort(403)

    directory = current_app.config["QUALIFICATION_UPLOAD_DIR"]
    path = resolve_private_path(directory, profile.qualification_document)
    if path is None:
        abort(404)
    return send_from_directory(path.parent, path.name, as_attachment=False)