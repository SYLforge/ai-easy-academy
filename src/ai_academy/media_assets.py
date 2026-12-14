"""Generate and cache scene illustrations, thumbnail hero art, and Korean TTS audio."""

from __future__ import annotations

import wave
from pathlib import Path

from ai_academy.config import AppConfig, load_prompt_sections
from ai_academy.gemini_client import AIClientProtocol
from ai_academy.models import LessonScript, ShortsScript


def measure_wav_duration(wav_path: Path) -> float:
    """Return exact duration in seconds of a WAV file."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate) if rate else 0.0


def _load_illustration_suffix(config: AppConfig) -> str:
    _, body = load_prompt_sections(config.prompts_dir / "04_illustration_style.md")
    return body or config.gemini.mascot_style_prompt


def _load_tts_styles(config: AppConfig) -> tuple[str, str]:
    path = config.prompts_dir / "05_tts_voice_style.md"
    if not path.exists():
        return (config.gemini.tts_style, config.gemini.tts_style)
    text = path.read_text(encoding="utf-8")
    long_style = config.gemini.tts_style
    short_style = config.gemini.tts_style
    if "## Long-form Narration Style" in text:
        chunk = text.split("## Long-form Narration Style", 1)[1]
        if "## Shorts Narration Style" in chunk:
            long_part, short_part = chunk.split("## Shorts Narration Style", 1)
            long_style = _first_code_block(long_part) or long_style
            short_style = _first_code_block(short_part) or short_style
    return (long_style, short_style)


def _first_code_block(chunk: str) -> str:
    lines = chunk.splitlines()
    in_fence = False
    collected: list[str] = []
    for line in lines:
        if line.strip().startswith("```"):
            if not in_fence:
                in_fence = True
                continue
            break
        if in_fence:
            collected.append(line)
    return "\n".join(collected).strip()


def prepare_media_assets(
    gemini: AIClientProtocol,
    config: AppConfig,
    lesson_id: str,
    longform: LessonScript | None,
    shorts: ShortsScript | None,
    *,
    force: bool = False,
) -> dict[str, dict]:
    """Generate and cache all illustrations and WAV audio files for a lesson."""
    lesson_build = config.build_dir / lesson_id
    img_dir = lesson_build / "images"
    audio_dir = lesson_build / "audio"
    img_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    style_suffix = _load_illustration_suffix(config)
    long_tts_style, short_tts_style = _load_tts_styles(config)

    manifest: dict[str, dict] = {
        "thumbnail_image": "",
        "longform_images": {},
        "shorts_images": {},
        "longform_audio": {},
        "shorts_audio": {},
    }

    if longform is not None:
        thumb_art = img_dir / "thumbnail_hero.png"
        if not thumb_art.exists() or force:
            prompt = f"{longform.thumbnail_image_prompt}. {style_suffix}"
            thumb_art.write_bytes(gemini.generate_image(prompt, aspect_ratio="1:1"))
        manifest["thumbnail_image"] = str(thumb_art)

        for scene in longform.scenes:
            scene_img = img_dir / f"long_{scene.scene_id}.png"
            if not scene_img.exists() or force:
                prompt = f"{scene.image_prompt}. {style_suffix}"
                scene_img.write_bytes(gemini.generate_image(prompt, aspect_ratio="4:3"))
            manifest["longform_images"][scene.scene_id] = str(scene_img)

            for b_idx, beat in enumerate(scene.beats):
                key = f"{scene.scene_id}_b{b_idx:02d}"
                wav_path = audio_dir / f"long_{key}.wav"
                if not wav_path.exists() or force:
                    wav_bytes = gemini.generate_tts(
                        beat.narration,
                        style=long_tts_style,
                        voice=config.gemini.tts_voice,
                    )
                    wav_path.write_bytes(wav_bytes)
                manifest["longform_audio"][key] = {
                    "path": str(wav_path),
                    "duration": measure_wav_duration(wav_path),
                }

    if shorts is not None:
        if not manifest["thumbnail_image"]:
            thumb_art = img_dir / "thumbnail_hero.png"
            if not thumb_art.exists() or force:
                first_prompt = shorts.scenes[0].image_prompt
                thumb_art.write_bytes(
                    gemini.generate_image(f"{first_prompt}. {style_suffix}", aspect_ratio="1:1")
                )
            manifest["thumbnail_image"] = str(thumb_art)

        # Reuse matching longform illustrations by layout when possible to stay fast & frugal
        long_by_layout: dict[str, str] = {}
        if longform is not None:
            for sc in longform.scenes:
                if sc.layout not in long_by_layout and sc.scene_id in manifest["longform_images"]:
                    long_by_layout[sc.layout] = manifest["longform_images"][sc.scene_id]

        for scene in shorts.scenes:
            scene_img = img_dir / f"short_{scene.scene_id}.png"
            if not scene_img.exists() or force:
                reused = long_by_layout.get(scene.layout)
                if reused and Path(reused).exists() and not force:
                    scene_img.write_bytes(Path(reused).read_bytes())
                else:
                    prompt = f"{scene.image_prompt}. {style_suffix}"
                    scene_img.write_bytes(gemini.generate_image(prompt, aspect_ratio="1:1"))
            manifest["shorts_images"][scene.scene_id] = str(scene_img)

            for b_idx, beat in enumerate(scene.beats):
                key = f"{scene.scene_id}_b{b_idx:02d}"
                wav_path = audio_dir / f"short_{key}.wav"
                if not wav_path.exists() or force:
                    wav_bytes = gemini.generate_tts(
                        beat.narration,
                        style=short_tts_style,
                        voice=config.gemini.tts_voice,
                    )
                    wav_path.write_bytes(wav_bytes)
                manifest["shorts_audio"][key] = {
                    "path": str(wav_path),
                    "duration": measure_wav_duration(wav_path),
                }

    return manifest
