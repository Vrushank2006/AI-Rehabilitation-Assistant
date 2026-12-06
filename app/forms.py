from flask_wtf import FlaskForm


class CsrfForm(FlaskForm):
    """Empty form: carries the CSRF token for simple POST buttons."""