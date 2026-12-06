from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

FREQUENCIES = ["Once daily", "Twice daily", "Three times daily",
               "Every other day", "Three times a week"]


class AssignmentForm(FlaskForm):
    exercise_id = SelectField("Exercise", coerce=int, validators=[DataRequired()])
    repetitions = IntegerField("Repetitions", default=10,
                               validators=[DataRequired(), NumberRange(min=1, max=100)])
    frequency = SelectField("Frequency", choices=[(f, f) for f in FREQUENCIES])
    instructions = TextAreaField("Instructions (optional)",
                                 validators=[Optional(), Length(max=1000)])