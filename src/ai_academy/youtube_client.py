"""YouTube Data API v3 OAuth setup, video upload, thumbnail, caption, and playlist management."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from ai_academy.config import AppConfig
from ai_academy.models import UploadResult

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]
TOKEN_URI = "https://oauth2.googleapis.com/token"


def build_video_body(
    *,
    title: str,
    description: str,
    tags: list[str],
    privacy: str,
    category_id: str = "27",
    default_language: str = "ko",
    made_for_kids: bool = False,
    is_shorts: bool = False,
    publish_at_iso: str | None = None,
) -> dict[str, Any]:
    """Build YouTube videos().insert request body (pure testable helper)."""
    clean_tags = list(dict.fromkeys([t.strip() for t in tags if t.strip()]))
    clean_title = title.strip()
    if is_shorts:
        if "#shorts" not in clean_title.lower():
            clean_title = f"{clean_title} #Shorts"
        if not any(t.lower() == "shorts" for t in clean_tags):
            clean_tags.insert(0, "Shorts")

    # YouTube requires private + publishAt for scheduled publishing
    status_block: dict[str, Any] = {
        "selfDeclaredMadeForKids": made_for_kids,
    }
    norm_privacy = privacy.strip().lower()
    if norm_privacy == "scheduled":
        status_block["privacyStatus"] = "private"
        status_block["publishAt"] = publish_at_iso or (
            (datetime.now(UTC) + timedelta(hours=24))
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )
    elif norm_privacy in {"private", "unlisted", "public"}:
        status_block["privacyStatus"] = norm_privacy
    else:
        status_block["privacyStatus"] = "private"

    return {
        "snippet": {
            "title": clean_title[:100],
            "description": description[:5000],
            "tags": clean_tags[:20],
            "categoryId": category_id,
            "defaultLanguage": default_language,
            "defaultAudioLanguage": default_language,
        },
        "status": status_block,
    }


def has_youtube_credentials(config: AppConfig) -> bool:
    if (
        os.getenv("YOUTUBE_CLIENT_ID")
        and os.getenv("YOUTUBE_CLIENT_SECRET")
        and os.getenv("YOUTUBE_REFRESH_TOKEN")
    ):
        return True
    return (config.secrets_dir / "youtube_token.json").exists()


def load_youtube_credentials(config: AppConfig) -> Credentials:
    """Load OAuth credentials from env vars (CI) or secrets/youtube_token.json (local)."""
    cid = os.getenv("YOUTUBE_CLIENT_ID")
    csec = os.getenv("YOUTUBE_CLIENT_SECRET")
    rtok = os.getenv("YOUTUBE_REFRESH_TOKEN")

    if cid and csec and rtok:
        creds = Credentials(
            token=None,
            refresh_token=rtok,
            token_uri=TOKEN_URI,
            client_id=cid,
            client_secret=csec,
            scopes=YOUTUBE_SCOPES,
        )
        creds.refresh(Request())
        return creds

    token_path = config.secrets_dir / "youtube_token.json"
    if not token_path.exists():
        raise RuntimeError(
            "YouTube 인증 토큰이 없습니다. `uv run academy setup-youtube`를 먼저 실행하거나 "
            "YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN 환경변수를 설정하세요."
        )
    creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def run_oauth_setup(
    client_secret_path: Path,
    token_output_path: Path,
) -> dict[str, str]:
    """Run one-time interactive desktop OAuth consent flow and save youtube_token.json."""
    if not client_secret_path.exists():
        raise FileNotFoundError(
            f"OAuth 클라이언트 JSON 파일이 없습니다: {client_secret_path}\n"
            "Google Cloud Console에서 데스크톱 앱 OAuth JSON을 다운로드해 위 경로에 저장해 주세요."
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), YOUTUBE_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    token_output_path.parent.mkdir(parents=True, exist_ok=True)
    token_output_path.write_text(creds.to_json(), encoding="utf-8")
    data = json.loads(token_output_path.read_text(encoding="utf-8"))
    return {
        "token_path": str(token_output_path),
        "has_refresh_token": str(bool(data.get("refresh_token"))),
    }


def _get_or_create_playlist(youtube: Any, title: str, privacy: str) -> str | None:
    try:
        resp = youtube.playlists().list(part="snippet,status", mine=True, maxResults=50).execute()
        for item in resp.get("items", []):
            if item.get("snippet", {}).get("title") == title:
                return item["id"]
        created = (
            youtube.playlists()
            .insert(
                part="snippet,status",
                body={
                    "snippet": {"title": title, "defaultLanguage": "ko"},
                    "status": {"privacyStatus": "private" if privacy == "scheduled" else privacy},
                },
            )
            .execute()
        )
        return created.get("id")
    except HttpError:
        return None


def upload_video(
    config: AppConfig,
    *,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy: str,
    format_name: str,
    thumbnail_path: Path | None = None,
    srt_path: Path | None = None,
    playlist_title: str | None = None,
) -> UploadResult:
    """Upload video, thumbnail, caption track, and add to playlist on YouTube."""
    creds = load_youtube_credentials(config)
    youtube = build("youtube", "v3", credentials=creds)

    is_shorts = format_name == "shorts"
    body = build_video_body(
        title=title,
        description=description,
        tags=tags,
        privacy=privacy,
        category_id=config.youtube.category_id,
        default_language=config.youtube.default_language,
        made_for_kids=config.youtube.made_for_kids,
        is_shorts=is_shorts,
    )

    media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]
    actual_privacy = response.get("status", {}).get("privacyStatus", privacy)

    if thumbnail_path and thumbnail_path.exists() and not is_shorts:
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path)),
            ).execute()
        except HttpError:
            pass  # Non-fatal if channel phone verification for custom thumbnails is pending

    if srt_path and srt_path.exists():
        try:
            youtube.captions().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "language": config.youtube.default_language,
                        "name": "한국어 자막",
                        "isDraft": False,
                    }
                },
                media_body=MediaFileUpload(str(srt_path), mimetype="application/x-subrip"),
            ).execute()
        except HttpError:
            pass  # Non-fatal caption upload fallback

    if playlist_title:
        pl_id = _get_or_create_playlist(youtube, playlist_title, actual_privacy)
        if pl_id:
            try:
                youtube.playlistItems().insert(
                    part="snippet",
                    body={
                        "snippet": {
                            "playlistId": pl_id,
                            "resourceId": {"kind": "youtube#video", "videoId": video_id},
                        }
                    },
                ).execute()
            except HttpError:
                pass

    url = (
        f"https://youtube.com/shorts/{video_id}"
        if is_shorts
        else f"https://youtu.be/{video_id}"
    )
    return UploadResult(
        format_name="shorts" if is_shorts else "longform",
        video_id=video_id,
        url=url,
        privacy_status=actual_privacy,
    )
