"""Tests for Make.com / Zapier webhook uploader and blueprint."""

import json
from unittest.mock import MagicMock, patch

from ai_academy.config import load_config
from ai_academy.webhook_uploader import build_webhook_payload, send_webhook_upload


def test_make_blueprint_is_valid_json() -> None:
    cfg = load_config()
    bp_path = cfg.assets_dir / "make_youtube_blueprint.json"
    assert bp_path.exists()
    data = json.loads(bp_path.read_text(encoding="utf-8"))
    modules = [node["module"] for node in data["flow"]]
    assert "gateway:CustomWebHook" in modules
    assert "youtube:uploadVideo" in modules


def test_build_webhook_payload_shorts_and_longform() -> None:
    lf = build_webhook_payload(
        lesson_id="L001",
        format_name="longform",
        title="1강 제목",
        description="설명",
        tags=["AI", "기초"],
        privacy="unlisted",
        video_url="https://example.com/longform.mp4",
        thumbnail_url="https://example.com/thumb.png",
        classroom_url="https://sylforge.github.io/ai-easy-academy/lessons/L001/",
    )
    assert lf["is_shorts"] is False
    assert lf["privacy_status"] == "unlisted"
    assert lf["thumbnail_url"].endswith("thumb.png")

    sh = build_webhook_payload(
        lesson_id="L001",
        format_name="shorts",
        title="짧은 꿀팁",
        description="설명",
        tags=["AI"],
        privacy="scheduled",
        video_url="https://example.com/shorts.mp4",
    )
    assert sh["is_shorts"] is True
    assert sh["title"].endswith("#Shorts")
    assert "Shorts" in sh["tags"]
    assert sh["privacy_status"] == "private"


def test_send_webhook_upload_retries_and_succeeds() -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"video_id": "yt123", "url": "https://youtu.be/yt123"}

    with patch("ai_academy.webhook_uploader.requests.post", return_value=mock_resp) as post_fn:
        out = send_webhook_upload(
            "https://hook.make.com/test",
            {"title": "hello"},
            token="secret-token",
        )
        assert out["video_id"] == "yt123"
        assert post_fn.call_count == 1
        assert post_fn.call_args.kwargs["headers"]["Authorization"] == "Bearer secret-token"
