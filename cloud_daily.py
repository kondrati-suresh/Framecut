"""Cloud generator: creates trending Shorts (facts, truths, stories) and sends MP4s to Telegram."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

import requests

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


_FALLBACK_TOPICS = [
    {
        "slug": "what-happens-swallow-gum-fast",
        "style": "inside-out",
        "title": "What Happens If You Swallow Gum?",
        "description": "Does swallowed gum really stay in your stomach for 7 years? #Shorts #Science #WOW3D",
        "hashtags": ["#shorts", "#science", "#facts", "#wow3d"],
        "lines": [
            {"text": "What happens if you swallow your gum?", "caps": "SWALLOW *GUM?"},
            {"text": "It slides down your throat into strong stomach acid.", "caps": "STRONG *ACID"},
            {"text": "The sugar dissolves fast, but the rubber base stays intact.", "caps": "RUBBER *BASE"},
            {"text": "No, it does not stay there for seven years.", "caps": "TOTAL *MYTH"},
            {"text": "Your gut simply pushes it out in a few days.", "caps": "PUSHED *OUT"},
        ],
    },
    {
        "slug": "why-ears-pop-on-planes-fast",
        "style": "inside-out",
        "title": "Why Your Ears Pop On Planes",
        "description": "The real reason your ears pop during takeoff and landing. #Shorts #Science #WOW3D",
        "hashtags": ["#shorts", "#science", "#facts", "#wow3d"],
        "lines": [
            {"text": "Why do your ears pop when a plane climbs?", "caps": "EARS *POP?"},
            {"text": "As altitude rises, cabin air pressure drops fast.", "caps": "PRESSURE *DROPS"},
            {"text": "Air trapped behind your eardrum pushes outward.", "caps": "EARDRUM *PUSH"},
            {"text": "Swallowing opens a tiny tube to balance the pressure.", "caps": "TUBE *OPENS"},
            {"text": "And that sudden pop is the pressure equalizing.", "caps": "EQUAL *PRESSURE"},
        ],
    },
]


def _generate_topics_with_gemini(count: int, api_key: str, custom_idea: str = "") -> list[dict]:
    idea_instruction = (
        f'The owner specifically requested this topic for video #1: "{custom_idea}". '
        if custom_idea
        else ""
    )
    prompt = f"""{idea_instruction}Generate {count} globally viral, original 30-second 3D YouTube Shorts concepts for the WOW3D channel modeled directly on the pacing, hooks, and topics of @explainermonkee and @zackdfilms:

1. Technical 3D Explainers (@explainermonkee style -> style "deep-dive"):
   - Hardware, engineering, space, everyday tech mysteries (e.g. "What's Inside a $129 USB-C Cable?", "How Rockets Catch Boosters Mid-Air", "Why GPUs Beat CPUs at 3D", "How Noise Cancellation Kills Sound").
2. Non-Technical 3D Science, Body, Nature & Gripping Stories (@zackdfilms style -> alternate "deep-dive" and "night-file"):
   - Mind-blowing "What if..." & survival/nature/illusion explainers (e.g. "What If You Wrapped a Rope Around Earth?", "Why Quicksand Mud Flats Trap You", "How the Hollow Mask Illusion Tricks Your Brain", "The Hotel Room That Doesn't Exist").

Rules for EVERY video:
- Title: 5-8 punchy words + 1 fitting emoji (e.g. "What If You Wrapped Earth in Rope? 🤯").
- Line 0 MUST be an instant 2-second hook question or shocking visual premise.
- 6-7 crisp lines (~65-85 words total), conversational like explaining to a friend, with a surprising payoff at the end.
- 1-3 word caps with ONE *highlighted word per chunk.
- Completely original scripts (never copy existing creators' scripts).

Return ONLY valid JSON array of {count} objects:
[
  {{
    "slug": "short-kebab-slug",
    "style": "deep-dive",
    "title": "Catchy 5-8 word title 😮",
    "description": "1-2 engaging sentences + hashtags for YouTube Shorts",
    "hashtags": ["#shorts", "#3d", "#wow3d"],
    "lines": [
      {{"text": "Spoken sentence part one,", "caps": "SPOKEN *PART | ONE"}},
      {{"text": "spoken sentence part two.", "caps": "PART *TWO"}}
    ]
  }}
]
"""
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}",
        json={
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        },
        timeout=60,
    )
    data = r.json()
    if not r.ok:
        print(f"Gemini API warning ({r.status_code}), using built-in fallback topic: {data}")
        return _FALLBACK_TOPICS[:count]
    raw = (data["candidates"][0]["content"]["parts"][0]["text"] or "[]").strip()
    fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", raw, re.DOTALL)
    if fence:
        raw = fence.group(1)
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list) and parsed:
            return parsed[:count]
    except json.JSONDecodeError as exc:
        print(f"Gemini JSON parse warning ({exc}), using fallback topic.")
    return _FALLBACK_TOPICS[:count]


def _generate_custom_3d_shots_with_gemini(
    style: str, title: str, lines: list[dict], api_key: str
) -> str | None:
    """Ask Gemini to write a unique, topic-specific 3D shots.js for deep-dive or night-file."""
    lines_desc = "\n".join(f"Line {i}: {l['text']}" for i, l in enumerate(lines))
    if style == "deep-dive":
        api_guide = """Available imports & helpers in deep-dive:
import * as THREE from 'three';
import { ctx, W, H, clamp, lerp, seg, eo, eio, eob } from './core/lib.js';
import { L, T } from './core/timing.js';
import { camera } from './core/engine.js';
import { Human } from './core/human.js';
import * as SETS from './core/sets.js';
import { label, pill, warning, blackout } from './core/look2d.js';

Setup:
- K = SETS.kitchen(E), hero = new Human({{}}), K.scene.add(hero.group) (hero at (0.1,0,-0.6))
- X = SETS.xrayStage(E), xh = new Human({{}}), xmat = SETS.xrayMaterial(), xh.setBodyMaterial(xmat), I = SETS.insides(), xh.spine.add(I.group), X.scene.add(xh.group)
- VS = SETS.vessel(E) (VS.update(t, camZ, co2, dark))
- IMPORTANT FOR VISUAL QUALITY: Build custom 3D props & particles in Three.js (e.g. THREE.Mesh with BoxGeometry/CylinderGeometry/SphereGeometry/TorusGeometry + MeshStandardMaterial with emissive glow, rotating/moving with `lt` and `t`) inside K.scene, X.scene, or a dedicated THREE.Scene with directional + point lights for technical/space/hardware topics (@explainermonkee style) or human/nature topics (@zackdfilms style)!
- hero.pose({{ spine:[x,y,z], head:[x,y,z], shL:[x,y,z], elL:deg, shR:[x,y,z], elR:deg, lid:num, look:[x,y] }})
- I.lungs (array of 2), I.heart, I.stomach can be scaled/pulsed!
- NEVER call Wd(...). Use ONLY cut(i) = (i===0 ? 0 : L(i)-0.08) for shot `at` times!
- Every shot MUST smoothly move the camera (orbit, push-in, or pan) and call E.render(scene, cam, look) then blit() before any 2D pill/label/warning!"""
    else:
        api_guide = """Available imports & helpers in night-file:
import * as THREE from 'three';
import { ctx, setCtx, W, H, clamp, lerp, seg, eo, eio, eob, rr } from './core/lib.js';
import { L, T } from './core/timing.js';
import { camera } from './core/engine.js';
import { Human } from './core/human.js';
import * as SETS from './core/sets3d.js';
import * as K from './core/kit.js';

Setup:
- SETS.houseNight(), SETS.corridor(), SETS.caseWall(photoCanvases)
- new Human({ face: false }) with SETS.subjectMat() (glowing red) or SETS.witnessMat() (dark silhouette)
- 2D evidence overlays after blit(): K.dateStamp(top, sub, p, x, y), K.caseFile(x, y, s, label, stampP, rot), K.redCircle(x, y, rx, ry, p), K.polaroid(x, y, s, rot, 'glow'|'house'|'dark')
- NEVER call Wd(...). Use ONLY cut(i) = (i===0 ? 0 : L(i)-0.1) for shot `at` times!
- Every shot MUST move the camera and call E.render(scene, cam, ...) then blit()!"""

    prompt = f"""Write a complete, unique, topic-specific `src/shots.js` for the `{style}` 3D engine.
Title: {title}
Lines:
{lines_desc}

{api_guide}

Requirements:
1. Export `export function buildShots(E)` returning `{{ shots: S, cues: CUES }}`.
2. Create {len(lines)} distinct, creative shots (one per line `i = 0..{len(lines)-1}`) tailored specifically to what each line is describing—vary camera angles (close-up, orbit, overhead, macro, low-angle), character poses/walks, organ animations, custom 3D props, and 2D labels/pills/case-files so every video looks completely original.
3. NEVER use `Wd(...)` (it throws if a word isn't found). Use `cut(i)` and `lt` (local shot time) and `d` (shot duration).
4. Return ONLY raw JavaScript code (no markdown fences, no explanation).
"""
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}",
        json={"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
        timeout=60,
    )
    if not r.ok:
        return None
    data = r.json()
    code = (data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text") or "").strip()
    fence = re.search(r"```(?:js|javascript)?\s*(.*?)\s*```", code, re.DOTALL)
    if fence:
        code = fence.group(1).strip()
    return code if "export function buildShots" in code else None


def _extract_keywords(lines: list[dict]) -> list[str]:
    keywords: list[str] = []
    for line in lines:
        m = re.search(r"\*([A-Za-z0-9'-]+)", line.get("caps", ""))
        word = m.group(1).upper() if m else line.get("text", "FACT").split()[0].upper()
        keywords.append(word[:12])
    return keywords


def _build_dynamic_deep_dive_shots(keywords: list[str]) -> str:
    kw_json = json.dumps(keywords)
    return f"""import * as THREE from 'three';
import {{ clamp, lerp, seg, eo, eio, eob }} from './core/lib.js';
import {{ L }} from './core/timing.js';
import {{ camera }} from './core/engine.js';
import {{ Human }} from './core/human.js';
import * as SETS from './core/sets.js';
import {{ pill, warning }} from './core/look2d.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const lerpV = (a, b, k) => a.clone().lerp(b, k);
const KEYWORDS = {kw_json};

export function buildShots(E) {{
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {{}}) => CUES.push({{ t: +t.toFixed(3), type, ...o }});
  const cut = (i) => (i === 0 ? 0 : L(i) - 0.08);
  const cam = camera(30);

  const KLOOK = {{ aperture: 0.003, maxblur: 0.01, bloom: 0.2 }};
  const XLOOK = {{ aperture: 0.0015, bloom: 0.55, bloomThreshold: 0.4, vignette: 0.45 }};
  const VLOOK = {{ aperture: 0.005, maxblur: 0.012, bloom: 0.6, bloomThreshold: 0.5, focus: 3.2 }};

  const K = SETS.kitchen(E);
  const hero = new Human({{}});
  hero.group.position.set(0.1, 0, -0.6);
  K.scene.add(hero.group);

  const X = SETS.xrayStage(E);
  const xh = new Human({{}});
  const xmat = SETS.xrayMaterial();
  xh.setBodyMaterial(xmat);
  const I = SETS.insides();
  xh.spine.add(I.group);
  X.scene.add(xh.group);

  const VS = SETS.vessel(E);
  const CYAN = new THREE.Color('#4FD1E8');
  const RED = new THREE.Color('#FF3B3B');
  const FACE = V3(0.1, 1.68, -0.6);

  KEYWORDS.forEach((kw, i) => {{
    const st = cut(i);
    const isLast = i === KEYWORDS.length - 1;
    // Cycle: Real world (kitchen) -> Cyan X-ray -> Inside blood vessel -> back to Real world
    const mode = isLast ? 0 : i % 3;
    add({{
      id: `S${{String(i + 1).padStart(2, '0')}}`,
      at: st,
      note: `deep-dive 3D shot ${{i + 1}}: ${{kw}}`,
      draw(lt, d, t, blit) {{
        if (mode === 0) {{
          const k = eo(seg(lt, 0.05, 0.8));
          hero.pose({{ head: [-4 * k, 4 * Math.sin(lt * 2), 0], lid: isLast ? 0 : -0.25 }});
          cam.position.copy(lerpV(V3(0.45, 1.68, 0.55), V3(0.28, 1.66, 0.16), eio(lt / d)));
          cam.lookAt(FACE);
          E.render(K.scene, cam, {{ ...KLOOK, focus: cam.position.distanceTo(FACE) }});
          blit();
          pill(kw, 540, 1220, eob(seg(lt, 0.1, 0.35)), '#FFD43B', 'rgba(12,14,20,0.82)', 68);
        }} else if (mode === 1) {{
          const danger = i >= KEYWORDS.length - 2;
          xmat.uniforms.uCol.value.copy(danger ? RED : CYAN);
          I.heart.scale.setScalar(1 + 0.14 * Math.abs(Math.sin(lt * 6)));
          cam.position.copy(lerpV(V3(0.55, 1.5, 1.65), V3(0.25, 1.4, 1.05), eio(lt / d)));
          cam.lookAt(0, 1.33, 0);
          E.render(X.scene, cam, {{ ...XLOOK, focus: cam.position.distanceTo(V3(0, 1.33, 0)) }});
          blit();
          pill(kw, 540, 520, eob(seg(lt, 0.1, 0.35)), danger ? '#FF4D4D' : '#4FD1E8', 'rgba(12,14,20,0.82)', 64);
          if (danger) warning(540, 360, eob(seg(lt, 0.25, 0.5)));
        }} else {{
          const camZ = lerp(0, -12, lt / d);
          VS.update(t, camZ, 0.5, 0.2);
          cam.position.set(0.1 * Math.sin(lt * 2), 0.08 * Math.cos(lt * 2), camZ);
          cam.lookAt(0, 0, camZ - 3.5);
          E.render(VS.scene, cam, VLOOK);
          blit();
          pill(kw, 540, 520, eob(seg(lt, 0.1, 0.35)), '#FFD43B', 'rgba(12,14,20,0.82)', 64);
        }}
      }},
    }});
    if (i > 0) cue(st, 'whoosh');
    cue(st + 0.15, mode === 1 ? 'pulse' : 'pop', {{ gain: 0.55 }});
  }});

  return {{ shots: S, cues: CUES }};
}}
"""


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


def _send_telegram_text(token: str, chat_id: str, text: str) -> None:
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text[:4000]},
        timeout=30,
    )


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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--idea", default="", help="Optional custom idea from owner.")
    args = parser.parse_args()

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    tg_chat = os.environ["TELEGRAM_CHAT_ID"].strip()

    if not gemini_key:
        raise RuntimeError("GEMINI_API_KEY secret is required for cloud topic generation.")

    topics = _generate_topics_with_gemini(args.count, gemini_key, custom_idea=args.idea.strip())

    for idx, topic in enumerate(topics, start=1):
        slug = re.sub(r"[^a-z0-9-]+", "-", topic["slug"].lower()).strip("-")
        style = topic["style"] if topic["style"] in {"deep-dive", "inside-out", "night-file"} else "deep-dive"
        proj_dir = HOME_PROJECTS / slug

        _run(["bash", str(SKILL_DIR / "scripts" / "new_video.sh"), style, slug], cwd=ROOT_DIR)

        script_path = proj_dir / "script.json"
        script_data = json.loads(script_path.read_text(encoding="utf-8"))
        script_data["title"] = topic["title"]
        script_data["lines"] = topic["lines"]
        script_path.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

        keywords = _extract_keywords(topic["lines"])
        fallback_shots = (
            _build_dynamic_deep_dive_shots(keywords)
            if style == "deep-dive"
            else _build_dynamic_night_file_shots(topic["title"], keywords)
            if style == "night-file"
            else _build_dynamic_inside_out_shots(keywords)
        )

        shots_path = proj_dir / "src" / "shots.js"
        custom_shots = (
            _generate_custom_3d_shots_with_gemini(style, topic["title"], topic["lines"], gemini_key)
            if style in {"deep-dive", "night-file"}
            else None
        )
        shots_path.write_text(custom_shots or fallback_shots, encoding="utf-8")

        _run([str(SKILL_DIR / "scripts" / "py"), str(SKILL_DIR / "scripts" / "voice.py"), str(proj_dir)], cwd=ROOT_DIR)
        _run([str(SKILL_DIR / "scripts" / "py"), str(SKILL_DIR / "scripts" / "words.py"), str(proj_dir)], cwd=ROOT_DIR)
        try:
            _run(["node", "tools/capture.mjs", "check"], cwd=proj_dir)
        except RuntimeError:
            print("Custom Gemini shots.js failed check; falling back to safe 3D shots.js")
            shots_path.write_text(fallback_shots, encoding="utf-8")
            _run(["node", "tools/capture.mjs", "check"], cwd=proj_dir)
        _run(["node", "tools/capture.mjs", "cues"], cwd=proj_dir)
        _run([str(SKILL_DIR / "scripts" / "py"), "tools/mix.py", "."], cwd=proj_dir)

        render_env = {"SOFTWARE_GL": "1", "FPS": "24"} if style in {"deep-dive", "night-file"} else {}
        out_mp4 = proj_dir / "renders" / f"{slug}.mp4"
        _run(["node", "tools/capture.mjs", "video", f"renders/{slug}.mp4"], cwd=proj_dir, extra_env=render_env)

        tags_str = " ".join(topic.get("hashtags", ["#shorts", "#wow3d"]))
        caption = (
            f"🎬 WOW3D Short {idx}/{len(topics)}\n\n"
            f"Title:\n{topic['title']} #Shorts\n\n"
            f"Description:\n{topic.get('description', topic['title'])}\n{tags_str}"
        )
        _send_telegram_video(tg_token, tg_chat, out_mp4, caption)

    print(f"Sent {len(topics)} finished Shorts to Telegram!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        tok = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        cid = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if tok and cid:
            _send_telegram_text(tok, cid, f"WOW3D cloud render error:\n{exc}")
        raise
