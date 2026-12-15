"""Send a rendered Short MP4 preview + Post Now button directly to Telegram."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")


def send_video_preview(video_path: Path, caption: str, youtube_id: str = "") -> dict:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise ValueError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env")

    data: dict[str, str] = {
        "chat_id": chat_id,
        "caption": caption[:1024],
    }
    if youtube_id:
        data["reply_markup"] = json.dumps(
            {
                "inline_keyboard": [
                    [{"text": "Post Now", "callback_data": f"POST:{youtube_id}"}]
                ]
            }
        )

    with video_path.open("rb") as f:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data=data,
            files={"video": (video_path.name, f, "video/mp4")},
            timeout=120,
        )
    result = resp.json()
    if not resp.ok or not result.get("ok"):
        raise RuntimeError(f"Telegram sendVideo failed: {result}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a Short MP4 preview to Telegram.")
    parser.add_argument("--file", required=True, help="Path to MP4 file.")
    parser.add_argument("--caption", default="Ready for review!", help="Message caption.")
    parser.add_argument("--youtube-id", default="", help="Staged private YouTube video ID.")
    args = parser.parse_args()

    res = send_video_preview(Path(args.file), args.caption, args.youtube_id)
    print("Sent to Telegram! message_id:", res["result"]["message_id"])


if __name__ == "__main__":
    main()
