"""Tests for accessible localhost Setup Studio and .env safe upsert."""

from pathlib import Path

from ai_academy.config import load_config
from ai_academy.setup_server import (
    collect_github_secrets,
    get_setup_status,
    render_setup_studio_html,
    upsert_env_vars,
)


def test_upsert_env_vars_preserves_existing_lines(tmp_path: Path, monkeypatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nFOO=bar\nGEMINI_API_KEY=old\n", encoding="utf-8")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_WEBHOOK_URL", raising=False)

    upsert_env_vars(
        env_file,
        {"GEMINI_API_KEY": "new-key", "YOUTUBE_WEBHOOK_URL": "https://hook.make.com/abc"},
    )
    content = env_file.read_text(encoding="utf-8")
    assert "# comment" in content
    assert "FOO=bar" in content
    assert "GEMINI_API_KEY=new-key" in content
    assert "YOUTUBE_WEBHOOK_URL=https://hook.make.com/abc" in content


def test_setup_studio_html_has_accessibility_and_blueprint() -> None:
    cfg = load_config()
    html = render_setup_studio_html(cfg)
    assert "skip-link" in html
    assert "btn-tts" in html
    assert "btn-contrast" in html
    assert "/download/make-blueprint" in html
    assert "gemini-key" in html
    assert "webhook-url" in html


def test_collect_secrets_and_status(monkeypatch) -> None:
    cfg = load_config()
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setenv("YOUTUBE_WEBHOOK_URL", "https://hook.make.com/xyz")
    secrets = collect_github_secrets(cfg)
    assert secrets["GEMINI_API_KEY"] == "test-gemini"
    assert secrets["YOUTUBE_WEBHOOK_URL"] == "https://hook.make.com/xyz"
    st = get_setup_status(cfg)
    assert st["gemini_ready"] is True
    assert st["youtube_webhook_ready"] is True
    assert st["youtube_ready"] is True
