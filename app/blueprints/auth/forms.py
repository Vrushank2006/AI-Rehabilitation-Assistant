from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (
    IntegerField, PasswordField, SelectField, StringField, TextAreaField,
)
from wtforms.validators import (
    DataRequired, Email, EqualTo, Length, NumberRange, Optional, ValidationError,
)

from app.models import User

MIN_PASSWORD_LENGTH = 10

GENDER_CHOICES = [
    ("", "Prefer not to say"),
    ("female", "Female"),
    ("male", "Male"),
    ("other", "Other"),
]

# Fixed for now; Phase 4 can load these from the Category table instead.
CATEGORY_CHOICES = [
    ("", "No preference"),
    ("knee", "Knee rehabilitation"),
    ("shoulder", "Shoulder rehabilitation"),
    ("back_spine", "Back and spine rehabilitation"),
]


class BaseRegistrationForm(FlaskForm):
    full_name = StringField("Full name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=254)])
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=MIN_PASSWORD_LENGTH, max=128,
                    message=f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")],
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError("An account with this email already exists.")


class PatientRegistrationForm(BaseRegistrationForm):
    age = IntegerField("Age", validators=[DataRequired(), NumberRange(min=1, max=120)])
    gender = SelectField("Gender (optional)", choices=GENDER_CHOICES, validators=[Optional()])
    category_interest = SelectField(
        "Rehabilitation area of interest (optional)",
        choices=CATEGORY_CHOICES, validators=[Optional()],
    )
    description = TextAreaField(
        "Short description (optional)", validators=[Optional(), Length(max=500)]
    )


class PhysioRegistrationForm(BaseRegistrationForm):
    qualification = StringField(
        "Professional qualification", validators=[DataRequired(), Length(max=200)]
    )
    license_number = StringField(
        "Registration / licence number", validators=[Optional(), Length(max=80)]
    )
    specialization = StringField("Specialisation", validators=[Optional(), Length(max=120)])
    years_experience = IntegerField(
        "Years of experience", validators=[Optional(), NumberRange(min=0, max=70)]
    )
    bio = TextAreaField("Short professional bio", validators=[Optional(), Length(max=1000)])
    document = FileField(
        "Qualification document (PDF, JPG or PNG, max 5 MB)",
        validators=[
            FileRequired("Please upload a qualification document."),
            FileAllowed(["pdf", "jpg", "jpeg", "png"], "PDF, JPG or PNG files only."),
        ],
    )


class LoginForm(FlaskForm):
    email = StringField("Email address", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])