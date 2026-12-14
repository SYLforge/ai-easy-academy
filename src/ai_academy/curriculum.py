"""Curriculum roadmap loading, lookup, status persistence, and automatic expansion."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import yaml

from ai_academy.config import AppConfig, load_prompt_sections
from ai_academy.models import (
    CurriculumLesson,
    CurriculumRoadmap,
    CurriculumTrack,
    GeneratedTrackPlan,
)


class JsonGenerator(Protocol):
    def generate_json(
        self,
        prompt: str,
        schema_model: type[GeneratedTrackPlan],
        system_instruction: str = "",
    ) -> GeneratedTrackPlan: ...


def load_roadmap(roadmap_path: Path) -> CurriculumRoadmap:
    if not roadmap_path.exists():
        return CurriculumRoadmap()
    data = yaml.safe_load(roadmap_path.read_text(encoding="utf-8")) or {}
    return CurriculumRoadmap.model_validate(data)


def save_roadmap(roadmap: CurriculumRoadmap, roadmap_path: Path) -> None:
    roadmap_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = yaml.safe_dump(
        roadmap.model_dump(mode="json"),
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=120,
    )
    roadmap_path.write_text(serialized, encoding="utf-8")


def iter_lessons(roadmap: CurriculumRoadmap) -> list[tuple[CurriculumTrack, CurriculumLesson]]:
    pairs: list[tuple[CurriculumTrack, CurriculumLesson]] = []
    for track in roadmap.tracks:
        for lesson in track.lessons:
            pairs.append((track, lesson))
    return pairs


def count_pending(roadmap: CurriculumRoadmap) -> int:
    return sum(1 for _, lesson in iter_lessons(roadmap) if lesson.status == "pending")


def get_lesson(roadmap: CurriculumRoadmap, lesson_id: str) -> tuple[CurriculumTrack, CurriculumLesson]:
    target = lesson_id.strip().upper()
    for track, lesson in iter_lessons(roadmap):
        if lesson.lesson_id.upper() == target:
            return track, lesson
    raise KeyError(f"Lesson '{lesson_id}' not found in curriculum roadmap.")


def get_next_pending_lesson(roadmap: CurriculumRoadmap) -> tuple[CurriculumTrack, CurriculumLesson] | None:
    for track, lesson in iter_lessons(roadmap):
        if lesson.status == "pending":
            return track, lesson
    return None


def _next_ids(roadmap: CurriculumRoadmap) -> tuple[str, int]:
    max_track = 0
    max_lesson = 0
    for track in roadmap.tracks:
        m_t = re.search(r"(\d+)$", track.track_id)
        if m_t:
            max_track = max(max_track, int(m_t.group(1)))
        for lesson in track.lessons:
            m_l = re.search(r"(\d+)$", lesson.lesson_id)
            if m_l:
                max_lesson = max(max_lesson, int(m_l.group(1)))
    return f"T{max_track + 1:02d}", max_lesson + 1


def expand_curriculum_once(
    roadmap: CurriculumRoadmap,
    gemini: JsonGenerator,
    config: AppConfig,
) -> CurriculumTrack:
    """Use Gemini + prompts/01_curriculum_expander.md to append a new Track of lessons."""
    next_track_id, start_num = _next_ids(roadmap)
    next_lesson_id = f"L{start_num:03d}"
    existing_titles = "\n".join(
        f"- {lesson.lesson_id}: {lesson.title}" for _, lesson in iter_lessons(roadmap)
    )

    sys_inst, user_tpl = load_prompt_sections(config.prompts_dir / "01_curriculum_expander.md")
    if not sys_inst:
        sys_inst = "초등학생과 어르신을 위한 쉬운 AI 교육 커리큘럼 설계자입니다."
    if not user_tpl:
        user_tpl = (
            "기존 강의:\n{existing_titles}\n\n다음 트랙 {next_track_id}, 시작 번호 {next_lesson_id}, "
            "{batch_size}개 강의를 JSON으로 작성하세요."
        )

    prompt = user_tpl.format(
        existing_titles=existing_titles or "(없음)",
        next_track_id=next_track_id,
        next_lesson_id=next_lesson_id,
        batch_size=config.curriculum.expand_batch_size,
    )

    plan = gemini.generate_json(
        prompt=prompt,
        schema_model=GeneratedTrackPlan,
        system_instruction=sys_inst,
    )

    new_lessons: list[CurriculumLesson] = []
    for idx, idea in enumerate(plan.lessons):
        lid = f"L{start_num + idx:03d}"
        new_lessons.append(
            CurriculumLesson(
                lesson_id=lid,
                title=idea.title,
                target_skill=idea.target_skill,
                everyday_example=idea.everyday_example,
                tool_url=idea.tool_url,
                estimated_minutes=idea.estimated_minutes,
                inspired_by=idea.inspired_by,
                difficulty=idea.difficulty,
                status="pending",
            )
        )

    track_num = int(next_track_id[1:])
    title = plan.track_title
    if not title.startswith(f"{track_num}단계"):
        title = f"{track_num}단계: {title}"

    new_track = CurriculumTrack(
        track_id=next_track_id,
        title=title,
        description=plan.track_description,
        lessons=new_lessons,
    )
    roadmap.tracks.append(new_track)
    return new_track


def ensure_curriculum_buffer(
    roadmap: CurriculumRoadmap,
    gemini: JsonGenerator,
    config: AppConfig,
) -> bool:
    """Expand curriculum automatically if pending lessons fall below min_pending_lessons."""
    if count_pending(roadmap) >= config.curriculum.min_pending_lessons:
        return False
    expand_curriculum_once(roadmap, gemini, config)
    save_roadmap(roadmap, config.roadmap_path)
    return True


def update_lesson_record(
    roadmap: CurriculumRoadmap,
    lesson_id: str,
    *,
    status: str | None = None,
    longform_video_id: str | None = None,
    shorts_video_id: str | None = None,
    doc_path: str | None = None,
    classroom_path: str | None = None,
    published_at: str | None = None,
) -> CurriculumLesson:
    _, lesson = get_lesson(roadmap, lesson_id)
    if status is not None:
        lesson.status = status  # type: ignore[assignment]
    if longform_video_id is not None:
        lesson.longform_video_id = longform_video_id
    if shorts_video_id is not None:
        lesson.shorts_video_id = shorts_video_id
    if doc_path is not None:
        lesson.doc_path = doc_path
    if classroom_path is not None:
        lesson.classroom_path = classroom_path
    if published_at is not None:
        lesson.published_at = published_at
    elif status == "published" and not lesson.published_at:
        lesson.published_at = datetime.now(UTC).isoformat()
    return lesson
