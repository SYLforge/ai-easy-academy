"""Configuration loader for channel.yaml, .env, and transparent prompts."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field


class ChannelConfig(BaseModel):
    name: str = "모두의 AI 교실"
    tagline: str = "초등학생부터 어르신까지 따라하며 시간 재는 2026 AI 교실"
    mascot_name: str = "알리"
    github_repo: str = "SYLforge/ai-easy-academy"
    docs_base_url: str = "https://github.com/SYLforge/ai-easy-academy/blob/main"
    pages_base_url: str = "https://sylforge.github.io/ai-easy-academy"
    practice_focus: str = "ChatGPT Plus ($20/월) + 무료 2026 AI 웹 툴"


class AudienceConfig(BaseModel):
    target: str = "초등학생(8~13세)과 디지털이 낯선 어르신(60~80세)"
    tone: str = "친절하고 다정한 초등학교 선생님 말투(해요체)"
    max_subtitle_chars_longform: int = 38
    max_subtitle_chars_shorts: int = 26


class GeminiConfig(BaseModel):
    text_model: str = "gemini-3.8-flash"
    image_model: str = "gemini-3.1-flash-image"
    tts_model: str = "gemini-3.8-flash-tts"
    tts_voice: str = "Kore"
    tts_style: str = (
        "warm, friendly, cheerful Korean elementary teacher speaking clearly at a gentle, "
        "unhurried pace for children and senior learners"
    )
    mascot_style_prompt: str = (
        "Warm storybook flat vector illustration style, featuring a friendly round pastel-blue "
        "AI helper robot named Alli wearing round gold glasses with a warm gentle smile, clean "
        "soft warm-cream background, crisp shapes, high visual clarity suitable for children "
        "and senior learners, strictly NO text, NO letters, NO numbers, NO watermarks anywhere "
        "inside the image"
    )


class CurriculumConfig(BaseModel):
    min_pending_lessons: int = 3
    expand_batch_size: int = 6


class VideoConfig(BaseModel):
    fps: int = 24
    longform_size: tuple[int, int] = (1920, 1080)
    shorts_size: tuple[int, int] = (1080, 1920)
    thumbnail_size: tuple[int, int] = (1280, 720)
    bgm_volume: float = 0.07
    beat_padding_sec: float = 0.35


class YouTubeConfig(BaseModel):
    default_privacy: str = "private"
    upload_mode: str = "auto"
    category_id: str = "27"
    default_language: str = "ko"
    made_for_kids: bool = False
    longform_playlist_title: str = "모두의 AI 교실 - 왕초보부터 따라하기"
    shorts_playlist_title: str = "1분 AI 꿀팁 쇼츠"
    schedule_hour_kst: int = 9


class AppConfig(BaseModel):
    root_dir: Path
    channel: ChannelConfig = Field(default_factory=ChannelConfig)
    audience: AudienceConfig = Field(default_factory=AudienceConfig)
    gemini: GeminiConfig = Field(default_factory=GeminiConfig)
    curriculum: CurriculumConfig = Field(default_factory=CurriculumConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    youtube: YouTubeConfig = Field(default_factory=YouTubeConfig)

    @property
    def config_path(self) -> Path:
        return self.root_dir / "config" / "channel.yaml"

    @property
    def roadmap_path(self) -> Path:
        return self.root_dir / "curriculum" / "roadmap.yaml"

    @property
    def prompts_dir(self) -> Path:
        return self.root_dir / "prompts"

    @property
    def assets_dir(self) -> Path:
        return self.root_dir / "assets"

    @property
    def build_dir(self) -> Path:
        return self.root_dir / "build"

    @property
    def output_dir(self) -> Path:
        return self.root_dir / "output"

    @property
    def docs_dir(self) -> Path:
        return self.root_dir / "docs"

    @property
    def site_dir(self) -> Path:
        return self.root_dir / "site"

    @property
    def secrets_dir(self) -> Path:
        return self.root_dir / "secrets"

    @property
    def readme_path(self) -> Path:
        return self.root_dir / "README.md"

    def resolve_korean_font(self) -> Path | None:
        fonts_dir = self.assets_dir / "fonts"
        if not fonts_dir.exists():
            return None
        for ext in ("*.ttf", "*.otf", "*.woff2"):
            matches = sorted(fonts_dir.glob(ext))
            if matches:
                return matches[0]
        return None


def find_project_root(start: Path | None = None) -> Path:
    """Walk upward from start (or cwd/module) to locate pyproject.toml or config/channel.yaml."""
    candidates = []
    if start is not None:
        candidates.append(start.resolve())
    candidates.append(Path.cwd().resolve())
    candidates.append(Path(__file__).resolve().parents[2])

    for base in candidates:
        for parent in [base, *base.parents]:
            if (parent / "config" / "channel.yaml").exists() or (parent / "pyproject.toml").exists():
                return parent
    return Path.cwd().resolve()


def load_config(root_dir: Path | None = None) -> AppConfig:
    """Load configuration from config/channel.yaml and .env environment variables."""
    root = (root_dir or find_project_root()).resolve()
    env_file = root / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=False)

    yaml_path = root / "config" / "channel.yaml"
    raw_data: dict = {}
    if yaml_path.exists():
        raw_data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}

    config = AppConfig(root_dir=root, **raw_data)
    env_privacy = os.getenv("YOUTUBE_PRIVACY_STATUS")
    if env_privacy:
        config.youtube.default_privacy = env_privacy.strip().lower()
    env_repo = os.getenv("GITHUB_REPO")
    if env_repo:
        config.channel.github_repo = env_repo.strip()
        config.channel.docs_base_url = f"https://github.com/{env_repo.strip()}/blob/main"
    return config


def load_prompt_sections(prompt_path: Path) -> tuple[str, str]:
    """Extract System Instruction and User Prompt Template from a transparent prompts/*.md file."""
    if not prompt_path.exists():
        return ("", "")
    text = prompt_path.read_text(encoding="utf-8")
    system_part = ""
    user_part = ""

    if "## System Instruction" in text:
        after_sys = text.split("## System Instruction", 1)[1]
        if "## User Prompt Template" in after_sys:
            system_part, after_user = after_sys.split("## User Prompt Template", 1)
            user_part = _extract_fenced_block(after_user)
        else:
            system_part = after_sys
    else:
        user_part = _extract_fenced_block(text) or text
    return (system_part.strip(), user_part.strip())


def _extract_fenced_block(markdown_chunk: str) -> str:
    lines = markdown_chunk.splitlines()
    in_fence = False
    collected: list[str] = []
    for line in lines:
        if line.strip().startswith("```"):
            if not in_fence:
                in_fence = True
                continue
            break
        if in_fence:
            collected.append(line)
    return "\n".join(collected).strip() if collected else markdown_chunk.strip()
