from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from sqlalchemy import func
from wtforms import SelectField, StringField, TextAreaField
from wtforms.validators import (
    DataRequired, Length, Optional, Regexp, ValidationError,
)

from app.models import Category, Exercise


class CsrfForm(FlaskForm):
    """Empty form: carries the CSRF token for simple POST buttons."""


class CategoryForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=100)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])

    def __init__(self, *args, obj_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._obj_id = obj_id

    def validate_name(self, field):
        query = Category.query.filter(
            func.lower(Category.name) == field.data.strip().lower())
        if self._obj_id:
            query = query.filter(Category.id != self._obj_id)
        if query.first():
            raise ValidationError("A category with this name already exists.")


class ExerciseForm(FlaskForm):
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    name = StringField("Exercise name", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[DataRequired(), Length(max=2000)])
    starting_position = TextAreaField(
        "Starting position", validators=[DataRequired(), Length(max=2000)])
    instructions = TextAreaField(
        "Step-by-step instructions (one step per line)",
        validators=[DataRequired(), Length(max=4000)])
    correct_posture = TextAreaField(
        "Correct posture (one point per line)",
        validators=[DataRequired(), Length(max=2000)])
    common_mistakes = TextAreaField(
        "Common mistakes (one per line)",
        validators=[DataRequired(), Length(max=2000)])
    precautions = TextAreaField(
        "Precautions (one per line)",
        validators=[DataRequired(), Length(max=2000)])
    rule_key = StringField(
        "Assessment rule key (optional)",
        validators=[Optional(), Length(max=60),
                    Regexp(r"^[a-z0-9_]+$",
                           message="Use lowercase letters, digits and underscores only.")])

    def __init__(self, *args, obj_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._obj_id = obj_id

    def validate_name(self, field):
        query = Exercise.query.filter(
            func.lower(Exercise.name) == field.data.strip().lower())
        if self._obj_id:
            query = query.filter(Exercise.id != self._obj_id)
        if query.first():
            raise ValidationError("An exercise with this name already exists.")


class MediaForm(FlaskForm):
    image = FileField(
        "Image", validators=[FileAllowed(["jpg", "jpeg", "png"], "JPG or PNG images only.")])
    alt_text = StringField("Alt text", validators=[Optional(), Length(max=200)])
    attribution = StringField(
        "Source / licence", validators=[DataRequired("Please record the source or licence."),
                                        Length(max=300)])