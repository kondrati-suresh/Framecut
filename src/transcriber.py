"""Local Whisper transcription with word-level timestamps using faster-whisper."""

from __future__ import annotations

import json
import subprocess
import tempfile
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

from src.config import find_ffmpeg


@dataclass
class WordTimestamp:
    """Single word with start and end seconds."""

    word: str
    start: float
    end: float


@dataclass
class TranscriptSegment:
    """Transcript segment containing text and word-level timing."""

    start: float
    end: float
    text: str
    words: list[WordTimestamp]


def _extract_audio_16k(video_path: Path) -> np.ndarray:
    """Extract 16kHz mono float32 audio via FFmpeg (avoids PyAV version issues)."""
    ffmpeg_bin = find_ffmpeg()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = Path(tmp.name)

    try:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            str(wav_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg audio extraction failed:\n{proc.stderr[-1000:]}")

        with wave.open(str(wav_path), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
        audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        return audio
    finally:
        wav_path.unlink(missing_ok=True)


def transcribe_video(
    video_path: Path,
    model_size: str = "base",
    device: str = "cpu",
    compute_type: str = "int8",
    cache_path: Path | None = None,
) -> list[TranscriptSegment]:
    """Transcribe audio from a video file and optionally cache the JSON result."""
    if cache_path and cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        return [
            TranscriptSegment(
                start=seg["start"],
                end=seg["end"],
                text=seg["text"],
                words=[WordTimestamp(**w) for w in seg.get("words", [])],
            )
            for seg in raw
        ]

    audio = _extract_audio_16k(video_path)
    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments_iter, _info = model.transcribe(
        audio,
        word_timestamps=True,
        vad_filter=True,
    )

    segments: list[TranscriptSegment] = []
    for seg in segments_iter:
        words = [
            WordTimestamp(
                word=w.word.strip(),
                start=float(w.start),
                end=float(w.end),
            )
            for w in (seg.words or [])
            if w.word.strip()
        ]
        text = seg.text.strip()
        if text:
            segments.append(
                TranscriptSegment(
                    start=float(seg.start),
                    end=float(seg.end),
                    text=text,
                    words=words,
                )
            )

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(
            json.dumps([asdict(s) for s in segments], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    return segments
