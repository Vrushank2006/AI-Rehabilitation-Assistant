import pytest
from flask import g

from app import create_app
from app.extensions import db


@pytest.fixture()
def app(tmp_path):
    app = create_app("testing")
    app.config["QUALIFICATION_UPLOAD_DIR"] = tmp_path / "qualifications"
    app.config["ASSESSMENT_UPLOAD_DIR"] = tmp_path / "assessments"
    app.config["EXERCISE_MEDIA_DIR"] = tmp_path / "exercise_media"

    # The fixture keeps one app context open for the whole test, and
    # Flask-Login caches the current user on it. Clearing the cache at the
    # start of each request gives every request its own login state, as in
    # the real app, so tests can use several clients at once.
    @app.before_request
    def _reset_cached_login_user():
        g.pop("_login_user", None)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()