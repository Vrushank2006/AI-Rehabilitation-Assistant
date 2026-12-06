from flask_wtf import FlaskForm
from wtforms import TextAreaField
from wtforms.validators import DataRequired, Length


class CsrfForm(FlaskForm):
    """Empty form: carries the CSRF token for simple POST buttons."""


class FeedbackForm(FlaskForm):
    text = TextAreaField("Feedback", validators=[DataRequired(), Length(max=2000)])