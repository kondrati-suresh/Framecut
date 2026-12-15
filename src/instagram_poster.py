"""Instagram Reels auto-uploader using the official Instagram Graph API."""

from __future__ import annotations

import time
from pathlib import Path

import requests

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


def upload_instagram_reel(
    video_path: Path,
    caption: str,
    ig_user_id: str,
    ig_access_token: str,
    public_video_base_url: str,
    poll_interval: int = 5,
    timeout_seconds: int = 180,
) -> str:
    """Publish a Reel via Instagram Graph API and return the published media ID."""
    if not ig_user_id or not ig_access_token:
        raise ValueError("IG_USER_ID and IG_ACCESS_TOKEN must be set in .env to post Reels.")
    if not public_video_base_url:
        raise ValueError(
            "PUBLIC_VIDEO_BASE_URL must be set in .env. Instagram Graph API requires a "
            "publicly reachable HTTPS URL pointing to the rendered MP4 (e.g., via "
            "cloudflared tunnel, ngrok, or an S3/R2 bucket)."
        )

    video_url = f"{public_video_base_url.rstrip('/')}/{video_path.name}"

    # Step 1: Create media container
    create_resp = requests.post(
        f"{GRAPH_API_BASE}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption[:2200],
            "share_to_feed": "true",
            "access_token": ig_access_token,
        },
        timeout=30,
    )
    create_data = create_resp.json()
    if not create_resp.ok or "id" not in create_data:
        raise RuntimeError(f"Instagram container creation failed: {create_data}")

    creation_id = create_data["id"]

    # Step 2: Poll until Instagram finishes processing the video
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        status_resp = requests.get(
            f"{GRAPH_API_BASE}/{creation_id}",
            params={
                "fields": "status_code,status",
                "access_token": ig_access_token,
            },
            timeout=30,
        )
        status_data = status_resp.json()
        code = status_data.get("status_code")
        if code == "FINISHED":
            break
        if code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram processing failed: {status_data}")
        time.sleep(poll_interval)
    else:
        raise TimeoutError(
            f"Instagram container {creation_id} did not finish processing within {timeout_seconds}s."
        )

    # Step 3: Publish the container
    pub_resp = requests.post(
        f"{GRAPH_API_BASE}/{ig_user_id}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": ig_access_token,
        },
        timeout=30,
    )
    pub_data = pub_resp.json()
    if not pub_resp.ok or "id" not in pub_data:
        raise RuntimeError(f"Instagram publish failed: {pub_data}")

    return str(pub_data["id"])
