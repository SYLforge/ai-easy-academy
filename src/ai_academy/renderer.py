"""Playwright HTML/CSS slide & thumbnail renderer + FFmpeg video composer."""

from __future__ import annotations

import base64
import shutil
import subprocess
from pathlib import Path

import imageio_ffmpeg
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

from ai_academy.config import AppConfig
from ai_academy.models import (
    CurriculumTrack,
    LessonScript,
    RenderedVideoResult,
    Scene,
    ShortsScript,
)


def get_ffmpeg_path() -> str:
    """Return system ffmpeg or imageio-ffmpeg bundled executable."""
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds as SRT timestamp HH:MM:SS,mmm."""
    total_ms = max(0, int(round(seconds * 1000)))
    ms = total_ms % 1000
    total_sec = total_ms // 1000
    sec = total_sec % 60
    total_min = total_sec // 60
    minutes = total_min % 60
    hours = total_min // 60
    return f"{hours:02d}:{minutes:02d}:{sec:02d},{ms:03d}"


def build_srt_content(entries: list[tuple[float, float, str]]) -> str:
    """Build valid UTF-8 SRT subtitle text from (start_sec, end_sec, text) tuples."""
    blocks: list[str] = []
    for idx, (start, end, text) in enumerate(entries, start=1):
        blocks.append(
            f"{idx}\n{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\n{text.strip()}\n"
        )
    return "\n".join(blocks)


def _jinja_env() -> Environment:
    tpl_dir = Path(__file__).resolve().parent / "templates"
    return Environment(
        loader=FileSystemLoader(str(tpl_dir)),
        autoescape=select_autoescape(["html"]),
    )


def _render_base_css(env: Environment, config: AppConfig) -> str:
    fonts_dir = config.assets_dir / "fonts"
    reg = fonts_dir / "NanumSquareRoundR.ttf"
    bold = fonts_dir / "NanumSquareRoundEB.ttf"
    fallback = config.resolve_korean_font()
    reg_path = reg if reg.exists() else fallback
    bold_path = bold if bold.exists() else reg_path
    return env.get_template("base.css").render(
        font_regular_uri=reg_path.resolve().as_uri() if reg_path else "",
        font_bold_uri=bold_path.resolve().as_uri() if bold_path else "",
    )


def _image_to_data_uri(image_path: Path | None) -> str:
    if not image_path or not image_path.exists():
        return ""
    ext = image_path.suffix.lower().lstrip(".") or "png"
    mime = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext}"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def render_thumbnail_html(
    config: AppConfig,
    longform: LessonScript,
    image_path: Path,
) -> str:
    env = _jinja_env()
    base_css = _render_base_css(env, config)
    lines = [ln.strip() for ln in longform.thumbnail_headline.splitlines() if ln.strip()]
    line1 = lines[0] if lines else longform.youtube_title[:10]
    line2 = lines[1] if len(lines) > 1 else "누구나 5분 완성!"
    return env.get_template("thumbnail.html").render(
        base_css=base_css,
        badge=longform.thumbnail_badge,
        line1=line1,
        line2=line2,
        channel_name=config.channel.name,
        image_uri=_image_to_data_uri(image_path),
    )


def render_slide_html(
    config: AppConfig,
    *,
    format_name: str,
    lesson_id: str,
    track_title: str,
    scene: Scene,
    scene_index: int,
    total_scenes: int,
    beat_index: int,
    image_path: Path | None,
    primary_tool_url: str,
    estimated_total_minutes: int,
) -> str:
    env = _jinja_env()
    base_css = _render_base_css(env, config)
    tpl_name = "longform_slide.html" if format_name == "longform" else "shorts_slide.html"
    classroom_url = f"{config.channel.pages_base_url}/lessons/{lesson_id}/"
    progress_pct = int(round((scene_index / max(1, total_scenes)) * 100))
    return env.get_template(tpl_name).render(
        base_css=base_css,
        channel_name=config.channel.name,
        mascot_name=config.channel.mascot_name,
        lesson_id=lesson_id,
        track_title=track_title,
        scene=scene,
        scene_index=scene_index,
        total_scenes=total_scenes,
        progress_pct=progress_pct,
        beat=scene.beats[beat_index],
        image_uri=_image_to_data_uri(image_path),
        primary_tool_url=primary_tool_url,
        estimated_total_minutes=estimated_total_minutes,
        classroom_url=classroom_url,
    )


def _run_ffmpeg(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}):\n{' '.join(cmd)}\n{proc.stderr}")


def _compose_video_from_beats(
    ffmpeg_bin: str,
    beat_items: list[tuple[Path, Path, float, str]],
    out_mp4: Path,
    out_srt: Path,
    *,
    fps: int,
    beat_padding_sec: float,
    bgm_path: Path | None,
    bgm_volume: float,
    temp_dir: Path,
) -> float:
    """Encode each slide+audio beat, concatenate, mix soft BGM, and write SRT."""
    temp_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = temp_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    concat_list: list[str] = []
    srt_entries: list[tuple[float, float, str]] = []
    cursor = 0.0

    for idx, (slide_png, wav_path, wav_dur, subtitle_text) in enumerate(beat_items):
        clip_dur = max(0.8, wav_dur + beat_padding_sec)
        clip_mp4 = clips_dir / f"clip_{idx:03d}.mp4"
        # Pad audio with trailing silence so transitions breathe gently for kids & seniors
        _run_ffmpeg(
            [
                ffmpeg_bin,
                "-y",
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-t",
                f"{clip_dur:.3f}",
                "-i",
                str(slide_png),
                "-i",
                str(wav_path),
                "-af",
                f"apad=pad_dur={beat_padding_sec:.3f}",
                "-c:v",
                "libx264",
                "-tune",
                "stillimage",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps),
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-t",
                f"{clip_dur:.3f}",
                str(clip_mp4),
            ]
        )
        safe_path = str(clip_mp4.resolve()).replace("'", "'\\''")
        concat_list.append(f"file '{safe_path}'")
        srt_entries.append((cursor, cursor + max(0.5, wav_dur), subtitle_text))
        cursor += clip_dur

    concat_txt = temp_dir / "concat.txt"
    concat_txt.write_text("\n".join(concat_list), encoding="utf-8")

    raw_mp4 = temp_dir / "concat_raw.mp4"
    _run_ffmpeg(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            str(raw_mp4),
        ]
    )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if bgm_path and bgm_path.exists():
        fade_start = max(0.2, cursor - 1.2)
        filter_complex = (
            f"[1:a]volume={bgm_volume:.3f},afade=t=in:st=0:d=0.6,"
            f"afade=t=out:st={fade_start:.2f}:d=1.0[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )
        _run_ffmpeg(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(raw_mp4),
                "-stream_loop",
                "-1",
                "-i",
                str(bgm_path),
                "-filter_complex",
                filter_complex,
                "-map",
                "0:v",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(out_mp4),
            ]
        )
    else:
        shutil.copyfile(raw_mp4, out_mp4)

    out_srt.write_text(build_srt_content(srt_entries), encoding="utf-8")
    return cursor


def render_lesson_videos(
    config: AppConfig,
    track: CurriculumTrack,
    lesson_id: str,
    longform: LessonScript | None,
    shorts: ShortsScript | None,
    manifest: dict[str, dict],
) -> dict[str, RenderedVideoResult]:
    """Render Thumbnail, Long-form MP4/SRT, and Shorts MP4/SRT."""
    ffmpeg_bin = get_ffmpeg_path()
    out_dir = config.output_dir / lesson_id
    out_dir.mkdir(parents=True, exist_ok=True)
    slides_dir = config.build_dir / lesson_id / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)
    bgm_path = config.assets_dir / "audio" / "soft_bgm.wav"

    results: dict[str, RenderedVideoResult] = {}
    thumbnail_path: Path | None = None

    long_beat_items: list[tuple[Path, Path, float, str]] = []
    short_beat_items: list[tuple[Path, Path, float, str]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            # 1. Thumbnail
            if longform is not None and manifest.get("thumbnail_image"):
                thumb_w, thumb_h = config.video.thumbnail_size
                page = browser.new_page(viewport={"width": thumb_w, "height": thumb_h})
                html = render_thumbnail_html(
                    config, longform, Path(manifest["thumbnail_image"])
                )
                page.set_content(html, wait_until="load")
                page.evaluate("document.fonts.ready")
                thumbnail_path = out_dir / "thumbnail.png"
                page.screenshot(path=str(thumbnail_path))
                page.close()

            # 2. Long-form slides
            if longform is not None:
                lw, lh = config.video.longform_size
                page = browser.new_page(viewport={"width": lw, "height": lh})
                total = len(longform.scenes)
                for s_idx, scene in enumerate(longform.scenes, start=1):
                    img_str = manifest["longform_images"].get(scene.scene_id, "")
                    img_path = Path(img_str) if img_str else None
                    for b_idx, beat in enumerate(scene.beats):
                        key = f"{scene.scene_id}_b{b_idx:02d}"
                        html = render_slide_html(
                            config,
                            format_name="longform",
                            lesson_id=lesson_id,
                            track_title=track.title,
                            scene=scene,
                            scene_index=s_idx,
                            total_scenes=total,
                            beat_index=b_idx,
                            image_path=img_path,
                            primary_tool_url=longform.primary_tool_url,
                            estimated_total_minutes=longform.estimated_total_minutes,
                        )
                        page.set_content(html, wait_until="load")
                        page.evaluate("document.fonts.ready")
                        slide_png = slides_dir / f"long_{key}.png"
                        page.screenshot(path=str(slide_png))
                        audio_meta = manifest["longform_audio"][key]
                        long_beat_items.append(
                            (
                                slide_png,
                                Path(audio_meta["path"]),
                                float(audio_meta["duration"]),
                                beat.subtitle,
                            )
                        )
                page.close()

            # 3. Shorts slides
            if shorts is not None:
                sw, sh = config.video.shorts_size
                page = browser.new_page(viewport={"width": sw, "height": sh})
                total_s = len(shorts.scenes)
                for s_idx, scene in enumerate(shorts.scenes, start=1):
                    img_str = manifest["shorts_images"].get(scene.scene_id, "")
                    img_path = Path(img_str) if img_str else None
                    for b_idx, beat in enumerate(scene.beats):
                        key = f"{scene.scene_id}_b{b_idx:02d}"
                        html = render_slide_html(
                            config,
                            format_name="shorts",
                            lesson_id=lesson_id,
                            track_title=track.title,
                            scene=scene,
                            scene_index=s_idx,
                            total_scenes=total_s,
                            beat_index=b_idx,
                            image_path=img_path,
                            primary_tool_url=longform.primary_tool_url if longform else "https://chatgpt.com",
                            estimated_total_minutes=longform.estimated_total_minutes if longform else 1,
                        )
                        page.set_content(html, wait_until="load")
                        page.evaluate("document.fonts.ready")
                        slide_png = slides_dir / f"short_{key}.png"
                        page.screenshot(path=str(slide_png))
                        audio_meta = manifest["shorts_audio"][key]
                        short_beat_items.append(
                            (
                                slide_png,
                                Path(audio_meta["path"]),
                                float(audio_meta["duration"]),
                                beat.subtitle,
                            )
                        )
                page.close()
        finally:
            browser.close()

    if long_beat_items:
        lf_mp4 = out_dir / "longform.mp4"
        lf_srt = out_dir / "longform.srt"
        dur = _compose_video_from_beats(
            ffmpeg_bin,
            long_beat_items,
            lf_mp4,
            lf_srt,
            fps=config.video.fps,
            beat_padding_sec=config.video.beat_padding_sec,
            bgm_path=bgm_path,
            bgm_volume=config.video.bgm_volume,
            temp_dir=config.build_dir / lesson_id / "tmp_longform",
        )
        results["longform"] = RenderedVideoResult(
            format_name="longform",
            video_path=str(lf_mp4),
            srt_path=str(lf_srt),
            thumbnail_path=str(thumbnail_path) if thumbnail_path else None,
            duration_seconds=dur,
            slide_paths=[str(item[0]) for item in long_beat_items],
        )

    if short_beat_items:
        sh_mp4 = out_dir / "shorts.mp4"
        sh_srt = out_dir / "shorts.srt"
        dur_s = _compose_video_from_beats(
            ffmpeg_bin,
            short_beat_items,
            sh_mp4,
            sh_srt,
            fps=config.video.fps,
            beat_padding_sec=max(0.2, config.video.beat_padding_sec - 0.1),
            bgm_path=bgm_path,
            bgm_volume=config.video.bgm_volume,
            temp_dir=config.build_dir / lesson_id / "tmp_shorts",
        )
        results["shorts"] = RenderedVideoResult(
            format_name="shorts",
            video_path=str(sh_mp4),
            srt_path=str(sh_srt),
            thumbnail_path=str(thumbnail_path) if thumbnail_path else None,
            duration_seconds=dur_s,
            slide_paths=[str(item[0]) for item in short_beat_items],
        )

    return results
