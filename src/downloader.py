"""Download long-form videos using yt-dlp."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yt_dlp

from src.config import find_ffmpeg


@dataclass
class DownloadedVideo:
    """Metadata and local path for a downloaded source video."""

    video_id: str
    title: str
    filepath: Path
    duration: float
    channel: str


def download_video(url: str, output_dir: Path, max_height: int = 1080) -> DownloadedVideo:
    """Download a video from YouTube or another yt-dlp-supported URL as MP4."""
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    output_dir.mkdir(parents=True, exist_ok=True)
    outtmpl = str(output_dir / "%(id)s.%(ext)s")
    ffmpeg_bin = find_ffmpeg()

    ydl_opts: dict[str, Any] = {
        "format": (
            f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
            f"best[height<={max_height}][ext=mp4]/best"
        ),
        "merge_output_format": "mp4",
        "ffmpeg_location": str(Path(ffmpeg_bin).parent),
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": False,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if info is None:
            raise RuntimeError(f"Failed to extract video info for {url}")
        video_id = str(info.get("id", "video"))
        filepath = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
        if not filepath.exists():
            # Fallback in case yt-dlp kept another extension before merge
            candidates = list(output_dir.glob(f"{video_id}.*"))
            if not candidates:
                raise FileNotFoundError(f"Downloaded file not found for {video_id}")
            filepath = candidates[0]

        return DownloadedVideo(
            video_id=video_id,
            title=str(info.get("title", video_id)),
            filepath=filepath,
            duration=float(info.get("duration") or 0.0),
            channel=str(info.get("uploader") or info.get("channel") or "Unknown"),
        )
