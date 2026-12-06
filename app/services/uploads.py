"""Secure handling of uploaded files.

Rules enforced here:
- extension must be on the allowed list
- size must be within the limit
- the file's first bytes must match its extension (not just the name)
- the stored name is random and server-generated; the user's filename is never used
- files are saved only in private folders outside static/
- lookups accept only names in our own format (blocks path traversal)
"""
import os
import re
import secrets
from pathlib import Path

DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per file

SIGNATURES = {
    "pdf": (b"%PDF-",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
}

STORED_NAME_RE = re.compile(r"^[0-9a-f]{32}\.(pdf|jpg|png)$")


class UploadError(ValueError):
    """Raised with a user-friendly message when an upload is not acceptable."""


def _extension(filename):
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def validate_upload(file_storage, allowed_extensions, max_bytes=DEFAULT_MAX_BYTES):
    """Validate an uploaded file. Returns the normalised extension."""
    if file_storage is None or not getattr(file_storage, "filename", ""):
        raise UploadError("No file was selected.")

    ext = _extension(file_storage.filename)
    if ext not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise UploadError(f"File type not allowed. Allowed types: {allowed}.")

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    if size == 0:
        raise UploadError("The file is empty.")
    if size > max_bytes:
        raise UploadError(f"The file is too large (limit {max_bytes // (1024 * 1024)} MB).")

    header = stream.read(16)
    stream.seek(0)
    if not any(header.startswith(sig) for sig in SIGNATURES[ext]):
        raise UploadError("The file content does not match its file type.")

    return "jpg" if ext == "jpeg" else ext


def save_private_file(file_storage, directory, allowed_extensions, max_bytes=DEFAULT_MAX_BYTES):
    """Validate and save a file. Returns the stored (random) file name."""
    ext = validate_upload(file_storage, allowed_extensions, max_bytes)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stored_name = f"{secrets.token_hex(16)}.{ext}"
    file_storage.save(directory / stored_name)
    return stored_name


def resolve_private_path(directory, stored_name):
    """Return the safe absolute path of a stored file, or None if invalid/missing."""
    if not stored_name or not STORED_NAME_RE.match(stored_name):
        return None
    base = Path(directory).resolve()
    path = (base / stored_name).resolve()
    if path.parent != base or not path.is_file():
        return None
    return path


def delete_private_file(directory, stored_name):
    path = resolve_private_path(directory, stored_name)
    if path is not None:
        path.unlink(missing_ok=True)