"""Central configuration loaded from environment variables."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    """Application settings."""

    root_dir: Path = ROOT_DIR
    downloads_dir: Path = ROOT_DIR / "downloads"
    output_dir: Path = ROOT_DIR / "output"
    temp_dir: Path = ROOT_DIR / "temp"

    # LLM settings
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    # Whisper settings
    whisper_model: str = os.getenv("WHISPER_MODEL", "base").strip()
    whisper_device: str = os.getenv("WHISPER_DEVICE", "cpu").strip()
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8").strip()

    # YouTube settings
    youtube_client_secrets_file: str = os.getenv(
        "YOUTUBE_CLIENT_SECRETS_FILE", "client_secret.json"
    ).strip()
    youtube_privacy_status: str = os.getenv("YOUTUBE_PRIVACY_STATUS", "private").strip()

    # Instagram settings
    ig_user_id: str = os.getenv("IG_USER_ID", "").strip()
    ig_access_token: str = os.getenv("IG_ACCESS_TOKEN", "").strip()
    public_video_base_url: str = os.getenv("PUBLIC_VIDEO_BASE_URL", "").strip().rstrip("/")

    # Postiz settings (github.com/gitroomhq/postiz-app)
    postiz_api_key: str = os.getenv("POSTIZ_API_KEY", "").strip()
    postiz_base_url: str = os.getenv("POSTIZ_BASE_URL", "https://api.postiz.com").strip().rstrip("/")
    postiz_youtube_id: str = os.getenv("POSTIZ_YOUTUBE_ID", "").strip()
    postiz_instagram_id: str = os.getenv("POSTIZ_INSTAGRAM_ID", "").strip()

    # Optional ClipsAI speaker-tracking token (Hugging Face)
    hf_token: str = os.getenv("HF_TOKEN", "").strip()

    def ensure_dirs(self) -> None:
        """Create required working directories if they do not exist."""
        for directory in (self.downloads_dir, self.output_dir, self.temp_dir):
            directory.mkdir(parents=True, exist_ok=True)


settings = Settings()


def find_ffmpeg() -> str:
    """Locate ffmpeg.exe on PATH or in the WinGet Gyan.FFmpeg package directory."""
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    winget_glob = list(
        Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/**/ffmpeg.exe")
    )
    if winget_glob:
        return str(winget_glob[0])
    raise RuntimeError(
        "FFmpeg was not found on PATH. Restart your terminal or install FFmpeg (Gyan.FFmpeg)."
    )
