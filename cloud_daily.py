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
    prompt = f"""Generate {count} globally viral, original 30-second YouTube Shorts concepts mixing:
1. Mind-blowing science facts & universal truths (physics, space, human body, technology, everyday phenomena — e.g. "How noise cancellation actually works", "Why time slows near a black hole") -> use style "inside-out" (voice: am_michael, music: bed)
2. Gripping mystery & sci-fi short stories (e.g. "The hotel room that doesn't exist", "A phone call from tomorrow", "The robot that wanted to be human") -> use style "night-file" (voice: am_onyx, music: tension)

Alternate styles evenly across the {count} videos so the channel has both facts/universal truths and stories.

Return ONLY valid JSON array of {count} objects:
[
  {{
    "slug": "short-kebab-slug",
    "style": "inside-out",
    "title": "Catchy 5-8 word title",
    "hashtags": ["#shorts", "#facts", "#science"],
    "lines": [
      {{"text": "Spoken sentence part one,", "caps": "SPOKEN *PART | ONE"}},
      {{"text": "spoken sentence part two.", "caps": "PART *TWO"}}
    ]
  }}
]
Each video must have 6-8 lines (~70-90 words total), no copyrighted characters, and 1-3 word caps with one *highlighted word per chunk.
"""
    resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    raw = (resp.text or "[]").strip()
    fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", raw, re.DOTALL)
    if fence:
        raw = fence.group(1)
    return json.loads(raw)[:count]


def _extract_keywords(lines: list[dict]) -> list[str]:
    keywords: list[str] = []
    for line in lines:
        m = re.search(r"\*([A-Za-z0-9'-]+)", line.get("caps", ""))
        word = m.group(1).upper() if m else line.get("text", "FACT").split()[0].upper()
        keywords.append(word[:12])
    return keywords


def _build_dynamic_inside_out_shots(keywords: list[str]) -> str:
    kw_json = json.dumps(keywords)
    return f"""import {{ ctx, C, clamp, eob, bigText }} from './core/lib.js';
import {{ L }} from './core/timing.js';
import * as K from './core/kit.js';

const KEYWORDS = {kw_json};

export function buildShots() {{
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {{}}) => CUES.push({{ t: +t.toFixed(3), type, ...o }});
  const cut = (i) => (i === 0 ? 0 : L(i) - 0.08);

  KEYWORDS.forEach((kw, i) => {{
    const st = cut(i);
    const isXray = i % 2 === 1;
    const isLast = i === KEYWORDS.length - 1;
    add({{
      id: `S${{String(i + 1).padStart(2, '0')}}`,
      at: st,
      cam: [540, isXray ? 1020 : 820],
      zoom: isXray ? 0.22 : 0,
      note: `dynamic shot ${{i + 1}}: ${{kw}}`,
      draw(lt, d, t) {{
        if (isXray) {{
          K.xray(t);
          K.man({{ x: 540, y: 1120, s: 1.5, xray: true, eyes: 'wide', mouth: 'o', brow: 1, pulse: Math.abs(Math.sin(lt * 5)) * 0.7 }});
          bigText(kw, 540, 480, 92, C.yellow, -0.06, eob(clamp(lt / 0.25)));
        }} else {{
          K.room();
          K.man({{
            x: 540,
            y: 1180,
            s: 1.6,
            eyes: isLast ? 'n' : 'wide',
            mouth: isLast ? 'smile' : 'o',
            arm: isLast ? K.ARM.wave : K.ARM.down,
            finger: isLast ? 0 : Math.sin(lt * 8) * 0.25,
          }});
          bigText(kw, 540, 500, 92, i === 0 ? C.red : C.ink, 0.06, eob(clamp(lt / 0.25)));
        }}
      }},
    }});
    if (i > 0) cue(st, 'whoosh');
    cue(st + 0.2, 'pop', {{ gain: 0.5 }});
  }});

  return {{ shots: S, cues: CUES }};
}}
"""


def _build_dynamic_night_file_shots(title: str, keywords: list[str]) -> str:
    kw_json = json.dumps(keywords)
    safe_title = json.dumps(title[:22].upper())
    return f"""import * as THREE from 'three';
import {{ ctx, setCtx, clamp, lerp, seg, eio, eob }} from './core/lib.js';
import {{ L }} from './core/timing.js';
import {{ camera }} from './core/engine.js';
import {{ Human }} from './core/human.js';
import * as SETS from './core/sets3d.js';
import * as K from './core/kit.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z), lerpV = (a, b, k) => a.clone().lerp(b, k);
const NIGHT = {{ exposure: 1.25, bloom: 0.85, bloomThreshold: 0.55, vignette: 0.6, grain: 0.05, warm: 0 }};
const KEYWORDS = {kw_json};
const CASE_TITLE = {safe_title};

export function buildShots(E) {{
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {{}}) => CUES.push({{ t: +t.toFixed(3), type, ...o }});
  const cut = (i) => (i === 0 ? 0 : L(i) - 0.1);
  const cam = camera(36);

  const HN = SETS.houseNight();
  const CR = SETS.corridor();
  const CW = SETS.caseWall([0, 1, 2].map((k) => {{
    const c = document.createElement('canvas'); c.width = 360; c.height = 420;
    const g = c.getContext('2d'), prev = ctx; setCtx(g);
    g.fillStyle = '#D8CFBA'; g.fillRect(0, 0, 360, 420);
    g.save(); g.translate(180, 210); g.scale(1.5, 1.5);
    K.polaroid(0, 0, 1, 0, ['glow', 'house', 'dark'][k]);
    g.restore(); setCtx(prev); return c;
  }}));

  const subject = new Human({{ face: false }});
  subject.setAllMaterial(SETS.subjectMat());
  HN.scene.add(subject.group);

  const walker = new Human({{ face: false }});
  walker.setAllMaterial(SETS.subjectMat());
  CR.scene.add(walker.group);

  const render = (scene, focusP, extra = {{}}) => {{
    const fov = extra.fov || 36;
    if (cam.fov !== fov) {{ cam.fov = fov; cam.updateProjectionMatrix(); }}
    E.render(scene, cam, {{ ...NIGHT, focus: cam.position.distanceTo(focusP), aperture: 0.0012, ...extra }});
  }};

  KEYWORDS.forEach((kw, i) => {{
    const st = cut(i);
    const isLast = i === KEYWORDS.length - 1;
    const mode = isLast ? 3 : i % 3;
    add({{
      id: `S${{String(i + 1).padStart(2, '0')}}`,
      at: st,
      note: `night-file shot ${{i + 1}}: ${{kw}}`,
      draw(lt, d, t, blit) {{
        if (mode === 0) {{
          subject.group.visible = true;
          subject.group.position.set(0, 0, -2.3);
          subject.pose({{ spine: [-3, 0, 0], shL: [10, 0, 4], shR: [10, 0, -4], elL: 16, elR: 16 }});
          cam.position.copy(lerpV(V3(0.35, 1.55, 1.8), V3(0.15, 1.48, 0.6), eio(lt / d)));
          cam.lookAt(0, 1.15, -2.3);
          render(HN.scene, V3(0, 1.15, -2.3), {{ fov: 50 }});
          blit();
          K.dateStamp(kw, CASE_TITLE, clamp(lt / 1.2), 80, 300);
        }} else if (mode === 1) {{
          walker.group.visible = true;
          walker.group.rotation.y = Math.PI;
          walker.group.position.set(0, 0, lerp(-1.5, -4.5, lt / d));
          walker.walk(lt * 4.5, 0.7);
          cam.position.copy(lerpV(V3(0.2, 1.55, 1.0), V3(0.1, 1.5, -0.7), eio(lt / d)));
          cam.lookAt(0, 1.15, -4.5);
          render(CR.scene, walker.group.position.clone().add(V3(0, 1.2, 0)), {{ fov: 56 }});
          blit();
        }} else if (mode === 2) {{
          cam.position.copy(lerpV(V3(0.35, 0.25, 9.0), V3(0.15, 0.2, 7.2), eio(lt / d)));
          cam.lookAt(0, 0.2, 0);
          render(CW.scene, V3(0, 0.2, 0), {{ bloom: 0.4 }});
          blit();
          K.dateStamp(kw, 'CLASSIFIED FILE', clamp(lt / 1.2), 80, 300);
        }} else {{
          cam.position.set(0.1, 0.1, 6.5); cam.lookAt(0, 0.1, 0);
          render(CW.scene, V3(0, 0, 0), {{ bloom: 0.4, aperture: 0.01, maxblur: 0.014, exposure: 0.9 }});
          blit();
          K.caseFile(540, lerp(1500, 860, eob(seg(lt, 0, 0.45))), 1.3, CASE_TITLE, seg(lt, 0.7, 1.0), -0.04);
        }}
      }},
    }});
    if (i > 0) cue(st, 'whoosh', {{ gain: 0.5 }});
    cue(st + 0.3, isLast ? 'slam' : 'tock', {{ gain: 0.45 }});
  }});

  return {{ shots: S, cues: CUES }};
}}
"""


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

        keywords = _extract_keywords(topic["lines"])
        shots_code = (
            _build_dynamic_night_file_shots(topic["title"], keywords)
            if style == "night-file"
            else _build_dynamic_inside_out_shots(keywords)
        )
        (proj_dir / "src" / "shots.js").write_text(shots_code, encoding="utf-8")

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
