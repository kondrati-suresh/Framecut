"""Cloud daily generator: creates 4 trending Shorts, uploads as Private, and sends to Telegram."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

import requests
from google import genai
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT_DIR = Path(__file__).resolve().parent
SKILL_DIR = ROOT_DIR / "faceless-shorts"
HOME_PROJECTS = Path.home() / "faceless-shorts"


def _run(cmd: list[str], cwd: Path | None = None, extra_env: dict | None = None) -> None:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}")


def _generate_topics_with_gemini(count: int, api_key: str) -> list[dict]:
    client = genai.Client(api_key=api_key)
    prompt = f"""Generate {count} globally viral, original 30-second YouTube Shorts story/explainer concepts.
Alternate between two styles:
- "night-file": eerie unsolved mysteries, sci-fi "what if", space/ocean anomalies (voice: am_onyx, music: tension)
- "inside-out": fascinating human body/science "what happens if..." facts (voice: am_michael, music: bed)

Return ONLY valid JSON array of {count} objects:
[
  {{
    "slug": "short-kebab-slug",
    "style": "night-file",
    "title": "Catchy 5-8 word title",
    "hashtags": ["#shorts", "#mystery", "#story"],
    "lines": [
      {{"text": "Spoken sentence part one,", "caps": "SPOKEN *PART | ONE"}},
      {{"text": "spoken sentence part two.", "caps": "PART *TWO"}}
    ]
  }}
]
Each video must have 6-8 lines (~70-90 words total), no copyrighted characters, and 1-3 word caps with one *highlighted word per chunk.
"""
    resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
    raw = (resp.text or "[]").strip()
    fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", raw, re.DOTALL)
    if fence:
        raw = fence.group(1)
    return json.loads(raw)[:count]


def _get_youtube_service():
    client_id = os.environ["YT_CLIENT_ID"].strip()
    client_secret = os.environ["YT_CLIENT_SECRET"].strip()
    refresh_token = os.environ["YT_REFRESH_TOKEN"].strip()

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=[
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube",
        ],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def _upload_private_short(youtube, video_path: Path, title: str, tags: list[str]) -> str:
    clean_title = title.strip()
    if "#shorts" not in clean_title.lower():
        clean_title = f"{clean_title[:90]} #Shorts"
    body = {
        "snippet": {
            "title": clean_title[:100],
            "description": f"{clean_title}\n\n#Shorts",
            "tags": [t.lstrip("#") for t in tags[:10]],
            "categoryId": "24",
        },
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _status, resp = req.next_chunk()
    return str(resp["id"])


def _send_telegram_video(token: str, chat_id: str, video_path: Path, caption: str) -> None:
    with video_path.open("rb") as f:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendVideo",
            data={"chat_id": chat_id, "caption": caption[:1024]},
            files={"video": (video_path.name, f, "video/mp4")},
            timeout=120,
        )
    if not r.ok:
        raise RuntimeError(f"Telegram sendVideo failed: {r.text}")


def _send_telegram_post_button(token: str, chat_id: str, items: list[tuple[str, str]]) -> None:
    ids = ",".join(vid for _title, vid in items)
    lines = "\n".join(f"• {title}" for title, _vid in items)
    r = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": f"Today's {len(items)} Shorts are ready for review:\n\n{lines}\n\nTap Post Now to publish all {len(items)} publicly on YouTube!",
            "reply_markup": {
                "inline_keyboard": [[{"text": "Post Now", "callback_data": f"POST:{ids}"}]]
            },
        },
        timeout=30,
    )
    if not r.ok:
        raise RuntimeError(f"Telegram sendMessage failed: {r.text}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=4)
    args = parser.parse_args()

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    tg_chat = os.environ["TELEGRAM_CHAT_ID"].strip()

    if not gemini_key:
        raise RuntimeError("GEMINI_API_KEY secret is required for cloud topic generation.")

    topics = _generate_topics_with_gemini(args.count, gemini_key)
    youtube = _get_youtube_service()
    staged: list[tuple[str, str]] = []

    for idx, topic in enumerate(topics, start=1):
        slug = re.sub(r"[^a-z0-9-]+", "-", topic["slug"].lower()).strip("-")
        style = topic["style"] if topic["style"] in {"inside-out", "night-file"} else "inside-out"
        proj_dir = HOME_PROJECTS / slug

        _run(["bash", str(SKILL_DIR / "scripts" / "new_video.sh"), style, slug], cwd=ROOT_DIR)

        script_path = proj_dir / "script.json"
        script_data = json.loads(script_path.read_text(encoding="utf-8"))
        script_data["title"] = topic["title"]
        script_data["lines"] = topic["lines"]
        script_path.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

        _run([str(SKILL_DIR / "scripts" / "py"), str(SKILL_DIR / "scripts" / "voice.py"), str(proj_dir)], cwd=ROOT_DIR)
        _run([str(SKILL_DIR / "scripts" / "py"), str(SKILL_DIR / "scripts" / "words.py"), str(proj_dir)], cwd=ROOT_DIR)
        _run(["node", "tools/capture.mjs", "check"], cwd=proj_dir)
        _run(["node", "tools/capture.mjs", "cues"], cwd=proj_dir)
        _run([str(SKILL_DIR / "scripts" / "py"), "tools/mix.py", "."], cwd=proj_dir)

        render_env = {"SOFTWARE_GL": "1", "QS": "&res=0.6&aa=0&shadow=1024", "FPS": "24"} if style == "night-file" else {}
        out_mp4 = proj_dir / "renders" / f"{slug}.mp4"
        _run(["node", "tools/capture.mjs", "video", f"renders/{slug}.mp4"], cwd=proj_dir, extra_env=render_env)

        vid_id = _upload_private_short(youtube, out_mp4, topic["title"], topic.get("hashtags", ["shorts"]))
        _send_telegram_video(tg_token, tg_chat, out_mp4, f"{idx}/{len(topics)}: {topic['title']}")
        staged.append((topic["title"], vid_id))

    _send_telegram_post_button(tg_token, tg_chat, staged)
    print("Cloud daily batch complete:", staged)


if __name__ == "__main__":
    main()
