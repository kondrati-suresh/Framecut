"""Ideas-only generator: sends fresh viral Shorts ideas, hooks, and scripts to Telegram."""

from __future__ import annotations

import argparse
import json
import os
import re

import requests
from dotenv import load_dotenv

load_dotenv()

_FALLBACK_IDEAS = [
    {
        "title": "How Noise Cancellation Kills Sound 🎧",
        "style": "Technical 3D (@explainermonkee)",
        "hook": "Your headphones don't block noise—they fight sound with exact opposite sound.",
        "script": "Tiny microphones on your headphones listen to outside noise. A chip flips that sound wave upside down in microseconds. When both waves collide, they cancel each other into silence.",
        "hashtags": "#shorts #tech #science #wow3d",
    },
    {
        "title": "What Happens If You Hold Your Breath 🫁",
        "style": "Non-Technical 3D (@zackdfilms)",
        "hook": "After 30 seconds of holding your breath, your lungs aren't screaming for oxygen.",
        "script": "Carbon dioxide builds up inside your bloodstream and turns it slightly acidic. Your brain's chemoreceptors detect the spike and trigger the panic reflex to breathe.",
        "hashtags": "#shorts #humanbody #facts #wow3d",
    },
    {
        "title": "Why Satellites Never Fall Down 🛰️",
        "style": "Technical 3D (@explainermonkee)",
        "hook": "Satellites in orbit are actually falling toward Earth every single second.",
        "script": "They travel sideways at over 17,000 miles per hour. As gravity pulls them down, Earth's curved surface drops away at the exact same rate—so they keep missing the ground.",
        "hashtags": "#shorts #space #physics #wow3d",
    },
    {
        "title": "Why Your Fingers Wrinkle in Water 💧",
        "style": "Non-Technical 3D (@zackdfilms)",
        "hook": "Your fingers don't wrinkle in water because they absorb it like a sponge.",
        "script": "Your nervous system intentionally shrinks blood vessels under the skin. Those ridges act like rain-tire treads, giving your hands instant grip underwater.",
        "hashtags": "#shorts #science #facts #wow3d",
    },
]


def _generate_ideas(count: int, api_key: str, custom_idea: str = "") -> list[dict]:
    if not api_key:
        return _FALLBACK_IDEAS[:count]

    extra = f'Include "{custom_idea}" as Idea #1. ' if custom_idea else ""
    prompt = f"""{extra}Generate {count} fresh, globally viral YouTube Shorts ideas for the WOW3D channel, mixing:
- Technical 3D explainers (@explainermonkee style: hardware, engineering, space, everyday tech)
- Non-technical 3D human-body, nature, & mystery stories (@zackdfilms style)

Return ONLY valid JSON array of {count} objects:
[
  {{
    "title": "Catchy 5-8 word title with 1 emoji",
    "style": "Technical 3D or Non-Technical 3D",
    "hook": "Opening 2-second curiosity hook",
    "script": "3-4 crisp, fact-checked sentences (~60 words)",
    "hashtags": "#shorts #science #3d #wow3d"
  }}
]"""

    for model in ("gemini-flash-latest", "gemini-flash-lite-latest", "gemini-3.5-flash-lite"):
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
                timeout=30,
            )
            if not r.ok:
                continue
            text = (r.json()["candidates"][0]["content"]["parts"][0]["text"] or "[]").strip()
            fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, re.DOTALL)
            if fence:
                text = fence.group(1)
            parsed = json.loads(text)
            if isinstance(parsed, list) and parsed:
                return parsed[:count]
        except Exception:
            continue

    return _FALLBACK_IDEAS[:count]


def _send_telegram(token: str, chat_id: str, text: str) -> None:
    r = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text[:4000]},
        timeout=30,
    )
    if not r.ok:
        raise RuntimeError(f"Telegram sendMessage failed: {r.text}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--idea", default="")
    args = parser.parse_args()

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    tg_chat = os.environ["TELEGRAM_CHAT_ID"].strip()

    ideas = _generate_ideas(args.count, api_key, args.idea.strip())
    blocks = []
    for idx, item in enumerate(ideas, start=1):
        blocks.append(
            f"{idx}. {item['title']}\n"
            f"Style: {item.get('style', '3D')}\n"
            f"Hook: {item['hook']}\n"
            f"Script: {item['script']}\n"
            f"Tags: {item.get('hashtags', '#shorts #wow3d')}"
        )

    msg = "💡 WOW3D Fresh Video Ideas (No Video Rendered):\n\n" + "\n\n---\n\n".join(blocks)
    _send_telegram(tg_token, tg_chat, msg)
    print(f"Sent {len(ideas)} ideas to Telegram!")


if __name__ == "__main__":
    main()
