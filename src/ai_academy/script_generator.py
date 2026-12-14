"""Script generation and ChatGPT Plus JSON import."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ai_academy.config import AppConfig, load_prompt_sections
from ai_academy.gemini_client import AIClientProtocol
from ai_academy.models import CurriculumLesson, CurriculumTrack, LessonScript, ShortsScript


def generate_lesson_scripts(
    gemini: AIClientProtocol,
    config: AppConfig,
    track: CurriculumTrack,
    lesson: CurriculumLesson,
    *,
    force: bool = False,
    from_script_path: Path | None = None,
) -> tuple[LessonScript, ShortsScript]:
    """Generate (or load cached / imported) LessonScript and ShortsScript."""
    lesson_build_dir = config.build_dir / lesson.lesson_id
    lesson_build_dir.mkdir(parents=True, exist_ok=True)
    longform_json_path = lesson_build_dir / "lesson_script.json"
    shorts_json_path = lesson_build_dir / "shorts_script.json"

    classroom_url = f"{config.channel.pages_base_url}/lessons/{lesson.lesson_id}/"
    lesson_num_match = re.search(r"(\d+)$", lesson.lesson_id)
    lesson_number = int(lesson_num_match.group(1)) if lesson_num_match else 1

    if from_script_path is not None:
        raw_text = from_script_path.read_text(encoding="utf-8")
        # Strip accidental markdown code fences if copied directly from ChatGPT Plus UI
        raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text.strip())
        raw_text = re.sub(r"\s*```$", "", raw_text.strip())
        longform_script = LessonScript.model_validate(json.loads(raw_text))
        longform_json_path.write_text(
            longform_script.model_dump_json(indent=2), encoding="utf-8"
        )
    elif longform_json_path.exists() and not force:
        longform_script = LessonScript.model_validate_json(
            longform_json_path.read_text(encoding="utf-8")
        )
    else:
        sys_inst, user_tpl = load_prompt_sections(config.prompts_dir / "02_longform_script.md")
        prompt = user_tpl.format(
            lesson_id=lesson.lesson_id,
            lesson_number=lesson_number,
            track_title=track.title,
            title=lesson.title,
            target_skill=lesson.target_skill,
            everyday_example=lesson.everyday_example,
            tool_url=lesson.tool_url,
            estimated_minutes=lesson.estimated_minutes,
            inspired_by=lesson.inspired_by or "모두의 AI 교실 표준",
            classroom_url=classroom_url,
        )
        longform_script = gemini.generate_json(
            prompt=prompt,
            schema_model=LessonScript,
            system_instruction=sys_inst,
        )
        longform_json_path.write_text(
            longform_script.model_dump_json(indent=2), encoding="utf-8"
        )

    if shorts_json_path.exists() and not force and from_script_path is None:
        shorts_script = ShortsScript.model_validate_json(
            shorts_json_path.read_text(encoding="utf-8")
        )
    else:
        sys_s, user_s = load_prompt_sections(config.prompts_dir / "03_shorts_script.md")
        primary_prompt = (
            longform_script.copyable_prompts[0].prompt_text
            if longform_script.copyable_prompts
            else "초등학생도 이해하게 3단계로 쉽게 설명해 줘!"
        )
        prompt_s = user_s.format(
            lesson_id=lesson.lesson_id,
            title=lesson.title,
            primary_prompt=primary_prompt,
            tool_url=lesson.tool_url,
            longform_title=longform_script.youtube_title,
            classroom_url=classroom_url,
        )
        shorts_script = gemini.generate_json(
            prompt=prompt_s,
            schema_model=ShortsScript,
            system_instruction=sys_s,
        )
        shorts_json_path.write_text(
            shorts_script.model_dump_json(indent=2), encoding="utf-8"
        )

    return longform_script, shorts_script
