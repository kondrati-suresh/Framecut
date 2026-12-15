"""FFmpeg-based vertical 9:16 video cutter and animated ASS caption burner."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from src.clip_finder import ClipCandidate
from src.config import find_ffmpeg
from src.transcriber import TranscriptSegment, WordTimestamp


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int(round((seconds - int(seconds)) * 100))
    if centis == 100:
        secs += 1
        centis = 0
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _escape_ass_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def _collect_clip_words(
    segments: list[TranscriptSegment], clip_start: float, clip_end: float
) -> list[WordTimestamp]:
    words: list[WordTimestamp] = []
    for seg in segments:
        if seg.end < clip_start or seg.start > clip_end:
            continue
        if seg.words:
            for w in seg.words:
                if w.end >= clip_start and w.start <= clip_end:
                    words.append(
                        WordTimestamp(
                            word=w.word,
                            start=max(0.0, w.start - clip_start),
                            end=max(0.05, min(clip_end, w.end) - clip_start),
                        )
                    )
        else:
            # Fallback if word timestamps are unavailable
            seg_words = seg.text.split()
            if not seg_words:
                continue
            s0 = max(0.0, seg.start - clip_start)
            s1 = max(s0 + 0.2, min(clip_end, seg.end) - clip_start)
            step = (s1 - s0) / len(seg_words)
            for idx, token in enumerate(seg_words):
                words.append(
                    WordTimestamp(
                        word=token,
                        start=s0 + idx * step,
                        end=s0 + (idx + 1) * step,
                    )
                )
    return words


def generate_ass_subtitles(
    segments: list[TranscriptSegment],
    clip_start: float,
    clip_end: float,
    ass_path: Path,
    words_per_chunk: int = 3,
) -> Path:
    """Create an ASS subtitle file with yellow active-word highlighting."""
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,82,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,340,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    words = _collect_clip_words(segments, clip_start, clip_end)
    lines: list[str] = [header]

    for i in range(0, len(words), words_per_chunk):
        chunk = words[i : i + words_per_chunk]
        if not chunk:
            continue
        for active_idx, active_word in enumerate(chunk):
            w_start = _format_ass_time(active_word.start)
            # Extend to next word start to avoid flicker
            if active_idx + 1 < len(chunk):
                w_end_val = max(active_word.end, chunk[active_idx + 1].start)
            elif i + words_per_chunk < len(words):
                w_end_val = min(active_word.end + 0.15, words[i + words_per_chunk].start)
            else:
                w_end_val = active_word.end + 0.1
            w_end = _format_ass_time(w_end_val)

            rendered_parts: list[str] = []
            for j, w in enumerate(chunk):
                token = _escape_ass_text(w.word.upper())
                if j == active_idx:
                    rendered_parts.append(r"{\c&H00FFFF&\fscx108\fscy108}" + token + r"{\c&HFFFFFF&\fscx100\fscy100}")
                else:
                    rendered_parts.append(token)
            text = " ".join(rendered_parts)
            lines.append(f"Dialogue: 0,{w_start},{w_end},Default,,0,0,0,,{text}")

    ass_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.write_text("\n".join(lines), encoding="utf-8")
    return ass_path


def _ffmpeg_filter_escape(path: Path) -> str:
    """Escape a Windows/POSIX path for FFmpeg's libass filter argument."""
    posix = path.resolve().as_posix()
    return posix.replace(":", r"\:")


def render_vertical_clip(
    source_video: Path,
    clip: ClipCandidate,
    segments: list[TranscriptSegment],
    output_path: Path,
    temp_dir: Path,
    crop_mode: str = "crop",
) -> Path:
    """Cut clip, reframe to 1080x1920 (9:16), and burn dynamic captions."""
    ffmpeg_bin = find_ffmpeg()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    ass_path = temp_dir / f"{output_path.stem}.ass"
    generate_ass_subtitles(segments, clip.start, clip.end, ass_path)
    escaped_ass = _ffmpeg_filter_escape(ass_path)

    if crop_mode == "blur":
        # Blurred 9:16 background + sharp centered 16:9 foreground
        vf = (
            "[0:v]split=2[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,boxblur=20:5[bg_blur];"
            "[fg]scale=1080:-2[fg_scaled];"
            f"[bg_blur][fg_scaled]overlay=(W-w)/2:(H-h)/2,ass='{escaped_ass}'"
        )
    else:
        # Center-crop to 9:16 (1080x1920)
        vf = (
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,ass='{escaped_ass}'"
        )

    duration = max(1.0, clip.end - clip.start)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-ss",
        f"{clip.start:.2f}",
        "-i",
        str(source_video),
        "-t",
        f"{duration:.2f}",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}):\n{proc.stderr[-1500:]}")

    return output_path
