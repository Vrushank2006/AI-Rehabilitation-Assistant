"""MediaPipe Pose landmark detection for a single still image."""


class PoseEngineError(RuntimeError):
    """MediaPipe is missing or unusable."""


def detect_landmarks(image_bgr):
    """Return {name: (x_px, y_px, visibility)} or None if no body is found.

    Landmarks outside the image frame get visibility 0, so rules ignore them.
    """
    try:
        import cv2
        import mediapipe as mp
        pose_module = mp.solutions.pose
    except (ImportError, AttributeError) as exc:
        raise PoseEngineError("The pose-analysis engine (MediaPipe) is not available.") from exc

    h, w = image_bgr.shape[:2]
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    with pose_module.Pose(static_image_mode=True, model_complexity=1,
                          min_detection_confidence=0.5) as pose:
        result = pose.process(rgb)
    if not result.pose_landmarks:
        return None

    landmarks = {}
    for item in pose_module.PoseLandmark:
        lm = result.pose_landmarks.landmark[item.value]
        inside = 0.0 <= lm.x <= 1.0 and 0.0 <= lm.y <= 1.0
        landmarks[item.name.lower()] = (lm.x * w, lm.y * h, float(lm.visibility) if inside else 0.0)
    return landmarks