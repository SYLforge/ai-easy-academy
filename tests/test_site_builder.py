"""Tests for interactive classroom static site builder."""

from pathlib import Path

from ai_academy.config import load_config
from ai_academy.site_builder import build_site


def test_build_site_creates_interactive_pages(tmp_path: Path) -> None:
    cfg = load_config()
    temp_cfg = cfg.model_copy(deep=True)
    temp_cfg.root_dir = tmp_path
    (tmp_path / "curriculum").mkdir(parents=True)
    (tmp_path / "prompts").mkdir(parents=True)
    (tmp_path / "curriculum" / "roadmap.yaml").write_text(
        cfg.roadmap_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    for pf in cfg.prompts_dir.glob("*.md"):
        (tmp_path / "prompts" / pf.name).write_text(pf.read_text(encoding="utf-8"), encoding="utf-8")

    # Copy minimal assets for blueprint test
    (tmp_path / "assets").mkdir(parents=True)
    (tmp_path / "assets" / "make_youtube_blueprint.json").write_text(
        (cfg.assets_dir / "make_youtube_blueprint.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    index_path = build_site(temp_cfg)
    assert index_path.exists()
    assert (tmp_path / "site" / "setup" / "index.html").exists()
    assert (tmp_path / "site" / "setup" / "make_youtube_blueprint.json").exists()
    assert (tmp_path / "site" / "trends" / "index.html").exists()
    assert (tmp_path / "site" / "demo" / "index.html").exists()
    assert (tmp_path / "site" / "demo" / "prompts.txt").exists()
    assert (tmp_path / "site" / "demo" / "guide.md").exists()

    demo_html = (tmp_path / "site" / "demo" / "index.html").read_text(encoding="utf-8")
    assert "timer-display" in demo_html
    assert "data-copy-target" in demo_html
    assert "prompts.txt" in demo_html
    assert "skip-link" in demo_html
    assert "sr-announcer" in demo_html
    assert "btn-focus-mode" in demo_html
    assert "btn-tts-toggle" in demo_html
