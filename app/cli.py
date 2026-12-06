"""Custom Flask CLI commands."""
import click
from email_validator import EmailNotValidError, validate_email

from app.extensions import db
from app.models import ROLE_ADMIN, User

MIN_PASSWORD_LENGTH = 10


def register_cli(app):
    @app.cli.command("create-admin")
    @click.option("--email", prompt="Admin email")
    @click.option("--name", prompt="Full name")
    @click.option(
        "--visible", is_flag=True,
        help="Show the password while typing (local development only).",
    )
    def create_admin(email, name, visible):
        """Create an administrator account (the only way to get one)."""
        if visible:
            password = click.prompt("Password (visible)")
        else:
            password = click.prompt(
                "Password", hide_input=True, confirmation_prompt=True
            )

        try:
            email = validate_email(email, check_deliverability=False).normalized
        except EmailNotValidError as exc:
            raise click.ClickException(f"Invalid email: {exc}")

        if len(password) < MIN_PASSWORD_LENGTH:
            raise click.ClickException(
                f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
            )
        if not name.strip():
            raise click.ClickException("Full name is required.")
        if User.query.filter_by(email=email.lower()).first():
            raise click.ClickException("A user with that email already exists.")

        admin = User(email=email, full_name=name.strip(), role=ROLE_ADMIN)
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Administrator created: {admin.email}")