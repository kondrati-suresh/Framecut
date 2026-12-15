"""End-to-end faceless clipping & auto-posting pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.clip_finder import ClipCandidate, find_viral_clips
from src.clipsai_engine import run_clipsai_pipeline
from src.config import settings
from src.downloader import download_video
from src.editor import render_vertical_clip
from src.instagram_poster import upload_instagram_reel
from src.postiz_poster import post_via_postiz
from src.transcriber import transcribe_video
from src.youtube_poster import upload_youtube_short


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download a long-form video, extract viral vertical clips, burn captions, and post to YouTube Shorts & Instagram Reels."
    )
    parser.add_argument("--url", required=True, help="YouTube/podcast/stream URL to clip.")
    parser.add_argument("--clips", type=int, default=3, help="Number of clips to generate (default: 3).")
    parser.add_argument("--min-dur", type=int, default=25, help="Minimum clip duration in seconds.")
    parser.add_argument("--max-dur", type=int, default=58, help="Maximum clip duration in seconds.")
    parser.add_argument(
        "--engine",
        choices=["fast", "clipsai"],
        default="fast",
        help="Clipping engine: 'fast' (faster-whisper + FFmpeg + LLM, default) or 'clipsai' (ClipsAI library).",
    )
    parser.add_argument(
        "--crop-mode",
        choices=["crop", "blur"],
        default="crop",
        help="9:16 framing mode for 'fast' engine: 'crop' or 'blur'.",
    )
    parser.add_argument(
        "--post",
        nargs="*",
        choices=["youtube", "instagram", "postiz"],
        default=[],
        help="Platforms to auto-post to (e.g. --post postiz, or --post youtube instagram).",
    )
    parser.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        default=None,
        help="Override YOUTUBE_PRIVACY_STATUS from .env.",
    )
    parser.add_argument(
        "--schedule",
        default=None,
        help="ISO-8601 UTC timestamp for Postiz scheduled posting (e.g. 2026-12-16T14:00:00Z).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings.ensure_dirs()

    print(f"[1/5] Downloading source video via yt-dlp: {args.url}")
    video = download_video(args.url, settings.downloads_dir)
    print(f"      Saved: {video.filepath} ({video.duration:.1f}s)")

    rendered_items: list[tuple[ClipCandidate, Path]] = []

    if args.engine == "clipsai":
        print("[2/5] Running ClipsAI (Transcriber + ClipFinder + MediaEditor)...")
        rendered_items = run_clipsai_pipeline(
            source_video=video.filepath,
            output_dir=settings.output_dir,
            video_id=video.video_id,
            num_clips=args.clips,
            min_dur=args.min_dur,
            max_dur=args.max_dur,
            pyannote_token=settings.hf_token,
        )
    else:
        cache_path = settings.temp_dir / f"{video.video_id}.transcript.json"
        print(f"[2/5] Transcribing with faster-whisper ({settings.whisper_model})...")
        segments = transcribe_video(
            video.filepath,
            model_size=settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            cache_path=cache_path,
        )
        print(f"      Transcribed {len(segments)} segments.")

        print(f"[3/5] Selecting top {args.clips} viral clips...")
        clips = find_viral_clips(
            segments=segments,
            video_title=video.title,
            video_duration=video.duration,
            cfg=settings,
            num_clips=args.clips,
            min_dur=args.min_dur,
            max_dur=args.max_dur,
        )
        if not clips:
            raise RuntimeError("No clips could be selected from the transcript.")

        for idx, clip in enumerate(clips, start=1):
            out_file = settings.output_dir / f"{video.video_id}_clip_{idx}.mp4"
            print(
                f"[4/5] Rendering clip {idx}/{len(clips)} "
                f"({clip.start:.1f}s -> {clip.end:.1f}s): {clip.title}"
            )
            render_vertical_clip(
                source_video=video.filepath,
                clip=clip,
                segments=segments,
                output_path=out_file,
                temp_dir=settings.temp_dir,
                crop_mode=args.crop_mode,
            )
            rendered_items.append((clip, out_file))

    manifest: list[dict] = []
    for clip, out_file in rendered_items:
        record: dict = {
            "file": str(out_file),
            "title": clip.title,
            "caption": clip.caption,
            "hashtags": clip.hashtags,
            "start": clip.start,
            "end": clip.end,
            "reason": clip.reason,
            "youtube_id": None,
            "instagram_id": None,
            "postiz_response": None,
        }

        hashtag_str = " ".join(clip.hashtags)
        full_caption = f"{clip.caption}\n\n{hashtag_str}".strip()
        privacy = args.privacy or settings.youtube_privacy_status

        if "postiz" in args.post:
            print("      Uploading & scheduling/posting via Postiz...")
            postiz_res = post_via_postiz(
                video_path=out_file,
                title=clip.title,
                caption=f"{full_caption}\n\nSource: {video.channel}",
                tags=clip.hashtags,
                api_key=settings.postiz_api_key,
                base_url=settings.postiz_base_url,
                youtube_integration_id=settings.postiz_youtube_id,
                instagram_integration_id=settings.postiz_instagram_id,
                post_type="schedule" if args.schedule else "now",
                schedule_date=args.schedule,
                youtube_privacy=privacy,
            )
            record["postiz_response"] = postiz_res
            print("      Postiz submission complete.")

        if "youtube" in args.post:
            print("      Uploading to YouTube Shorts (Direct API)...")
            yt_id = upload_youtube_short(
                video_path=out_file,
                title=clip.title,
                description=f"{full_caption}\n\nSource: {video.channel}",
                tags=clip.hashtags,
                client_secrets_file=Path(settings.root_dir / settings.youtube_client_secrets_file),
                token_file=settings.root_dir / "token.json",
                privacy_status=privacy,
            )
            record["youtube_id"] = yt_id
            print(f"      YouTube uploaded: https://youtube.com/shorts/{yt_id}")

        if "instagram" in args.post:
            print("      Uploading to Instagram Reels (Direct API)...")
            ig_id = upload_instagram_reel(
                video_path=out_file,
                caption=full_caption,
                ig_user_id=settings.ig_user_id,
                ig_access_token=settings.ig_access_token,
                public_video_base_url=settings.public_video_base_url,
            )
            record["instagram_id"] = ig_id
            print(f"      Instagram Reel published: media_id={ig_id}")

        manifest.append(record)

    manifest_path = settings.output_dir / f"{video.video_id}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[5/5] Done! Rendered {len(manifest)} clip(s). Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
