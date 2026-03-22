from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from PIL import Image
except ImportError:  # pragma: no cover - optional dependency in local env
    Image = None


@dataclass
class CompressionResult:
    path: Path
    changed: bool
    reason: str


def compress_image_if_needed(
    path: Path,
    trigger_size_bytes: int = 1 * 1024 * 1024,
    target_size_bytes: int = 1 * 1024 * 1024,
    max_edge: int = 2600,
) -> CompressionResult:
    if not path.exists():
        return CompressionResult(path=path, changed=False, reason="file_not_found")
    original_size = path.stat().st_size
    if original_size <= trigger_size_bytes:
        return CompressionResult(path=path, changed=False, reason="below_threshold")

    pillow_result = _compress_with_pillow(
        path=path,
        original_size=original_size,
        target_size_bytes=target_size_bytes,
        max_edge=max_edge,
    )
    if pillow_result is None:
        return CompressionResult(path=path, changed=False, reason="pillow_unavailable")
    return pillow_result


def _compress_with_pillow(
    path: Path,
    original_size: int,
    target_size_bytes: int,
    max_edge: int,
) -> Optional[CompressionResult]:
    if Image is None:
        return None

    qualities = [85, 80, 75, 70]
    best_bytes: Optional[bytes] = None
    best_size = original_size

    try:
        with Image.open(path) as img:
            img = _normalize_image_mode(img)
            resized = _resize_for_max_edge(img, max_edge=max_edge)
            for quality in qualities:
                output = io.BytesIO()
                resized.save(output, format="JPEG", quality=quality, optimize=True)
                data = output.getvalue()
                size = len(data)
                if size < best_size:
                    best_bytes = data
                    best_size = size
                if size <= target_size_bytes:
                    break
    except Exception:
        return CompressionResult(path=path, changed=False, reason="pillow_compress_failed")

    if best_bytes is None or best_size >= original_size:
        return CompressionResult(path=path, changed=False, reason="no_smaller_output")

    final_path = path.with_suffix(".jpg")
    if final_path != path and final_path.exists():
        final_path.unlink(missing_ok=True)
    final_path.write_bytes(best_bytes)
    if final_path != path and path.exists():
        path.unlink(missing_ok=True)
    return CompressionResult(path=final_path, changed=True, reason="compressed")


def _normalize_image_mode(img: "Image.Image") -> "Image.Image":
    if img.mode in {"RGB", "L"}:
        return img
    if img.mode in {"RGBA", "LA", "P"}:
        background = Image.new("RGB", img.size, (255, 255, 255))
        alpha_img = img.convert("RGBA")
        background.paste(alpha_img, mask=alpha_img.split()[-1])
        return background
    return img.convert("RGB")


def _resize_for_max_edge(img: "Image.Image", max_edge: int) -> "Image.Image":
    width, height = img.size
    longest_edge = max(width, height)
    if longest_edge <= max_edge:
        return img
    scale = max_edge / float(longest_edge)
    new_size = (max(int(width * scale), 1), max(int(height * scale), 1))
    return img.resize(new_size, Image.LANCZOS)
