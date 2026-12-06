from flask import render_template, request
from flask_login import login_required

from app.blueprints.exercises import bp
from app.models import EXERCISE_VIEWS, Category, Exercise


@bp.route("/")
@login_required
def library():
    categories = Category.query.order_by(Category.id).all()
    selected = request.args.get("category", "")
    if selected not in {c.slug for c in categories}:
        selected = ""

    query = Exercise.query.join(Category)
    if selected:
        query = query.filter(Category.slug == selected)
    exercises = query.order_by(Category.id, Exercise.id).all()

    return render_template(
        "exercises/library.html",
        categories=categories, exercises=exercises, selected=selected,
    )


@bp.route("/<slug>")
@login_required
def detail(slug):
    exercise = Exercise.query.filter_by(slug=slug).first_or_404()
    return render_template(
        "exercises/detail.html",
        exercise=exercise, views=EXERCISE_VIEWS, media=exercise.media_by_view,
    )