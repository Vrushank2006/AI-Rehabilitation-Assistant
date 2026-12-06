import io

import pytest
from werkzeug.datastructures import FileStorage

from app.services.uploads import (
    UploadError, delete_private_file, resolve_private_path, save_private_file,
    validate_upload,
)

ALLOWED = {"pdf", "jpg", "jpeg", "png"}


def fs(content, filename):
    return FileStorage(stream=io.BytesIO(content), filename=filename)


def test_valid_pdf_saved_with_random_name(tmp_path):
    name = save_private_file(fs(b"%PDF-1.4 hello", "../../evil name.pdf"), tmp_path, ALLOWED)
    assert name.endswith(".pdf") and len(name) == 36
    assert "evil" not in name
    assert (tmp_path / name).is_file()


def test_jpeg_extension_normalised(tmp_path):
    name = save_private_file(fs(b"\xff\xd8\xff\xe0data", "photo.JPEG"), tmp_path, ALLOWED)
    assert name.endswith(".jpg")


def test_disallowed_extension_rejected():
    with pytest.raises(UploadError):
        validate_upload(fs(b"MZ binary", "run.exe"), ALLOWED)


def test_double_extension_uses_last():
    with pytest.raises(UploadError):
        validate_upload(fs(b"%PDF-1.4", "cert.pdf.exe"), ALLOWED)


def test_content_must_match_extension():
    with pytest.raises(UploadError):
        validate_upload(fs(b"<html>not a pdf</html>", "cert.pdf"), ALLOWED)
    with pytest.raises(UploadError):
        validate_upload(fs(b"%PDF-1.4", "image.png"), ALLOWED)


def test_empty_and_oversized_files_rejected():
    with pytest.raises(UploadError):
        validate_upload(fs(b"", "a.pdf"), ALLOWED)
    with pytest.raises(UploadError):
        validate_upload(fs(b"%PDF-" + b"0" * 50, "a.pdf"), ALLOWED, max_bytes=10)


def test_missing_file_rejected():
    with pytest.raises(UploadError):
        validate_upload(None, ALLOWED)
    with pytest.raises(UploadError):
        validate_upload(fs(b"%PDF-", ""), ALLOWED)


def test_path_traversal_blocked(tmp_path):
    (tmp_path.parent / "secret.pdf").write_bytes(b"%PDF-")
    for bad in ["../secret.pdf", "..\\secret.pdf", "/etc/passwd", "secret.pdf", "a" * 32 + ".exe", "", None]:
        assert resolve_private_path(tmp_path, bad) is None


def test_resolve_and_delete_saved_file(tmp_path):
    name = save_private_file(fs(b"%PDF-1.4 x", "a.pdf"), tmp_path, ALLOWED)
    assert resolve_private_path(tmp_path, name) is not None
    delete_private_file(tmp_path, name)
    assert resolve_private_path(tmp_path, name) is None