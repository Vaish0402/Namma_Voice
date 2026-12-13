"""Validation for the optional photo attached to a complaint.

The browser re-encodes the picture as a JPEG (this also drops EXIF data such as GPS tags), so the
server accepts only JPEG, only up to a size cap, and only bytes that look like a complete JPEG.
The file is stored and served as-is, never decoded, so there is no image library to attack.
"""
import base64
import binascii

MAX_PHOTO_BYTES = 1_500_000
# base64 text is 4/3 the size of the bytes, plus the optional "data:image/jpeg;base64," prefix.
MAX_PHOTO_CHARS = MAX_PHOTO_BYTES * 4 // 3 + 100
_DATA_URL_PREFIX = "data:image/jpeg;base64,"


class PhotoError(ValueError):
    """The photo cannot be stored; the message says why (safe to show to the client)."""


def decode_photo(data: str) -> bytes:
    if not isinstance(data, str) or not data:
        raise PhotoError("Photo is empty.")
    if len(data) > MAX_PHOTO_CHARS:
        raise PhotoError("Photo is too large.")
    payload = data[len(_DATA_URL_PREFIX):] if data.startswith(_DATA_URL_PREFIX) else data
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise PhotoError("Photo is not valid base64.") from None
    if len(raw) > MAX_PHOTO_BYTES:
        raise PhotoError("Photo is too large.")
    if not raw.startswith(b"\xff\xd8\xff"):
        raise PhotoError("Photo must be a JPEG image.")
    if not raw.endswith(b"\xff\xd9"):
        raise PhotoError("Photo is incomplete.")
    return raw
