"""Checks for uploaded resume files: size, real type (by content, not only by name) and the SHA-256 id."""
import hashlib
import io
import os
import zipfile

# Allowed extensions and the type each one must contain.
ALLOWED_EXTENSIONS = {".pdf": "pdf", ".docx": "docx", ".png": "png", ".jpg": "jpg", ".jpeg": "jpg"}

CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "png": "image/png",
    "jpg": "image/jpeg",
}


class FileRejected(Exception):
    """A file that cannot be accepted; carries the API error code and HTTP status."""

    def __init__(self, code: str, message: str, http_status: int):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def detect_kind(data: bytes) -> str | None:
    """Recognizes the file type by its first bytes ("magic numbers"). A renamed file cannot fool this."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"PK\x03\x04") and _is_docx(data):
        return "docx"
    return None


def _is_docx(data: bytes) -> bool:
    """A .docx is a ZIP archive; it is a Word document only if it contains word/document.xml."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def check_file(filename: str | None, data: bytes, max_bytes: int) -> str:
    """Returns the file kind ("pdf", "docx", "png", "jpg") or raises FileRejected."""
    if not data:
        raise FileRejected("empty_file", "The file is empty.", 400)
    if len(data) > max_bytes:
        raise FileRejected("file_too_large", f"Files must be at most {max_bytes // (1024 * 1024)} MB.", 413)

    extension = os.path.splitext(filename or "")[1].lower()
    expected = ALLOWED_EXTENSIONS.get(extension)
    actual = detect_kind(data)
    # Reject unknown extensions, unknown content, and content that does not match the extension.
    if expected is None or actual is None or actual != expected:
        raise FileRejected("unsupported_file_type", "Only PDF, DOCX, PNG and JPG files are accepted.", 415)
    return actual


def sha256_hex(data: bytes) -> str:
    """The resume id: the same file always gets the same id, so duplicates are found for free."""
    return hashlib.sha256(data).hexdigest()
