"""Tests for curriculum loading, next pending lookup, and auto-expansion."""

from pathlib import Path

from ai_academy.config import load_config
from ai_academy.curriculum import (
    count_pending,
    ensure_curriculum_buffer,
    get_next_pending_lesson,
    load_roadmap,
    save_roadmap,
    update_lesson_record,
)
from ai_academy.gemini_client import MockGeminiClient


def test_curriculum_auto_expands_when_low(tmp_path: Path) -> None:
    cfg = load_config()
    # Point roadmap to cfg_copy.roadmap_path with only 2 pending lessons (< min_pending_lessons=3)
    cfg_copy = cfg.model_copy(deep=True)
    cfg_copy.root_dir = tmp_path
    (tmp_path / "curriculum").mkdir(parents=True)
    (tmp_path / "prompts").mkdir(parents=True)
    (tmp_path / "prompts" / "01_curriculum_expander.md").write_text(
        (cfg.prompts_dir / "01_curriculum_expander.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    roadmap = load_roadmap(cfg.roadmap_path)
    # Mark all but 2 as published
    all_lessons = [lesson for t in roadmap.tracks for lesson in t.lessons]
    for lesson in all_lessons[:-2]:
        lesson.status = "published"
    save_roadmap(roadmap, cfg_copy.roadmap_path)

    loaded = load_roadmap(cfg_copy.roadmap_path)
    assert count_pending(loaded) == 2

    mock = MockGeminiClient(cfg_copy)
    expanded = ensure_curriculum_buffer(loaded, mock, cfg_copy)
    assert expanded is True

    reloaded = load_roadmap(cfg_copy.roadmap_path)
    assert count_pending(reloaded) == 2 + cfg_copy.curriculum.expand_batch_size
    assert reloaded.tracks[-1].lessons[0].lesson_id == "L025"


def test_next_pending_and_update() -> None:
    cfg = load_config()
    roadmap = load_roadmap(cfg.roadmap_path)
    # Normalize first two lessons in-memory so test does not depend on live published state
    roadmap.tracks[0].lessons[0].status = "pending"
    roadmap.tracks[0].lessons[1].status = "pending"
    nxt = get_next_pending_lesson(roadmap)
    assert nxt is not None
    _, lesson = nxt
    assert lesson.lesson_id == "L001"
    update_lesson_record(roadmap, "L001", status="published", longform_video_id="abc123")
    nxt2 = get_next_pending_lesson(roadmap)
    assert nxt2 is not None
    assert nxt2[1].lesson_id == "L002"
