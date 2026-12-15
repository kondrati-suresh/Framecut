"""Direct YouTube Shorts uploader for rendered animated Shorts (uses token.json)."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.config import settings
from src.youtube_poster import upload_youtube_short


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Upload a rendered MP4 Short directly to YouTube using saved OAuth credentials."
    )
    parser.add_argument("--file", required=True, help="Path to the rendered MP4 file.")
    parser.add_argument("--title", required=True, help="YouTube Short title.")
    parser.add_argument("--description", default="", help="Video description.")
    parser.add_argument("--tags", nargs="*", default=["shorts"], help="Hashtags/tags.")
    parser.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        default=settings.youtube_privacy_status,
        help="YouTube visibility.",
    )
    parser.add_argument(
        "--category",
        default="27",
        help="YouTube category ID (27=Education, 23=Comedy, 22=People & Blogs).",
    )
    args = parser.parse_args()

    video_path = Path(args.file).expanduser().resolve()
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    vid_id = upload_youtube_short(
        video_path=video_path,
        title=args.title,
        description=args.description,
        tags=args.tags,
        client_secrets_file=settings.root_dir / settings.youtube_client_secrets_file,
        token_file=settings.root_dir / "token.json",
        privacy_status=args.privacy,
        category_id=args.category,
    )
    print(f"Uploaded to YouTube: https://youtube.com/shorts/{vid_id}")


if __name__ == "__main__":
    main()
