"""Uploaded profile pictures: validation and on-disk storage."""
from __future__ import annotations

import base64
import re
from pathlib import Path

MAX_BYTES = 400 * 1024

_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
)

EXTENSIONS = ("png", "jpg", "gif", "webp")

CONTENT_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}

_DATA_URL = re.compile(r"^data:image/[a-z0-9.+-]+;base64,(?P<b64>.+)$", re.IGNORECASE | re.DOTALL)


class AvatarError(ValueError):
    """Rejected upload. The message is safe to show the learner."""


def _sniff(raw: bytes) -> str:
    """The real format of ``raw``, from its magic number."""
    for sig, ext in _SIGNATURES:
        if raw.startswith(sig):
            return ext
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    raise AvatarError("that file is not a PNG, JPEG, GIF or WebP image")


def decode_data_url(data_url: str) -> tuple[bytes, str]:
    """``(bytes, extension)`` from a ``data:image/...;base64,...`` string."""
    m = _DATA_URL.match((data_url or "").strip())
    if not m:
        raise AvatarError("expected an image data URL")
    try:
        raw = base64.b64decode(m.group("b64"), validate=True)
    except (ValueError, TypeError) as exc:
        raise AvatarError("that image could not be decoded") from exc
    if not raw:
        raise AvatarError("that image is empty")
    if len(raw) > MAX_BYTES:
        raise AvatarError(f"that image is over {MAX_BYTES // 1024} KB, pick a smaller one")
    return raw, _sniff(raw)


def safe_id(learner_id: str) -> str:
    """A learner id reduced to something that cannot escape the directory."""
    return re.sub(r"[^A-Za-z0-9_.-]", "_", learner_id or "anonymous")[:80]


def photo_path(data_dir: Path, learner_id: str, ext: str) -> Path:
    return Path(data_dir) / "avatars" / f"{safe_id(learner_id)}.{ext}"


def save_photo(data_dir: Path, learner_id: str, raw: bytes, ext: str) -> Path:
    """Write the picture, replacing any earlier one in a different format."""
    path = photo_path(data_dir, learner_id, ext)
    path.parent.mkdir(parents=True, exist_ok=True)
    for other in EXTENSIONS:
        if other != ext:
            stale = photo_path(data_dir, learner_id, other)
            if stale.exists():
                stale.unlink()
    path.write_bytes(raw)
    return path
