from __future__ import annotations

import base64
import binascii
import re
from pathlib import PurePosixPath
from typing import Any

MAX_IMAGE_BYTES = 3 * 1024 * 1024
MAX_TOTAL_IMAGE_BYTES = 6 * 1024 * 1024
MAX_IMAGES = 3
MAX_TEXT_FILES = 4
MAX_TEXT_FILE_CHARS = 64_000
MAX_TOTAL_TEXT_FILE_CHARS = 160_000
_ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
_ALLOWED_TEXT_EXTENSIONS = {
    ".txt", ".md", ".csv", ".json", ".py", ".js", ".ts", ".html",
    ".css", ".xml", ".yaml", ".yml", ".toml", ".sql", ".log",
}


def safe_filename(value: Any, fallback: str = "attachment") -> str:
    if not isinstance(value, str):
        raise ValueError("invalid_filename")
    value = value.replace("\\", "/").split("/")[-1].strip()
    if not value or len(value) > 128 or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("invalid_filename")
    if value in {".", ".."}:
        return fallback
    return value


def sniff_image_mime(raw: bytes) -> str | None:
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_image_attachment(item: dict[str, Any]) -> dict[str, str | int]:
    if not isinstance(item, dict):
        raise ValueError("invalid_image_attachment")
    name = safe_filename(item.get("filename"), "image")
    mime = item.get("mime_type")
    encoded = item.get("data_base64")
    if mime not in _ALLOWED_IMAGE_MIMES:
        raise ValueError("unsupported_image_type")
    if not isinstance(encoded, str) or not encoded or len(encoded) > 4_200_000:
        raise ValueError("image_payload_out_of_bounds")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("invalid_image_base64") from None
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("image_size_out_of_bounds")
    detected = sniff_image_mime(raw)
    if detected is None or detected != mime:
        raise ValueError("image_content_type_mismatch")
    return {
        "filename": name,
        "mime_type": detected,
        "data_base64": base64.b64encode(raw).decode("ascii"),
        "size_bytes": len(raw),
    }


def validate_text_attachment(item: dict[str, Any]) -> dict[str, str | int]:
    if not isinstance(item, dict):
        raise ValueError("invalid_text_attachment")
    name = safe_filename(item.get("filename"), "document.txt")
    extension = PurePosixPath(name).suffix.lower()
    text = item.get("text")
    if extension not in _ALLOWED_TEXT_EXTENSIONS:
        raise ValueError("unsupported_text_file_type")
    if not isinstance(text, str) or len(text) > MAX_TEXT_FILE_CHARS:
        raise ValueError("text_file_size_out_of_bounds")
    if "\x00" in text:
        raise ValueError("binary_text_file_rejected")
    # Count UTF-8 bytes, not Python code points, for predictable request bounds.
    size_bytes = len(text.encode("utf-8"))
    if size_bytes > MAX_TEXT_FILE_CHARS * 4:
        raise ValueError("text_file_size_out_of_bounds")
    return {"filename": name, "text": text, "size_bytes": size_bytes}


def image_data_url(item: dict[str, Any]) -> str:
    validated = validate_image_attachment(item)
    return f"data:{validated['mime_type']};base64,{validated['data_base64']}"
