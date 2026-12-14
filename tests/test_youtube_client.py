"""Tests for YouTube metadata builder."""

from ai_academy.youtube_client import build_video_body


def test_build_video_body_scheduled_and_shorts() -> None:
    body = build_video_body(
        title="초간단 AI 팁",
        description="설명글",
        tags=["AI", "기초"],
        privacy="scheduled",
        is_shorts=True,
        made_for_kids=False,
        publish_at_iso="2026-12-20T00:00:00Z",
    )
    assert body["snippet"]["title"].endswith("#Shorts")
    assert "Shorts" in body["snippet"]["tags"]
    assert body["snippet"]["categoryId"] == "27"
    assert body["snippet"]["defaultLanguage"] == "ko"
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["publishAt"] == "2026-12-20T00:00:00Z"
    assert body["status"]["selfDeclaredMadeForKids"] is False
