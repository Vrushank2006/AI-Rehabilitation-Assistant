"""Flask extension instances.

They are created here without an app and attached to the app inside
create_app(). This avoids circular imports between models and the factory.
"""
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()

login_manager.login_message_category = "info"
# login_manager.login_view is set in Phase 2, when the auth blueprint exists.


@login_manager.user_loader
def load_user(user_id):
    # TEMPORARY: there is no User model yet, so nobody can be logged in.
    # Phase 2 replaces this with a real database lookup.
    return None