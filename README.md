# RehabAI: AI-Based Rehabilitation and Physiotherapy Assistance System

Academic project. Flask web app with patient, physiotherapist and administrator roles,
an exercise library with four-angle demonstrations, and preliminary rule-based posture
assessment from still images (MediaPipe Pose + OpenCV + NumPy).

## Setup (Windows PowerShell)

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then set SECRET_KEY to a long random value
    flask db upgrade
    flask seed-exercises
    flask create-admin --visible
    python run.py

Open http://127.0.0.1:5000. Run tests with `python -m pytest -q`.

## Features
- Registration, login, role-based access; physiotherapists need administrator approval.
- Exercise library (6 exercises, 3 categories), four-view viewer; admin management of
  categories, exercises and images.
- Search-based patient-physiotherapist connection (one physiotherapist per patient).
- Exercise assignment and self-reported completion history.
- Image-based posture assessment with quality checks, partial reports, history, deletion.
- Physiotherapist review of reports and text feedback.

## Scope notes and limitations
- **Invitation codes and disconnecting are not implemented** (planned future work).
- Assessment analyses still images only. It cannot measure movement, speed, smoothness,
  repetitions or actual exercise completion. Completion marking is self-reported.
- Scoring uses predefined geometric rules, not a trained model. Thresholds are
  preliminary, not clinically validated, and need physiotherapist review.
- The system does not diagnose conditions or prescribe treatment.
- Demonstration images must be your own or properly licensed; record the source in the
  admin image form.
- Not production-ready: no login rate limiting, SQLite, local file storage.

## Security
Password hashing, CSRF protection, role and ownership checks, validated uploads with
random filenames, private files served only after permission checks, secrets in `.env`.
Never commit `.env`, `instance/`, or `private_uploads/` contents.