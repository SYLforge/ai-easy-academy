"""Typer CLI (`academy`) for doctors, rendering, publishing, and one-time setup."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ai_academy.config import load_config
from ai_academy.curriculum import expand_curriculum_once, iter_lessons, load_roadmap, save_roadmap
from ai_academy.gemini_client import build_ai_client
from ai_academy.pipeline import run_pipeline
from ai_academy.renderer import get_ffmpeg_path
from ai_academy.site_builder import build_site
from ai_academy.youtube_client import has_youtube_credentials, run_oauth_setup

app = typer.Typer(
    name="academy",
    help="모두의 AI 교실 — 초등학생·어르신 대상 완전자동화 유튜브 AI 강의 CLI",
    no_args_is_help=True,
)
console = Console()


@app.command()
def doctor() -> None:
    """로컬 환경(FFmpeg, Playwright, 한국어 폰트, Gemini, YouTube, GitHub CLI) 상태를 진단합니다."""
    config = load_config()
    table = Table(title="모두의 AI 교실 환경 진단 (academy doctor)")
    table.add_column("항목", style="bold")
    table.add_column("상태")
    table.add_column("세부 정보")

    # FFmpeg
    try:
        ff = get_ffmpeg_path()
        table.add_row("FFmpeg", "[green]OK[/green]", ff)
    except Exception as exc:
        table.add_row("FFmpeg", "[red]MISSING[/red]", str(exc))

    # Playwright Chromium
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            exe = p.chromium.executable_path
            ok = Path(exe).exists()
        table.add_row(
            "Playwright Chromium",
            "[green]OK[/green]" if ok else "[yellow]INSTALL NEEDED[/yellow]",
            exe,
        )
    except Exception as exc:
        table.add_row("Playwright Chromium", "[red]ERROR[/red]", str(exc))

    # Korean Font
    font_path = config.resolve_korean_font()
    table.add_row(
        "한국어 폰트 번들",
        "[green]OK[/green]" if font_path else "[yellow]SYSTEM FALLBACK[/yellow]",
        str(font_path or "Malgun Gothic / Noto Sans CJK"),
    )

    # Gemini Key
    g_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    table.add_row(
        "Gemini API Key",
        "[green]SET[/green]" if g_key else "[yellow]PENDING (.env 입력 필요)[/yellow]",
        "gemini-3.8-flash / 3.1-flash-image / 3.8-flash-tts",
    )

    # YouTube OAuth
    yt_ok = has_youtube_credentials(config)
    table.add_row(
        "YouTube OAuth",
        "[green]READY[/green]" if yt_ok else "[yellow]PENDING (setup-youtube 필요)[/yellow]",
        str(config.secrets_dir / "youtube_token.json"),
    )

    # GitHub CLI
    gh_bin = shutil.which("gh")
    gh_detail = "미설치"
    gh_status = "[red]MISSING[/red]"
    if gh_bin:
        proc = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True)
        out = (proc.stdout + proc.stderr).strip()
        if proc.returncode == 0:
            has_wf = "workflow" in out
            gh_status = "[green]OK[/green]" if has_wf else "[yellow]NEED workflow SCOPE[/yellow]"
            gh_detail = "로그인됨" + ("" if has_wf else " (gh auth refresh -s workflow 권장)")
        else:
            gh_status = "[yellow]NOT LOGGED IN[/yellow]"
            gh_detail = "gh auth login 필요"
    table.add_row("GitHub CLI (gh)", gh_status, gh_detail)

    console.print(table)


@app.command("list-lessons")
def list_lessons() -> None:
    """현재 커리큘럼 로드맵(roadmap.yaml) 목록을 표로 출력합니다."""
    config = load_config()
    roadmap = load_roadmap(config.roadmap_path)
    table = Table(title=f"{config.channel.name} 커리큘럼 로드맵")
    table.add_column("ID", style="cyan bold")
    table.add_column("상태")
    table.add_column("트랙")
    table.add_column("제목")
    table.add_column("예상")
    table.add_column("참고 트렌드")

    for track, lesson in iter_lessons(roadmap):
        status_fmt = {
            "pending": "[yellow]pending[/yellow]",
            "generated": "[blue]generated[/blue]",
            "published": "[green]published[/green]",
        }.get(lesson.status, lesson.status)
        table.add_row(
            lesson.lesson_id,
            status_fmt,
            track.track_id,
            lesson.title,
            f"{lesson.estimated_minutes}분",
            lesson.inspired_by,
        )
    console.print(table)


@app.command("expand-curriculum")
def expand_curriculum(
    mock: bool = typer.Option(False, "--mock", help="API 호출 없이 모의 트랙을 추가합니다."),
) -> None:
    """다음 6강 트랙을 AI로 자동 기획하여 curriculum/roadmap.yaml에 추가합니다."""
    config = load_config()
    roadmap = load_roadmap(config.roadmap_path)
    client = build_ai_client(config, mock=mock)
    new_track = expand_curriculum_once(roadmap, client, config)
    save_roadmap(roadmap, config.roadmap_path)
    build_site(config)
    console.print(
        f"[green]새 트랙 추가 완료:[/green] {new_track.track_id} - {new_track.title} ({len(new_track.lessons)}강)"
    )


@app.command("build-site")
def build_site_cmd() -> None:
    """인터랙티브 따라하기 웹 교실(site/)을 최신 상태로 다시 생성합니다."""
    config = load_config()
    index_path = build_site(config)
    console.print(f"[green]웹 교실 생성 완료:[/green] {index_path}")


@app.command()
def run(
    lesson: str | None = typer.Option(None, "--lesson", help="특정 강의 ID (예: L001). 미지정 시 다음 pending 강의"),
    video_format: str = typer.Option("both", "--format", help="both | longform | shorts"),
    privacy: str | None = typer.Option(None, "--privacy", help="private | unlisted | scheduled | public"),
    upload: bool = typer.Option(False, "--upload/--no-upload", help="YouTube 업로드 실행 여부"),
    mock: bool = typer.Option(False, "--mock", help="Gemini API 키 없이 모의 렌더링 테스트"),
    force: bool = typer.Option(False, "--force", help="캐시 무시하고 대본/미디어 재생성"),
    from_script: Annotated[
        Path | None,
        typer.Option("--from-script", help="ChatGPT Plus 웹에서 만든 JSON 대본 파일 불러오기"),
    ] = None,
) -> None:
    """전체 자동화 파이프라인(대본→이미지/TTS→영상→웹교실→유튜브)을 실행합니다."""
    config = load_config()
    summary = run_pipeline(
        config,
        lesson_id=lesson,
        video_format=video_format,
        privacy=privacy,
        upload=upload,
        mock=mock,
        force=force,
        from_script_path=from_script,
    )
    console.print(f"\n[bold green]✅ 완료: {summary.lesson_id} - {summary.lesson_title}[/bold green]")
    for fmt, res in summary.rendered.items():
        console.print(
            f"  • [{fmt}] {res.video_path} ({res.duration_seconds:.1f}초) | 자막: {res.srt_path}"
        )
    for fmt, up in summary.uploads.items():
        console.print(f"  • [YouTube {fmt}] {up.url} ({up.privacy_status})")
    console.print(f"  • [학습 가이드] {summary.doc_path}")
    console.print(f"  • [웹 교실] {summary.classroom_path}")


@app.command("setup-youtube")
def setup_youtube(
    client_secret: Annotated[
        Path | None,
        typer.Option(
            "--client-secret",
            help="Google Cloud OAuth JSON 경로 (기본: secrets/youtube_client_secret.json)",
        ),
    ] = None,
) -> None:
    """Google Cloud OAuth 1회 로그인을 진행해 secrets/youtube_token.json을 저장합니다."""
    config = load_config()
    secret_path = client_secret or (config.secrets_dir / "youtube_client_secret.json")
    token_path = config.secrets_dir / "youtube_token.json"
    info = run_oauth_setup(secret_path, token_path)
    console.print(f"[green]YouTube OAuth 인증 완료![/green] 저장 경로: {info['token_path']}")


@app.command("setup-github")
def setup_github(
    repo: str | None = typer.Option(None, "--repo", help="대상 GitHub 저장소 (예: SYLforge/ai-easy-academy)"),
) -> None:
    """로컬 .env 및 youtube_token.json의 시크릿을 GitHub Actions Secrets에 자동 등록합니다."""
    config = load_config()
    target_repo = repo or config.channel.github_repo
    secrets_map: dict[str, str] = {}

    g_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if g_key:
        secrets_map["GEMINI_API_KEY"] = g_key

    token_path = config.secrets_dir / "youtube_token.json"
    if token_path.exists():
        data = json.loads(token_path.read_text(encoding="utf-8"))
        for env_name, json_key in [
            ("YOUTUBE_CLIENT_ID", "client_id"),
            ("YOUTUBE_CLIENT_SECRET", "client_secret"),
            ("YOUTUBE_REFRESH_TOKEN", "refresh_token"),
        ]:
            val = data.get(json_key) or os.getenv(env_name)
            if val:
                secrets_map[env_name] = val
    else:
        for env_name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
            val = os.getenv(env_name)
            if val:
                secrets_map[env_name] = val

    if not secrets_map:
        raise typer.BadParameter(
            "등록할 시크릿이 없습니다. `.env`에 GEMINI_API_KEY를 넣거나 `academy setup-youtube`를 먼저 실행하세요."
        )

    for key, val in secrets_map.items():
        proc = subprocess.run(
            ["gh", "secret", "set", key, "--repo", target_repo],
            input=val,
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            console.print(f"[red]실패 ({key}):[/red] {proc.stderr.strip()}")
            raise typer.Exit(1)
        console.print(f"[green]등록 완료:[/green] {key} -> {target_repo}")
