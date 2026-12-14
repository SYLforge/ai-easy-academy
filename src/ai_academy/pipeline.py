"""End-to-end automated lesson pipeline orchestrator."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from ai_academy.config import AppConfig
from ai_academy.curriculum import (
    ensure_curriculum_buffer,
    get_lesson,
    get_next_pending_lesson,
    load_roadmap,
    save_roadmap,
    update_lesson_record,
)
from ai_academy.docs_publisher import publish_lesson_docs_and_site
from ai_academy.gemini_client import build_ai_client
from ai_academy.media_assets import prepare_media_assets
from ai_academy.models import RenderedVideoResult, UploadResult
from ai_academy.renderer import render_lesson_videos
from ai_academy.script_generator import generate_lesson_scripts
from ai_academy.webhook_uploader import upload_via_webhook
from ai_academy.youtube_client import upload_video


@dataclass
class PipelineSummary:
    lesson_id: str
    lesson_title: str
    expanded_curriculum: bool = False
    rendered: dict[str, RenderedVideoResult] = field(default_factory=dict)
    uploads: dict[str, UploadResult] = field(default_factory=dict)
    doc_path: str = ""
    classroom_path: str = ""


def run_pipeline(
    config: AppConfig,
    *,
    lesson_id: str | None = None,
    video_format: str = "both",
    privacy: str | None = None,
    upload: bool = False,
    mock: bool = False,
    force: bool = False,
    from_script_path: Path | None = None,
    upload_mode: str | None = None,
) -> PipelineSummary:
    """Execute full automated lesson pipeline: curriculum -> scripts -> media -> render -> site/docs -> YouTube."""
    ai_client = build_ai_client(config, mock=mock)
    roadmap = load_roadmap(config.roadmap_path)

    expanded = ensure_curriculum_buffer(roadmap, ai_client, config)
    if expanded:
        roadmap = load_roadmap(config.roadmap_path)

    if lesson_id:
        track, lesson = get_lesson(roadmap, lesson_id)
    else:
        nxt = get_next_pending_lesson(roadmap)
        if nxt is None:
            raise RuntimeError("대기 중인 강의가 없습니다.")
        track, lesson = nxt

    longform_script, shorts_script = generate_lesson_scripts(
        ai_client,
        config,
        track,
        lesson,
        force=force,
        from_script_path=from_script_path,
    )

    want_long = video_format in {"both", "longform"}
    want_short = video_format in {"both", "shorts"}

    manifest = prepare_media_assets(
        ai_client,
        config,
        lesson.lesson_id,
        longform_script if want_long else None,
        shorts_script if want_short else None,
        force=force,
    )

    rendered = render_lesson_videos(
        config,
        track,
        lesson.lesson_id,
        longform_script if want_long else None,
        shorts_script if want_short else None,
        manifest,
    )

    doc_path, classroom_path = publish_lesson_docs_and_site(config, track, lesson, longform_script)
    uploads: dict[str, UploadResult] = {}
    target_privacy = (privacy or config.youtube.default_privacy).lower()

    if upload:
        mode = (upload_mode or config.youtube.upload_mode or "auto").lower()
        use_webhook = mode == "webhook" or (
            mode == "auto" and bool(os.getenv("YOUTUBE_WEBHOOK_URL", "").strip())
        )

        if want_long and "longform" in rendered:
            if lesson.longform_video_id and not force:
                uploads["longform"] = UploadResult(
                    format_name="longform",
                    video_id=lesson.longform_video_id,
                    url=f"https://youtu.be/{lesson.longform_video_id}",
                    privacy_status=target_privacy,
                )
            else:
                thumb_p = (
                    Path(rendered["longform"].thumbnail_path)
                    if rendered["longform"].thumbnail_path
                    else None
                )
                srt_p = Path(rendered["longform"].srt_path)
                if use_webhook:
                    res_lf = upload_via_webhook(
                        config,
                        lesson_id=lesson.lesson_id,
                        format_name="longform",
                        video_path=Path(rendered["longform"].video_path),
                        title=longform_script.youtube_title,
                        description=longform_script.youtube_description,
                        tags=longform_script.tags,
                        privacy=target_privacy,
                        thumbnail_path=thumb_p,
                        srt_path=srt_p,
                    )
                else:
                    res_lf = upload_video(
                        config,
                        video_path=Path(rendered["longform"].video_path),
                        title=longform_script.youtube_title,
                        description=longform_script.youtube_description,
                        tags=longform_script.tags,
                        privacy=target_privacy,
                        format_name="longform",
                        thumbnail_path=thumb_p,
                        srt_path=srt_p,
                        playlist_title=config.youtube.longform_playlist_title,
                    )
                uploads["longform"] = res_lf
                lesson.longform_video_id = res_lf.video_id

        if want_short and "shorts" in rendered:
            if lesson.shorts_video_id and not force:
                uploads["shorts"] = UploadResult(
                    format_name="shorts",
                    video_id=lesson.shorts_video_id,
                    url=f"https://youtube.com/shorts/{lesson.shorts_video_id}",
                    privacy_status=target_privacy,
                )
            else:
                desc = shorts_script.youtube_description
                if "longform" in uploads:
                    desc = f"📺 풀버전 강의 보기: {uploads['longform'].url}\n\n{desc}"
                srt_p_s = Path(rendered["shorts"].srt_path)
                if use_webhook:
                    res_sh = upload_via_webhook(
                        config,
                        lesson_id=lesson.lesson_id,
                        format_name="shorts",
                        video_path=Path(rendered["shorts"].video_path),
                        title=shorts_script.youtube_title,
                        description=desc,
                        tags=shorts_script.tags,
                        privacy=target_privacy,
                        srt_path=srt_p_s,
                    )
                else:
                    res_sh = upload_video(
                        config,
                        video_path=Path(rendered["shorts"].video_path),
                        title=shorts_script.youtube_title,
                        description=desc,
                        tags=shorts_script.tags,
                        privacy=target_privacy,
                        format_name="shorts",
                        srt_path=srt_p_s,
                        playlist_title=config.youtube.shorts_playlist_title,
                    )
                uploads["shorts"] = res_sh
                lesson.shorts_video_id = res_sh.video_id

        # Refresh docs & site so embedded YouTube players appear immediately
        doc_path, classroom_path = publish_lesson_docs_and_site(
            config, track, lesson, longform_script
        )

    new_status = "published" if uploads else "generated"
    update_lesson_record(
        roadmap,
        lesson.lesson_id,
        status=new_status,
        longform_video_id=lesson.longform_video_id,
        shorts_video_id=lesson.shorts_video_id,
        doc_path=doc_path,
        classroom_path=classroom_path,
    )
    save_roadmap(roadmap, config.roadmap_path)
    # Refresh home index & README status table
    publish_lesson_docs_and_site(config, track, lesson, longform_script)

    return PipelineSummary(
        lesson_id=lesson.lesson_id,
        lesson_title=lesson.title,
        expanded_curriculum=expanded,
        rendered=rendered,
        uploads=uploads,
        doc_path=doc_path,
        classroom_path=classroom_path,
    )
