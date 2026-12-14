"""Zero-Google-Cloud YouTube auto-upload via GitHub Releases media hosting + Webhook (Make.com / Zapier)."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

import requests

from ai_academy.config import AppConfig
from ai_academy.models import UploadResult


def build_webhook_payload(
    *,
    lesson_id: str,
    format_name: str,
    title: str,
    description: str,
    tags: list[str],
    privacy: str,
    video_url: str,
    thumbnail_url: str | None = None,
    srt_url: str | None = None,
    classroom_url: str = "",
    category_id: str = "27",
) -> dict[str, Any]:
    """Build clean JSON payload for Make.com / Zapier / custom YouTube upload webhooks."""
    clean_tags = list(dict.fromkeys([t.strip() for t in tags if t.strip()]))
    clean_title = title.strip()
    is_shorts = format_name == "shorts"
    if is_shorts:
        if "#shorts" not in clean_title.lower():
            clean_title = f"{clean_title} #Shorts"
        if not any(t.lower() == "shorts" for t in clean_tags):
            clean_tags.insert(0, "Shorts")

    norm_privacy = privacy.strip().lower()
    if norm_privacy not in {"private", "unlisted", "public"}:
        norm_privacy = "private"

    return {
        "lesson_id": lesson_id,
        "format_name": format_name,
        "is_shorts": is_shorts,
        "title": clean_title[:100],
        "description": description[:5000],
        "tags": clean_tags[:20],
        "privacy_status": norm_privacy,
        "category_id": category_id,
        "video_url": video_url,
        "thumbnail_url": thumbnail_url or "",
        "srt_url": srt_url or "",
        "classroom_url": classroom_url,
    }


def publish_release_media(
    repo: str,
    lesson_id: str,
    files: list[Path],
) -> dict[str, str]:
    """Upload rendered MP4/PNG/SRT files to a GitHub Release so Make.com/Zapier can fetch via HTTPS."""
    existing_files = [f for f in files if f and f.exists()]
    if not existing_files:
        return {}

    tag = f"media-{lesson_id.lower()}"
    view_proc = subprocess.run(
        ["gh", "release", "view", tag, "--repo", repo],
        capture_output=True,
        text=True,
    )
    if view_proc.returncode != 0:
        create_cmd = [
            "gh",
            "release",
            "create",
            tag,
            *[str(f) for f in existing_files],
            "--repo",
            repo,
            "--title",
            f"Media Assets {lesson_id}",
            "--notes",
            f"Automated media bundle for {lesson_id}",
        ]
        proc = subprocess.run(create_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"GitHub Release creation failed: {proc.stderr.strip()}")
    else:
        upload_cmd = [
            "gh",
            "release",
            "upload",
            tag,
            *[str(f) for f in existing_files],
            "--repo",
            repo,
            "--clobber",
        ]
        proc = subprocess.run(upload_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"GitHub Release upload failed: {proc.stderr.strip()}")

    return {
        f.name: f"https://github.com/{repo}/releases/download/{tag}/{f.name}"
        for f in existing_files
    }


def send_webhook_upload(
    webhook_url: str,
    payload: dict[str, Any],
    *,
    token: str | None = None,
    timeout: int = 30,
) -> dict[str, Any]:
    """POST JSON payload to Make.com / Zapier / custom webhook with retry."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    last_err: Exception | None = None
    for attempt in range(3):
        try:
            resp = requests.post(webhook_url, json=payload, headers=headers, timeout=timeout)
            if 200 <= resp.status_code < 300:
                try:
                    data = resp.json()
                    return data if isinstance(data, dict) else {"raw": resp.text}
                except ValueError:
                    return {"status": "accepted", "raw": resp.text}
            last_err = RuntimeError(f"Webhook HTTP {resp.status_code}: {resp.text[:300]}")
        except requests.RequestException as exc:
            last_err = exc
        if attempt < 2:
            time.sleep(2**attempt)

    assert last_err is not None
    raise last_err


def upload_via_webhook(
    config: AppConfig,
    *,
    lesson_id: str,
    format_name: str,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy: str,
    thumbnail_path: Path | None = None,
    srt_path: Path | None = None,
) -> UploadResult:
    """Host media on GitHub Releases and trigger Make.com / Zapier YouTube upload webhook."""
    webhook_url = os.getenv("YOUTUBE_WEBHOOK_URL", "").strip()
    if not webhook_url:
        raise RuntimeError(
            "YOUTUBE_WEBHOOK_URL이 설정되어 있지 않습니다. `uv run academy setup-ui`에서 Webhook 주소를 입력해 주세요."
        )
    webhook_secret = os.getenv("YOUTUBE_WEBHOOK_SECRET", "").strip() or None

    media_files = [video_path]
    if thumbnail_path and thumbnail_path.exists():
        media_files.append(thumbnail_path)
    if srt_path and srt_path.exists():
        media_files.append(srt_path)

    urls = publish_release_media(config.channel.github_repo, lesson_id, media_files)
    video_url = urls[video_path.name]
    thumb_url = urls.get(thumbnail_path.name) if thumbnail_path else None
    srt_url = urls.get(srt_path.name) if srt_path else None
    classroom_url = f"{config.channel.pages_base_url}/lessons/{lesson_id}/"

    payload = build_webhook_payload(
        lesson_id=lesson_id,
        format_name=format_name,
        title=title,
        description=description,
        tags=tags,
        privacy=privacy,
        video_url=video_url,
        thumbnail_url=thumb_url,
        srt_url=srt_url,
        classroom_url=classroom_url,
        category_id=config.youtube.category_id,
    )
    resp_data = send_webhook_upload(webhook_url, payload, token=webhook_secret)
    returned_id = str(resp_data.get("video_id") or f"webhook-{lesson_id}-{format_name}")
    returned_url = str(resp_data.get("url") or video_url)

    return UploadResult(
        format_name="shorts" if format_name == "shorts" else "longform",
        video_id=returned_id,
        url=returned_url,
        privacy_status=payload["privacy_status"],
    )
