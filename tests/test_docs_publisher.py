"""Tests for docs publisher and README table marker updates."""

from pathlib import Path

from ai_academy.config import load_config
from ai_academy.curriculum import load_roadmap
from ai_academy.docs_publisher import LESSONS_END, LESSONS_START, publish_lesson_docs_and_site
from ai_academy.gemini_client import MockGeminiClient
from ai_academy.models import LessonScript


def test_publish_docs_updates_readme_and_site(tmp_path: Path) -> None:
    cfg = load_config()
    temp_cfg = cfg.model_copy(deep=True)
    temp_cfg.root_dir = tmp_path
    (tmp_path / "curriculum").mkdir(parents=True)
    (tmp_path / "prompts").mkdir(parents=True)
    (tmp_path / "curriculum" / "roadmap.yaml").write_text(
        cfg.roadmap_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "README.md").write_text(
        f"# Test\n{LESSONS_START}\nold\n{LESSONS_END}\n", encoding="utf-8"
    )

    roadmap = load_roadmap(temp_cfg.roadmap_path)
    track = roadmap.tracks[0]
    lesson = track.lessons[0]
    script = MockGeminiClient(temp_cfg).generate_json("강의 ID: L001", LessonScript)

    doc_rel, site_rel = publish_lesson_docs_and_site(temp_cfg, track, lesson, script)
    assert (tmp_path / doc_rel).exists()
    assert (tmp_path / site_rel).exists()
    readme_text = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "L001" in readme_text
    assert "old" not in readme_text
