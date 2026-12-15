"""Postiz Public API client for scheduling & publishing to YouTube and Instagram."""

from __future__ import annotations

import time
from pathlib import Path

import requests


def upload_media_to_postiz(
    video_path: Path,
    api_key: str,
    base_url: str = "https://api.postiz.com",
    poll_interval: int = 4,
    timeout_seconds: int = 180,
) -> dict:
    """Upload a local MP4 to Postiz and wait until processing is ready."""
    if not api_key:
        raise ValueError("POSTIZ_API_KEY must be set in .env to use Postiz.")

    root = base_url.rstrip("/")
    headers = {"Authorization": api_key}

    with video_path.open("rb") as f:
        resp = requests.post(
            f"{root}/public/v1/upload",
            headers=headers,
            data={"adjust": "true"},
            files={"file": (video_path.name, f, "video/mp4")},
            timeout=120,
        )

    data = resp.json()
    if not resp.ok or "id" not in data:
        raise RuntimeError(f"Postiz media upload failed: {data}")

    media_id = data["id"]
    deadline = time.time() + timeout_seconds
    while data.get("status") == "processing" and time.time() < deadline:
        time.sleep(poll_interval)
        status_resp = requests.get(
            f"{root}/public/v1/media/{media_id}/status",
            headers=headers,
            timeout=30,
        )
        if status_resp.ok:
            data = status_resp.json()

    return data


def post_via_postiz(
    video_path: Path,
    title: str,
    caption: str,
    tags: list[str],
    api_key: str,
    base_url: str = "https://api.postiz.com",
    youtube_integration_id: str = "",
    instagram_integration_id: str = "",
    post_type: str = "now",
    schedule_date: str | None = None,
    youtube_privacy: str = "public",
) -> dict:
    """Upload a video to Postiz and publish/schedule to YouTube and/or Instagram."""
    if not youtube_integration_id and not instagram_integration_id:
        raise ValueError(
            "Set POSTIZ_YOUTUBE_ID and/or POSTIZ_INSTAGRAM_ID in .env to post via Postiz."
        )

    media = upload_media_to_postiz(video_path, api_key=api_key, base_url=base_url)
    media_ref = [{"id": media["id"], "path": media["path"]}]

    posts_payload: list[dict] = []
    if youtube_integration_id:
        yt_title = title.strip()
        if "#shorts" not in yt_title.lower():
            yt_title = f"{yt_title[:90]} #Shorts"
        posts_payload.append(
            {
                "integration": {"id": youtube_integration_id},
                "value": [{"content": caption[:5000], "image": media_ref}],
                "settings": {
                    "__type": "youtube",
                    "title": yt_title[:100],
                    "type": youtube_privacy,
                    "tags": [t.lstrip("#") for t in tags[:15]],
                },
            }
        )

    if instagram_integration_id:
        posts_payload.append(
            {
                "integration": {"id": instagram_integration_id},
                "value": [{"content": caption[:2200], "image": media_ref}],
                "settings": {
                    "__type": "instagram",
                    "post_type": "post",
                },
            }
        )

    body: dict = {"type": post_type, "posts": posts_payload}
    if post_type == "schedule" and schedule_date:
        body["date"] = schedule_date

    root = base_url.rstrip("/")
    resp = requests.post(
        f"{root}/public/v1/posts",
        headers={"Authorization": api_key, "Content-Type": "application/json"},
        json=body,
        timeout=60,
    )
    result = resp.json()
    if not resp.ok:
        raise RuntimeError(f"Postiz post creation failed: {result}")
    return result
