"""Papel de parede e vídeo de partida. Os arquivos ficam fora do git."""

from __future__ import annotations

from pathlib import Path

IMAGE_MAX = 8 * 1024 * 1024
VIDEO_MAX = 20 * 1024 * 1024


def image_kind(data: bytes) -> str | None:
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def is_mp4(data: bytes) -> bool:
    return len(data) >= 12 and data[4:8] == b"ftyp"


def save_wallpaper(folder: Path, data: bytes) -> Path:
    if len(data) > IMAGE_MAX:
        raise ValueError("A imagem passa de 8 MB.")
    kind = image_kind(data)
    if not kind:
        raise ValueError("Envie JPG, PNG ou WebP.")
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("wallpaper.*"):
        old.unlink()
    path = folder / f"wallpaper.{kind}"
    path.write_bytes(data)
    return path


def save_boot_video(folder: Path, data: bytes) -> Path:
    if len(data) > VIDEO_MAX:
        raise ValueError("O vídeo passa de 20 MB.")
    if not is_mp4(data):
        raise ValueError("Envie um MP4.")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "boot.mp4"
    path.write_bytes(data)
    return path


def decor_status(folder: Path) -> dict:
    wall = next(folder.glob("wallpaper.*"), None) if folder.is_dir() else None
    video = folder / "boot.mp4"
    return {
        "wallpaper": bool(wall and wall.is_file()),
        "wallpaper_url": f"/static/uploads/{wall.name}" if wall and wall.is_file() else "",
        "video": video.is_file(),
        "video_url": "/static/uploads/boot.mp4" if video.is_file() else "",
    }
