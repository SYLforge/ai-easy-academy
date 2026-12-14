"""Tests for Pydantic models and MockGeminiClient script generation."""

from ai_academy.config import load_config
from ai_academy.gemini_client import MockGeminiClient
from ai_academy.models import LessonScript, ShortsScript


def test_mock_scripts_roundtrip() -> None:
    cfg = load_config()
    mock = MockGeminiClient(cfg)
    lf = mock.generate_json("강의 ID: L001\n강의 제목: 첫 화면 정복\nURL: https://chatgpt.com", LessonScript)
    sh = mock.generate_json("강의 ID: L001\n강의 제목: 첫 화면 정복\nURL: https://chatgpt.com", ShortsScript)

    assert lf.lesson_id == "L001"
    assert len(lf.follow_along_steps) >= 3
    assert len(lf.copyable_prompts) >= 1
    assert LessonScript.model_validate_json(lf.model_dump_json()).lesson_id == "L001"
    assert "#Shorts" in sh.youtube_title
    assert ShortsScript.model_validate_json(sh.model_dump_json()).lesson_id == "L001"
