"""Custom Flask CLI commands."""
import json
from pathlib import Path

import click
from email_validator import EmailNotValidError, validate_email

from app.extensions import db
from app.models import ROLE_ADMIN, Category, Exercise, User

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

    @app.cli.command("seed-exercises")
    def seed_exercises():
        """Load the initial categories and exercises (safe to run repeatedly).

        Records that already exist are left untouched, so exercises edited
        by an administrator are never overwritten.
        """
        path = Path(app.root_path).parent / "seed" / "exercises_seed.json"
        data = json.loads(path.read_text(encoding="utf-8"))

        new_categories = new_exercises = 0
        categories = {}
        for item in data["categories"]:
            category = Category.query.filter_by(slug=item["slug"]).first()
            if category is None:
                category = Category(
                    name=item["name"], slug=item["slug"], description=item["description"]
                )
                db.session.add(category)
                new_categories += 1
            categories[item["slug"]] = category
        db.session.flush()

        for item in data["exercises"]:
            if Exercise.query.filter_by(slug=item["slug"]).first():
                continue
            db.session.add(Exercise(
                category=categories[item["category"]],
                name=item["name"],
                slug=item["slug"],
                rule_key=item.get("rule_key"),
                description=item["description"],
                starting_position=item["starting_position"],
                instructions="\n".join(item["instructions"]),
                correct_posture="\n".join(item["correct_posture"]),
                common_mistakes="\n".join(item["common_mistakes"]),
                precautions="\n".join(item["precautions"]),
            ))
            new_exercises += 1

        db.session.commit()
        click.echo(f"Added {new_categories} categories and {new_exercises} exercises.")