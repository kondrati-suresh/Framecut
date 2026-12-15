"""Optional ClipsAI engine (github.com/ClipsAI/clipsai) for clip finding & speaker resizing."""

from __future__ import annotations

from pathlib import Path

from src.clip_finder import ClipCandidate


def run_clipsai_pipeline(
    source_video: Path,
    output_dir: Path,
    video_id: str,
    num_clips: int = 3,
    min_dur: int = 20,
    max_dur: int = 60,
    pyannote_token: str = "",
) -> list[tuple[ClipCandidate, Path]]:
    """Use ClipsAI Transcriber, ClipFinder, MediaEditor, and optional resize()."""
    try:
        from clipsai import ClipFinder, MediaEditor, Transcriber, resize
    except ImportError as exc:
        raise RuntimeError(
            "clipsai is not installed in this environment. Install it with:\n"
            "  pip install clipsai\n"
            "  pip install whisperx@git+https://github.com/m-bain/whisperx.git\n"
            "Or use the default '--engine fast' which runs out-of-the-box on Python 3.13."
        ) from exc

    transcriber = Transcriber()
    transcription = transcriber.transcribe(audio_file_path=str(source_video.resolve()))

    clipfinder = ClipFinder(
        min_clip_duration=min_dur,
        max_clip_duration=max_dur,
    )
    found = clipfinder.find_clips(transcription=transcription)[:num_clips]

    crops = None
    if pyannote_token:
        crops = resize(
            video_file_path=str(source_video.resolve()),
            pyannote_auth_token=pyannote_token,
            aspect_ratio=(9, 16),
        )

    editor = MediaEditor()
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[tuple[ClipCandidate, Path]] = []

    for idx, clip in enumerate(found, start=1):
        out_path = output_dir / f"{video_id}_clipsai_{idx}.mp4"
        media_file = editor.instantiate_video_file(str(source_video.resolve()))
        trimmed = editor.trim(
            media_file=media_file,
            start_time=clip.start_time,
            end_time=clip.end_time,
            trimmed_media_file_path=str(out_path.resolve()),
        )
        if crops is not None:
            cropped_path = output_dir / f"{video_id}_clipsai_{idx}_9x16.mp4"
            editor.resize_video(
                original_video_file=trimmed,
                resized_video_file_path=str(cropped_path.resolve()),
                width=crops.crop_width,
                height=crops.crop_height,
                segments=crops.to_dict()["segments"],
            )
            out_path = cropped_path

        candidate = ClipCandidate(
            start=round(float(clip.start_time), 2),
            end=round(float(clip.end_time), 2),
            title=f"Viral Clip #{idx} #Shorts",
            caption="Watch till the end!",
            hashtags=["#shorts", "#reels", "#clips"],
            reason="Selected by ClipsAI ClipFinder",
        )
        results.append((candidate, out_path))

    return results
