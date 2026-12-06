import pytest

from app.services.pose import geometry as g


def test_angle_at():
    assert g.angle_at((0, 1), (0, 0), (1, 0)) == pytest.approx(90)
    assert g.angle_at((-1, 0), (0, 0), (1, 0)) == pytest.approx(180)
    assert g.angle_at((0, 0), (0, 0), (1, 0)) is None


def test_angle_from_vertical_and_horizontal():
    assert g.angle_from_vertical((0, 0), (0, 10)) == pytest.approx(0)
    assert g.angle_from_vertical((0, 0), (10, 10)) == pytest.approx(45)
    assert g.angle_from_horizontal((0, 0), (10, 0)) == pytest.approx(0)
    assert g.angle_from_vertical((1, 1), (1, 1)) is None


def test_get_points_requires_visibility():
    lms = {"a": (1, 2, 0.9), "b": (3, 4, 0.2)}
    assert g.get_points(lms, "a") is not None
    assert g.get_points(lms, "a", "b") is None
    assert g.get_points(lms, "missing") is None


def test_side_points_prefers_more_visible_side():
    lms = {"left_hip": (0, 0, 0.6), "left_knee": (1, 1, 0.6),
           "right_hip": (0, 0, 0.9), "right_knee": (1, 1, 0.9)}
    assert g.side_points(lms, "hip", "knee")[0] == "right"