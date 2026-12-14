"""Publish Markdown lesson study guides, docs/index.md, README table, and static site."""

from __future__ import annotations

import re
from pathlib import Path

from ai_academy.config import AppConfig
from ai_academy.curriculum import iter_lessons, load_roadmap
from ai_academy.models import CurriculumLesson, CurriculumTrack, LessonScript
from ai_academy.site_builder import build_site, format_lesson_guide_md, publish_lesson_to_site

LESSONS_START = "<!-- LESSONS_START -->"
LESSONS_END = "<!-- LESSONS_END -->"


def _slugify(lesson_id: str, title: str) -> str:
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-").lower()
    if ascii_part:
        return f"{lesson_id.lower()}-{ascii_part[:36]}"
    return lesson_id.lower()


def build_readme_lessons_table(config: AppConfig) -> str:
    roadmap = load_roadmap(config.roadmap_path)
    lines = [
        "| 강의 | 트랙 | 제목 | 유튜브 | 따라하기 교실 | 상태 |",
        "|---|---|---|---|---|---|",
    ]
    for track, lesson in iter_lessons(roadmap):
        track_short = track.title.split(":", 1)[0]
        yt_parts = []
        if lesson.longform_video_id:
            yt_parts.append(f"[롱폼](https://youtu.be/{lesson.longform_video_id})")
        if lesson.shorts_video_id:
            yt_parts.append(f"[쇼츠](https://youtube.com/shorts/{lesson.shorts_video_id})")
        yt_cell = " · ".join(yt_parts) if yt_parts else "준비 중"

        classroom_links = []
        if lesson.classroom_path and (config.root_dir / lesson.classroom_path).exists():
            classroom_links.append(
                f"[웹 교실]({config.channel.pages_base_url}/lessons/{lesson.lesson_id}/)"
            )
        elif lesson.lesson_id == "L001":
            classroom_links.append(f"[체험판]({config.channel.pages_base_url}/demo/)")
        if lesson.doc_path and (config.root_dir / lesson.doc_path).exists():
            classroom_links.append(f"[요약]({lesson.doc_path})")
        classroom_cell = " · ".join(classroom_links) if classroom_links else f"[실습 툴]({lesson.tool_url})"

        lines.append(
            f"| {lesson.lesson_id} | {track_short} | {lesson.title} | {yt_cell} | {classroom_cell} | {lesson.status} |"
        )
    return "\n".join(lines)


def update_readme_lessons_table(config: AppConfig) -> None:
    if not config.readme_path.exists():
        return
    content = config.readme_path.read_text(encoding="utf-8")
    if LESSONS_START not in content or LESSONS_END not in content:
        return
    before, rest = content.split(LESSONS_START, 1)
    _, after = rest.split(LESSONS_END, 1)
    table = build_readme_lessons_table(config)
    updated = f"{before}{LESSONS_START}\n{table}\n{LESSONS_END}{after}"
    config.readme_path.write_text(updated, encoding="utf-8")


def update_docs_index(config: AppConfig) -> Path:
    config.docs_dir.mkdir(parents=True, exist_ok=True)
    index_path = config.docs_dir / "index.md"
    table = build_readme_lessons_table(config)
    body = (
        f"# 📚 {config.channel.name} 무료 강의 자료실\n\n"
        f"> 인터랙티브 따라하기 웹 교실(타이머 + 원클릭 복붙): {config.channel.pages_base_url}\n\n"
        f"{table}\n"
    )
    index_path.write_text(body, encoding="utf-8")
    return index_path


def publish_lesson_docs_and_site(
    config: AppConfig,
    track: CurriculumTrack,
    lesson: CurriculumLesson,
    script: LessonScript,
) -> tuple[str, str]:
    """Write docs/lessons/*.md, update site/lessons/<id>/, docs/index.md, and README.md."""
    lessons_docs_dir = config.docs_dir / "lessons"
    lessons_docs_dir.mkdir(parents=True, exist_ok=True)

    slug = _slugify(lesson.lesson_id, lesson.title)
    doc_file = lessons_docs_dir / f"{slug}.md"
    doc_file.write_text(format_lesson_guide_md(track, lesson, script), encoding="utf-8")
    rel_doc = doc_file.relative_to(config.root_dir).as_posix()

    site_file = publish_lesson_to_site(config, track, lesson, script)
    rel_site = site_file.relative_to(config.root_dir).as_posix()

    lesson.doc_path = rel_doc
    lesson.classroom_path = rel_site

    update_docs_index(config)
    update_readme_lessons_table(config)
    build_site(config)
    return rel_doc, rel_site
