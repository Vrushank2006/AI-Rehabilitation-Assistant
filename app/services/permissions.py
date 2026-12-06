"""Role-based access helpers.

All route protection goes through these decorators so access rules can be
audited in one place. Ownership checks (e.g. "is this assessment yours?")
are added to this file in later phases.
"""
from functools import wraps

from flask import abort
from flask_login import current_user

from app.extensions import login_manager
from app.models import ROLE_PHYSIO


def role_required(*roles):
    """Allow only logged-in users whose role is in `roles`."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def approved_physio_required(view):
    """Allow only physiotherapists whose application has been approved."""

    @wraps(view)
    @role_required(ROLE_PHYSIO)
    def wrapped(*args, **kwargs):
        profile = current_user.physio_profile
        if profile is None or not profile.is_approved:
            abort(403)
        return view(*args, **kwargs)

    return wrapped
def physio_can_access_patient(physio_id, patient_id):
    """The one ownership check for physiotherapist access to a patient's data."""
    from app.services.connections import is_connected
    return is_connected(physio_id, patient_id)
def can_view_assessment(user, assessment):
    """Only the owning patient and that patient's connected, approved physiotherapist."""
    if user.id == assessment.patient_id:
        return True
    if not user.is_physio or user.physio_profile is None or not user.physio_profile.is_approved:
        return False
    return physio_can_access_patient(user.id, assessment.patient_id)