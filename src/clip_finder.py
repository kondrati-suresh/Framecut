"""Select the most engaging short-form clip windows from a transcript."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from google import genai
from openai import OpenAI

from src.config import Settings
from src.transcriber import TranscriptSegment


@dataclass
class ClipCandidate:
    """A selected clip window with generated social metadata."""

    start: float
    end: float
    title: str
    caption: str
    hashtags: list[str]
    reason: str


_SYSTEM_PROMPT = """You are an expert short-form video editor for YouTube Shorts and Instagram Reels.
Given a timestamped transcript of a long-form video, pick the {num_clips} most viral, self-contained moments.

Rules:
1. Each clip MUST be between {min_dur} and {max_dur} seconds long.
2. Start right on a strong hook or complete thought, and end on a punchline, takeaway, or natural pause.
3. Clips must NOT overlap.
4. Return ONLY valid JSON matching this schema:
{{
  "clips": [
    {{
      "start": 123.4,
      "end": 168.9,
      "title": "Catchy 5-8 word title for YouTube Shorts",
      "caption": "Short engaging caption for Instagram Reels (1-2 sentences)",
      "hashtags": ["#shorts", "#podcast", "#motivation"],
      "reason": "Why this moment hooks viewers"
    }}
  ]
}}
"""


def _format_transcript(segments: list[TranscriptSegment]) -> str:
    return "\n".join(f"[{s.start:.1f} - {s.end:.1f}] {s.text}" for s in segments)


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    return json.loads(cleaned)


def _parse_clips(
    payload: dict, min_dur: int, max_dur: int, video_duration: float
) -> list[ClipCandidate]:
    results: list[ClipCandidate] = []
    for item in payload.get("clips", []):
        start = max(0.0, float(item["start"]))
        end = min(video_duration, float(item["end"])) if video_duration > 0 else float(item["end"])
        if end - start < min_dur * 0.7:
            end = start + min_dur
        if end - start > max_dur:
            end = start + max_dur
        if end <= start:
            continue
        hashtags = [
            h if str(h).startswith("#") else f"#{h}" for h in item.get("hashtags", [])
        ]
        results.append(
            ClipCandidate(
                start=round(start, 2),
                end=round(end, 2),
                title=str(item.get("title", "Viral Clip"))[:95],
                caption=str(item.get("caption", "")),
                hashtags=hashtags[:8],
                reason=str(item.get("reason", "")),
            )
        )
    return results


def _find_with_gemini(
    transcript_text: str, num_clips: int, min_dur: int, max_dur: int, api_key: str
) -> dict:
    client = genai.Client(api_key=api_key)
    prompt = (
        _SYSTEM_PROMPT.format(num_clips=num_clips, min_dur=min_dur, max_dur=max_dur)
        + "\n\nTranscript:\n"
        + transcript_text
    )
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return _extract_json(response.text or "{}")


def _find_with_openai(
    transcript_text: str,
    num_clips: int,
    min_dur: int,
    max_dur: int,
    api_key: str,
    base_url: str,
    model: str,
) -> dict:
    client = OpenAI(api_key=api_key, base_url=base_url or None)
    system = _SYSTEM_PROMPT.format(num_clips=num_clips, min_dur=min_dur, max_dur=max_dur)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": f"Transcript:\n{transcript_text}"},
        ],
        temperature=0.4,
    )
    content = response.choices[0].message.content or "{}"
    return _extract_json(content)


def _find_with_heuristic(
    segments: list[TranscriptSegment],
    video_title: str,
    video_duration: float,
    num_clips: int,
    min_dur: int,
    max_dur: int,
) -> list[ClipCandidate]:
    """Zero-API fallback: pick high-energy, non-overlapping windows."""
    target_dur = (min_dur + max_dur) / 2.0
    windows: list[tuple[float, float, float, str]] = []
    hook_words = ("why", "how", "never", "secret", "mistake", "truth", "actually", "stop")

    for i, seg in enumerate(segments):
        start = seg.start
        end = seg.end
        texts = [seg.text]
        j = i + 1
        while j < len(segments) and (segments[j].end - start) <= target_dur:
            end = segments[j].end
            texts.append(segments[j].text)
            j += 1

        dur = end - start
        if dur < min_dur:
            continue

        joined = " ".join(texts)
        lower = joined.lower()
        score = len(joined.split()) / max(dur, 1.0)
        score += 0.8 * joined.count("?") + 0.5 * joined.count("!")
        score += sum(0.6 for kw in hook_words if kw in lower)
        windows.append((score, start, end, joined))

    windows.sort(key=lambda x: x[0], reverse=True)
    chosen: list[ClipCandidate] = []
    for _score, start, end, joined in windows:
        if any(not (end <= c.start or start >= c.end) for c in chosen):
            continue
        snippet = joined[:70].rstrip(" ,.") + "..."
        chosen.append(
            ClipCandidate(
                start=round(start, 2),
                end=round(end, 2),
                title=f"{video_title[:60]} #Shorts",
                caption=snippet,
                hashtags=["#shorts", "#reels", "#clips"],
                reason="Heuristic high-density speech window (no LLM key configured).",
            )
        )
        if len(chosen) >= num_clips:
            break

    # If the video has sparse/no speech (e.g., music/montage), fall back to evenly spaced windows
    if len(chosen) < num_clips and video_duration > 5.0:
        clip_len = min(float(max_dur), max(10.0, target_dur), video_duration)
        step = max(clip_len, video_duration / max(num_clips, 1))
        cursor = 0.0
        while len(chosen) < num_clips and cursor + 5.0 < video_duration:
            start = round(cursor, 2)
            end = round(min(video_duration, cursor + clip_len), 2)
            if not any(not (end <= c.start or start >= c.end) for c in chosen):
                chosen.append(
                    ClipCandidate(
                        start=start,
                        end=end,
                        title=f"{video_title[:60]} #Shorts",
                        caption=video_title[:120],
                        hashtags=["#shorts", "#reels", "#clips"],
                        reason="Evenly spaced fallback window (sparse speech in transcript).",
                    )
                )
            cursor += step

    return chosen


def find_viral_clips(
    segments: list[TranscriptSegment],
    video_title: str,
    video_duration: float,
    cfg: Settings,
    num_clips: int = 3,
    min_dur: int = 25,
    max_dur: int = 58,
) -> list[ClipCandidate]:
    """Identify the best short-form clips using Gemini, OpenAI, or local fallback."""
    transcript_text = _format_transcript(segments)
    # Keep prompt within reasonable token limits for very long podcasts
    if len(transcript_text) > 120_000:
        transcript_text = transcript_text[:120_000]

    if cfg.gemini_api_key:
        payload = _find_with_gemini(
            transcript_text, num_clips, min_dur, max_dur, cfg.gemini_api_key
        )
        clips = _parse_clips(payload, min_dur, max_dur, video_duration)
        if clips:
            return clips[:num_clips]

    if cfg.openai_api_key:
        payload = _find_with_openai(
            transcript_text,
            num_clips,
            min_dur,
            max_dur,
            cfg.openai_api_key,
            cfg.openai_base_url,
            cfg.openai_model,
        )
        clips = _parse_clips(payload, min_dur, max_dur, video_duration)
        if clips:
            return clips[:num_clips]

    return _find_with_heuristic(
        segments, video_title, video_duration, num_clips, min_dur, max_dur
    )
