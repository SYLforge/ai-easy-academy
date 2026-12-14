"""Strict Pydantic v2 schemas for curriculum, scripts, rendering, and YouTube upload."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FollowAlongStep(BaseModel):
    """A single actionable step shown in the interactive classroom sidebar with a timer."""

    step_number: int = Field(ge=1)
    title: str
    instruction: str
    est_seconds: int = Field(ge=10, le=900, default=60)
    action_url: str | None = None
    action_label: str | None = None


class GlossaryTerm(BaseModel):
    """Easy Korean explanation for an unavoidable AI/tech term."""

    term: str
    easy_meaning: str
    analogy: str


class PromptComparison(BaseModel):
    """Side-by-side comparison of a weak prompt vs. a context-rich prompt."""

    bad_prompt: str
    bad_result_note: str
    good_prompt: str
    good_result_note: str


class CopyablePrompt(BaseModel):
    """A transparent prompt block viewers can copy with one click."""

    title: str
    description: str
    tool_name: str = "ChatGPT Plus"
    tool_url: str = "https://chatgpt.com"
    prompt_text: str


class Beat(BaseModel):
    """A single spoken sentence/narration unit synced with a slide and subtitle."""

    narration: str
    subtitle: str
    highlight_index: int | None = None
    emphasis_text: str | None = None


SceneLayout = Literal[
    "title",
    "concept",
    "steps",
    "comparison",
    "prompt_box",
    "chatgpt_demo",
    "homework",
    "outro",
]


class Scene(BaseModel):
    """A visual slide scene composed of 1+ narration beats."""

    scene_id: str
    layout: SceneLayout
    heading: str
    subheading: str | None = None
    bullets: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    comparison: PromptComparison | None = None
    prompt_example: str | None = None
    ai_reply_preview: str | None = None
    glossary: list[GlossaryTerm] = Field(default_factory=list)
    image_prompt: str
    beats: list[Beat] = Field(min_length=1)


class LessonScript(BaseModel):
    """Complete long-form lecture script + interactive classroom payload."""

    lesson_id: str
    youtube_title: str
    youtube_description: str
    tags: list[str] = Field(default_factory=list)
    thumbnail_headline: str
    thumbnail_badge: str
    thumbnail_image_prompt: str
    summary_markdown: str
    estimated_total_minutes: int = Field(ge=1, le=60, default=5)
    primary_tool_name: str = "ChatGPT Plus"
    primary_tool_url: str = "https://chatgpt.com"
    follow_along_steps: list[FollowAlongStep] = Field(default_factory=list)
    copyable_prompts: list[CopyablePrompt] = Field(default_factory=list)
    glossary: list[GlossaryTerm] = Field(default_factory=list)
    scenes: list[Scene] = Field(min_length=3)


class ShortsScript(BaseModel):
    """Complete 45-55s vertical YouTube Shorts script."""

    lesson_id: str
    youtube_title: str
    youtube_description: str
    tags: list[str] = Field(default_factory=list)
    hook_headline: str
    scenes: list[Scene] = Field(min_length=3)


class CurriculumLesson(BaseModel):
    """Single lesson entry stored in curriculum/roadmap.yaml."""

    lesson_id: str
    title: str
    target_skill: str
    everyday_example: str
    tool_url: str = "https://chatgpt.com"
    estimated_minutes: int = 5
    inspired_by: str = ""
    difficulty: Literal["입문", "기초", "활용"] = "입문"
    status: Literal["pending", "generated", "published"] = "pending"
    longform_video_id: str | None = None
    shorts_video_id: str | None = None
    doc_path: str | None = None
    classroom_path: str | None = None
    published_at: str | None = None


class CurriculumTrack(BaseModel):
    """A thematic group of lessons."""

    track_id: str
    title: str
    description: str
    lessons: list[CurriculumLesson] = Field(default_factory=list)


class CurriculumRoadmap(BaseModel):
    """Root curriculum roadmap model."""

    version: int = 1
    channel_name: str = "모두의 AI 교실"
    tracks: list[CurriculumTrack] = Field(default_factory=list)


class GeneratedLessonIdea(BaseModel):
    """Schema returned by Gemini when expanding the curriculum."""

    title: str
    target_skill: str
    everyday_example: str
    tool_url: str = "https://chatgpt.com"
    estimated_minutes: int = Field(ge=3, le=10, default=5)
    inspired_by: str = "코드깎는노인 & 최신 AI 트렌드"
    difficulty: Literal["입문", "기초", "활용"] = "기초"


class GeneratedTrackPlan(BaseModel):
    """Schema returned by Gemini for a new 6-lesson track."""

    track_title: str
    track_description: str
    lessons: list[GeneratedLessonIdea] = Field(min_length=3, max_length=10)


class RenderedVideoResult(BaseModel):
    """Output paths and metadata from rendering a video."""

    format_name: Literal["longform", "shorts"]
    video_path: str
    srt_path: str
    thumbnail_path: str | None = None
    duration_seconds: float
    slide_paths: list[str] = Field(default_factory=list)


class UploadResult(BaseModel):
    """Result from uploading a video to YouTube."""

    format_name: Literal["longform", "shorts"]
    video_id: str
    url: str
    privacy_status: str
