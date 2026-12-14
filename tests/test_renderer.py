"""Tests for SRT formatting and HTML template rendering."""

import html as html_lib
from pathlib import Path

from ai_academy.config import load_config
from ai_academy.curriculum import load_roadmap
from ai_academy.gemini_client import MockGeminiClient
from ai_academy.models import LessonScript, ShortsScript
from ai_academy.renderer import (
    build_srt_content,
    format_srt_timestamp,
    render_slide_html,
    render_thumbnail_html,
)


def test_srt_formatting() -> None:
    assert format_srt_timestamp(0.0) == "00:00:00,000"
    assert format_srt_timestamp(65.432) == "00:01:05,432"
    srt = build_srt_content([(0.0, 2.5, "첫 번째 자막"), (2.5, 5.0, "두 번째 자막")])
    assert "00:00:00,000 --> 00:00:02,500" in srt
    assert "두 번째 자막" in srt


def test_html_slide_and_thumbnail_render(tmp_path: Path) -> None:
    cfg = load_config()
    mock = MockGeminiClient(cfg)
    roadmap = load_roadmap(cfg.roadmap_path)
    track = roadmap.tracks[0]
    lf = mock.generate_json("강의 ID: L001", LessonScript)
    sh = mock.generate_json("강의 ID: L001", ShortsScript)

    img_file = tmp_path / "art.png"
    img_file.write_bytes(mock.generate_image("robot", "1:1"))

    thumb_html = render_thumbnail_html(cfg, lf, img_file)
    assert cfg.channel.name in thumb_html
    assert "왕초보 AI L001" in thumb_html

    for scene in lf.scenes:
        html = render_slide_html(
            cfg,
            format_name="longform",
            lesson_id="L001",
            track_title=track.title,
            scene=scene,
            scene_index=1,
            total_scenes=len(lf.scenes),
            beat_index=0,
            image_path=img_file,
            primary_tool_url=lf.primary_tool_url,
            estimated_total_minutes=lf.estimated_total_minutes,
        )
        assert scene.heading in html_lib.unescape(html)
        assert scene.beats[0].subtitle in html_lib.unescape(html)

    sh_html = render_slide_html(
        cfg,
        format_name="shorts",
        lesson_id="L001",
        track_title=track.title,
        scene=sh.scenes[0],
        scene_index=1,
        total_scenes=len(sh.scenes),
        beat_index=0,
        image_path=img_file,
        primary_tool_url=lf.primary_tool_url,
        estimated_total_minutes=1,
    )
    assert sh.scenes[0].heading in sh_html
