"""Official Google Gemini Interactions API wrapper + offline MockGeminiClient."""

from __future__ import annotations

import base64
import io
import math
import os
import re
import struct
import time
import wave
from typing import Protocol, TypeVar

from google import genai
from PIL import Image, ImageDraw
from pydantic import BaseModel

from ai_academy.config import AppConfig
from ai_academy.models import (
    Beat,
    CopyablePrompt,
    FollowAlongStep,
    GeneratedLessonIdea,
    GeneratedTrackPlan,
    GlossaryTerm,
    LessonScript,
    PromptComparison,
    Scene,
    ShortsScript,
)

T = TypeVar("T", bound=BaseModel)


class AIClientProtocol(Protocol):
    def generate_json(
        self,
        prompt: str,
        schema_model: type[T],
        system_instruction: str = "",
    ) -> T: ...

    def generate_image(self, prompt: str, aspect_ratio: str = "16:9") -> bytes: ...

    def generate_tts(self, text: str, style: str = "", voice: str | None = None) -> bytes: ...


class GeminiClient:
    """Production client using official google-genai Interactions API."""

    def __init__(self, config: AppConfig, api_key: str | None = None) -> None:
        self.config = config
        key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError(
                "GEMINI_API_KEY가 설정되어 있지 않습니다. `.env` 파일이나 환경변수에 키를 입력하거나 `--mock` 모드를 사용하세요."
            )
        self.client = genai.Client(api_key=key)
        self.tts_client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})

    def _with_retry(self, fn):
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                return fn()
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if attempt < 2:
                    time.sleep(2**attempt)
        assert last_err is not None
        raise last_err

    def generate_json(
        self,
        prompt: str,
        schema_model: type[T],
        system_instruction: str = "",
    ) -> T:
        def _call():
            kwargs: dict = {
                "model": self.config.gemini.text_model,
                "input": prompt,
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema_model.model_json_schema(),
                },
            }
            if system_instruction:
                kwargs["system_instruction"] = system_instruction
            interaction = self.client.interactions.create(**kwargs)
            if not interaction.output_text:
                raise RuntimeError("Gemini returned empty output_text for structured JSON.")
            return schema_model.model_validate_json(interaction.output_text)

        return self._with_retry(_call)

    def generate_image(self, prompt: str, aspect_ratio: str = "16:9") -> bytes:
        def _call():
            interaction = self.client.interactions.create(
                model=self.config.gemini.image_model,
                input=prompt,
                response_format={
                    "type": "image",
                    "aspect_ratio": aspect_ratio,
                    "image_size": "1K",
                },
            )
            if not interaction.output_image or not interaction.output_image.data:
                raise RuntimeError("Gemini returned empty output_image.")
            return base64.b64decode(interaction.output_image.data)

        return self._with_retry(_call)

    def generate_tts(self, text: str, style: str = "", voice: str | None = None) -> bytes:
        tts_style = style or self.config.gemini.tts_style
        tts_voice = voice or self.config.gemini.tts_voice

        def _call():
            interaction = self.tts_client.interactions.create(
                model=self.config.gemini.tts_model,
                input=[
                    {
                        "type": "user_input",
                        "content": [
                            {
                                "type": "text",
                                "text": text,
                                "annotations": [
                                    {
                                        "type": "speech_metadata",
                                        "style": tts_style,
                                    }
                                ],
                            }
                        ],
                    }
                ],
                response_format={"type": "audio"},
                generation_config={
                    "speech_config": [
                        {"voice": tts_voice},
                    ]
                },
            )
            if not interaction.output_audio or not interaction.output_audio.data:
                raise RuntimeError("Gemini TTS returned empty output_audio.")
            return base64.b64decode(interaction.output_audio.data)

        return self._with_retry(_call)


class MockGeminiClient:
    """Zero-API-cost offline client for testing, local preview, and CI verification."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def generate_json(
        self,
        prompt: str,
        schema_model: type[T],
        system_instruction: str = "",
    ) -> T:
        if schema_model is GeneratedTrackPlan:
            return self._mock_track_plan()  # type: ignore[return-value]

        m = re.search(r"강의 ID:\s*(L\d+)", prompt)
        lesson_id = m.group(1) if m else "L001"
        m_title = re.search(r"강의 제목:\s*(.+)", prompt)
        lesson_title = m_title.group(1).strip() if m_title else "ChatGPT Plus 첫 화면 3분 정복"
        m_url = re.search(r"URL:\s*(https?://\S+)", prompt)
        tool_url = m_url.group(1).strip() if m_url else "https://chatgpt.com"

        if schema_model is LessonScript:
            return self._mock_longform(lesson_id, lesson_title, tool_url)  # type: ignore[return-value]
        if schema_model is ShortsScript:
            return self._mock_shorts(lesson_id, lesson_title, tool_url)  # type: ignore[return-value]
        raise ValueError(f"Unsupported mock schema: {schema_model}")

    def generate_image(self, prompt: str, aspect_ratio: str = "16:9") -> bytes:
        size_map = {
            "16:9": (1024, 576),
            "9:16": (576, 1024),
            "1:1": (768, 768),
            "4:3": (896, 672),
        }
        w, h = size_map.get(aspect_ratio, (1024, 576))
        img = Image.new("RGB", (w, h), "#F5F7FF")
        draw = ImageDraw.Draw(img)

        # Soft decorative gradient circles
        draw.ellipse([-w // 6, -h // 6, w // 2, h // 2], fill="#DBEAFE")
        draw.ellipse([w // 2, h // 2, w + w // 5, h + h // 5], fill="#FEF3C7")

        # Draw friendly mascot robot "Alli" in the center
        cx, cy = w // 2, h // 2
        r = min(w, h) // 4

        # Antenna
        draw.line([(cx, cy - r - r // 3), (cx, cy - r)], fill="#2563EB", width=max(6, r // 14))
        draw.ellipse(
            [cx - r // 8, cy - r - r // 2, cx + r // 8, cy - r - r // 4],
            fill="#F59E0B",
            outline="#1E3A8A",
            width=4,
        )

        # Head
        draw.rounded_rectangle(
            [cx - r, cy - int(r * 0.9), cx + r, cy + int(r * 0.85)],
            radius=r // 2,
            fill="#93C5FD",
            outline="#1E40AF",
            width=max(6, r // 18),
        )
        # Screen face
        draw.rounded_rectangle(
            [cx - int(r * 0.78), cy - int(r * 0.62), cx + int(r * 0.78), cy + int(r * 0.55)],
            radius=r // 3,
            fill="#EFF6FF",
            outline="#3B82F6",
            width=4,
        )
        # Cute round glasses + eyes
        eye_r = max(12, r // 5)
        eye_y = cy - r // 8
        for dx in (-int(r * 0.34), int(r * 0.34)):
            draw.ellipse(
                [cx + dx - eye_r, eye_y - eye_r, cx + dx + eye_r, eye_y + eye_r],
                fill="#FFFFFF",
                outline="#D97706",
                width=max(4, r // 22),
            )
            pupil = eye_r // 2
            draw.ellipse(
                [cx + dx - pupil, eye_y - pupil, cx + dx + pupil, eye_y + pupil],
                fill="#1E293B",
            )
        # Bridge of glasses
        draw.line(
            [(cx - int(r * 0.34) + eye_r, eye_y), (cx + int(r * 0.34) - eye_r, eye_y)],
            fill="#D97706",
            width=max(4, r // 24),
        )
        # Smile
        draw.arc(
            [cx - r // 4, cy + r // 10, cx + r // 4, cy + int(r * 0.42)],
            start=15,
            end=165,
            fill="#1E3A8A",
            width=max(5, r // 20),
        )
        # Warm rosy cheeks
        cheek_r = max(8, r // 9)
        for dx in (-int(r * 0.48), int(r * 0.48)):
            draw.ellipse(
                [cx + dx - cheek_r, cy + r // 8 - cheek_r, cx + dx + cheek_r, cy + r // 8 + cheek_r],
                fill="#FDA4AF",
            )

        # Tiny sparkle accents
        for sx, sy, sr in [(cx - r - r // 3, cy - r // 2, r // 10), (cx + r + r // 3, cy + r // 3, r // 12)]:
            draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill="#34D399")

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def generate_tts(self, text: str, style: str = "", voice: str | None = None) -> bytes:
        sample_rate = 24000
        # Scale duration realistically to Korean char count (fast enough for CI, long enough to verify)
        duration_sec = min(4.2, max(1.6, len(text) * 0.085))
        n_frames = int(sample_rate * duration_sec)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            freq = 392.0 if len(text) % 2 == 0 else 440.0
            for i in range(n_frames):
                t = i / sample_rate
                env = math.sin(math.pi * min(1.0, t / 0.15)) * math.exp(-2.8 * t)
                val = int(1800 * env * math.sin(2 * math.pi * freq * t))
                frames += struct.pack("<h", max(-32767, min(32767, val)))
            wf.writeframes(bytes(frames))
        return buf.getvalue()

    def _mock_track_plan(self) -> GeneratedTrackPlan:
        return GeneratedTrackPlan(
            track_title="가족과 함께 쓰는 AI 생활 심화 교실",
            track_description="어르신 건강·여행·취미와 초등학생 창의 학습을 돕는 실전 자동화 레시피",
            lessons=[
                GeneratedLessonIdea(
                    title=f"심화 AI 실전 활용 {i} — 5분 복붙 비법",
                    target_skill="ChatGPT Plus와 무료 웹 툴로 일상 문제 해결하기",
                    everyday_example="가족 나들이 코스표와 준비물 표 만들기",
                    tool_url="https://chatgpt.com",
                    estimated_minutes=5,
                    inspired_by="코드깎는노인 & Jeff Su",
                    difficulty="기초",
                )
                for i in range(1, self.config.curriculum.expand_batch_size + 1)
            ],
        )

    def _mock_longform(self, lesson_id: str, title: str, tool_url: str) -> LessonScript:
        classroom_url = f"{self.config.channel.pages_base_url}/lessons/{lesson_id}/"
        prompt_main = (
            "너는 초등학생과 어르신을 친절하게 돕는 생활 비서야.\n"
            "아래 질문을 1) 한 줄 핵심 요약 2) 3단계 쉬운 설명 3) 주의할 점 1가지 순서로 큰 글씨 보기 좋게 정리해 줘.\n"
            "어려운 영어 단어는 쓰지 말고, 다정한 해요체로 답해 줘.\n\n"
            "질문: [여기에 궁금한 내용을 적으세요]"
        )
        prompt_evening = (
            "오늘 집에 달걀 3개, 두부 반 모, 대파가 있어.\n"
            "이유: 7살 아이와 70세 할머니가 함께 먹을 자극적이지 않은 따뜻한 저녁 메뉴 2가지를 추천해 줘.\n"
            "조리 시간 15분 이내로, 재료 손질부터 순서대로 알려 줘."
        )
        return LessonScript(
            lesson_id=lesson_id,
            youtube_title=f"[왕초보 AI {lesson_id}] {title[:32]}",
            youtube_description=(
                f"초등학생부터 어르신까지 5분 만에 따라 하는 '{title}' 강의입니다!\n\n"
                f"🌐 따라하기 웹 교실 (체크리스트 + 스톱워치 + 프롬프트 원클릭 복사):\n{classroom_url}\n"
                f"🔗 오늘 바로 실습할 AI 사이트:\n{tool_url}\n\n"
                "#모두의AI교실 #ChatGPTPlus #초보자AI #어르신AI #바이브코딩"
            ),
            tags=["모두의AI교실", "챗GPT사용법", "ChatGPTPlus", "초등학생AI", "어르신AI", "프롬프트복붙"],
            thumbnail_headline="화면 버튼 3개만\n알면 AI 완전정복!",
            thumbnail_badge=f"왕초보 AI {lesson_id}",
            thumbnail_image_prompt="Cute round pastel blue helper robot Alli pointing warmly toward a glowing tablet, clean cream background, NO text",
            summary_markdown=(
                "1. **챗GPT 플러스($20/월)**만 있어도 최고 성능 모델·그림·음성 기능을 모두 쓸 수 있어요.\n"
                "2. 화면에서 **입력창 · 더하기(+) 버튼 · 마이크 버튼** 3가지만 알면 끝입니다.\n"
                "3. 코드깎는노인 비법처럼 **'누가 왜 쓸지(맥락)'**를 한 줄 덧붙이면 답변이 10배 친절해져요!"
            ),
            estimated_total_minutes=5,
            primary_tool_name="ChatGPT Plus",
            primary_tool_url=tool_url,
            follow_along_steps=[
                FollowAlongStep(
                    step_number=1,
                    title="ChatGPT 사이트 열고 로그인하기",
                    instruction="아래 파란 버튼을 눌러 chatgpt.com에 들어간 뒤, 구글/이메일 계정으로 로그인하세요.",
                    est_seconds=60,
                    action_url=tool_url,
                    action_label="🌐 ChatGPT 바로 열기",
                ),
                FollowAlongStep(
                    step_number=2,
                    title="화면 아래 3개 버튼 위치 눈으로 확인하기",
                    instruction="글 쓰는 네모 칸, 왼쪽의 사진 올리는 '+' 버튼, 오른쪽의 말로 묻는 마이크 버튼을 찾으세요.",
                    est_seconds=60,
                ),
                FollowAlongStep(
                    step_number=3,
                    title="복붙 프롬프트 통째로 복사해 붙여넣기",
                    instruction="왼쪽 화면의 '프롬프트 통째로 복사하기' 버튼을 누른 뒤, ChatGPT 입력창에 붙여넣기(Ctrl+V)하세요.",
                    est_seconds=90,
                ),
                FollowAlongStep(
                    step_number=4,
                    title="내 생활 질문 1가지 넣어 엔터 누르고 시간 확인하기",
                    instruction="[괄호] 부분만 오늘 저녁 메뉴나 궁금한 점으로 바꿔 전송한 뒤, 오른쪽 체크박스를 눌러 완료 시간을 기록하세요!",
                    est_seconds=90,
                ),
            ],
            copyable_prompts=[
                CopyablePrompt(
                    title="1번 만능 질문 공식 (어디에나 그대로 복붙)",
                    description="초등학생과 어르신 눈높이에 맞춰 무조건 쉽게 답하게 만드는 기본 틀입니다.",
                    tool_name="ChatGPT Plus",
                    tool_url=tool_url,
                    prompt_text=prompt_main,
                ),
                CopyablePrompt(
                    title="2번 오늘 저녁 메뉴 추천 (이유+대상 포함 예시)",
                    description="'왜, 누가 먹는지'를 함께 적어 AI가 딱 맞는 답을 주도록 만든 생활 프롬프트입니다.",
                    tool_name="ChatGPT Plus",
                    tool_url=tool_url,
                    prompt_text=prompt_evening,
                ),
            ],
            glossary=[
                GlossaryTerm(
                    term="프롬프트 (Prompt)",
                    easy_meaning="AI에게 건네는 질문이나 부탁 문장",
                    analogy="식당에서 '맵지 않고 따뜻하게 주세요'라고 주문하는 말과 같아요.",
                ),
                GlossaryTerm(
                    term="맥락 (Context)",
                    easy_meaning="'누가, 왜 필요한지' 함께 알려주는 배경 설명",
                    analogy="병원에서 '어제부터 목이 따가워요'라고 이유를 말해야 정확한 약을 받는 것과 같아요.",
                ),
            ],
            scenes=[
                Scene(
                    scene_id="S01",
                    layout="title",
                    heading=title,
                    subheading="초등학생도 어르신도 오늘 5분이면 충분해요!",
                    image_prompt="Friendly round pastel blue robot Alli waving warmly beside a bright desk, NO text",
                    beats=[
                        Beat(
                            narration="안녕하세요! 모두의 AI 교실 선생님 알리예요. 오늘 첫 시간은 정말 쉬워요!",
                            subtitle="안녕하세요! 모두의 AI 교실 알리예요.",
                        ),
                        Beat(
                            narration="비싼 Pro 요금제 필요 없이, 누구나 버튼 3개만 알면 바로 AI 박사가 될 수 있어요.",
                            subtitle="버튼 3개만 알면 바로 AI 박사가 돼요!",
                        ),
                    ],
                ),
                Scene(
                    scene_id="S02",
                    layout="concept",
                    heading="오늘 딱 2가지만 기억하세요",
                    bullets=[
                        "ChatGPT Plus($20) 하나로 글·그림·목소리까지 전부 가능!",
                        "화면의 [입력창] · [더하기 +] · [마이크] 버튼 3개가 전부예요.",
                    ],
                    glossary=[
                        GlossaryTerm(
                            term="프롬프트",
                            easy_meaning="AI에게 보내는 친절한 주문서",
                            analogy="식당 주문서처럼 자세히 적을수록 맛있게 나와요.",
                        ),
                        GlossaryTerm(
                            term="맥락(왜)",
                            easy_meaning="누가, 왜 쓰는지 한 줄 덧붙이기",
                            analogy="코드깎는노인 채널의 핵심 비법을 쉽게 바꾼 공식이에요.",
                        ),
                    ],
                    image_prompt="Cute robot Alli holding two glowing pastel stars happily, NO text",
                    beats=[
                        Beat(
                            narration="어려운 영어 버튼은 다 잊으셔도 돼요. 오늘은 프롬프트와 맥락 두 가지만 기억해요.",
                            subtitle="오늘은 '프롬프트'와 '맥락' 2가지만 기억해요.",
                        ),
                        Beat(
                            narration="프롬프트는 AI에게 건네는 주문서이고, 맥락은 누가 왜 쓰는지 한 줄 덧붙이는 거예요.",
                            subtitle="프롬프트는 주문서, 맥락은 '누가 왜' 설명이에요.",
                        ),
                    ],
                ),
                Scene(
                    scene_id="S03",
                    layout="steps",
                    heading="차근차근 3단계로 화면 정복하기",
                    steps=[
                        "1단계: chatgpt.com 들어가서 가운데 하얀 네모 칸 찾기",
                        "2단계: 왼쪽 '+' 버튼은 사진·종이 문서 올리는 버튼",
                        "3단계: 오른쪽 마이크·음성 버튼은 말로 물어보는 버튼",
                    ],
                    image_prompt="Cute robot Alli pointing cleanly at three simple rounded floating cards, NO text",
                    beats=[
                        Beat(
                            narration="첫째, 화면 가운데 하얀 네모 칸에 하고 싶은 말을 적고 엔터를 누르세요.",
                            subtitle="1단계: 가운데 하얀 칸에 말을 적어요.",
                            highlight_index=0,
                        ),
                        Beat(
                            narration="둘째, 왼쪽 더하기 버튼을 누르면 약봉투나 숙제 사진을 바로 올릴 수 있어요.",
                            subtitle="2단계: '+' 버튼으로 사진·문서를 올려요.",
                            highlight_index=1,
                        ),
                        Beat(
                            narration="셋째, 타자가 불편할 땐 오른쪽 마이크 버튼을 눌러 편하게 말로 물어보세요.",
                            subtitle="3단계: 마이크 버튼으로 말로 대화해요.",
                            highlight_index=2,
                        ),
                    ],
                ),
                Scene(
                    scene_id="S04",
                    layout="comparison",
                    heading="질문 한 줄 차이로 결과가 달라져요",
                    comparison=PromptComparison(
                        bad_prompt="저녁 메뉴 추천해줘",
                        bad_result_note="너무 매운 음식이나 재료 없는 복잡한 요리만 나와서 못 써요.",
                        good_prompt="달걀 3개와 두부가 있어. 아이와 할머니가 함께 먹을 덜 맵고 부드러운 메뉴 2개 알려줘!",
                        good_result_note="집에 있는 재료와 먹는 사람에 딱 맞춘 15분 레시피가 바로 나와요!",
                    ),
                    image_prompt="Cute robot Alli comparing a small grey cloud and a bright golden lightbulb, NO text",
                    beats=[
                        Beat(
                            narration="그냥 저녁 메뉴 추천해 줘라고 물으면, 집에 없는 재료나 매운 음식만 알려줘요.",
                            subtitle="❌ 그냥 '메뉴 추천해줘'는 딱 맞지 않아요.",
                            highlight_index=0,
                        ),
                        Beat(
                            narration="대신 누가 왜 먹는지 맥락을 넣으면, 우리 집에 꼭 맞는 부드러운 메뉴가 뚝딱 나와요!",
                            subtitle="✅ '누가 왜 먹는지' 적으면 딱 맞게 답해요!",
                            highlight_index=1,
                        ),
                    ],
                ),
                Scene(
                    scene_id="S05",
                    layout="prompt_box",
                    heading="생각 안 날 땐 이 문장 통째로 복사하세요!",
                    prompt_example=prompt_main,
                    image_prompt="Cute robot Alli smiling next to a glowing magical clipboard, NO text",
                    beats=[
                        Beat(
                            narration="직접 쓰기 어려우시면 영상 아래 웹 교실에서 '통째로 복사하기' 버튼을 눌러 보세요.",
                            subtitle="웹 교실에서 '통째로 복사하기'만 누르세요!",
                        ),
                        Beat(
                            narration="마지막 괄호 안에만 궁금한 내용을 넣으면 언제든 친절한 선생님이 답해 줍니다.",
                            subtitle="괄호 안에 궁금한 것만 넣으면 끝이에요!",
                        ),
                    ],
                ),
                Scene(
                    scene_id="S06",
                    layout="chatgpt_demo",
                    heading="실제 ChatGPT Plus 화면 미리보기",
                    prompt_example=prompt_evening,
                    ai_reply_preview=(
                        "네! 아이와 할머니 모두 편하게 드실 수 있는 15분 메뉴 2가지예요 😊\n"
                        "1️⃣ 부드러운 달걀두부찜 (10분) — 두부를 으깨 달걀과 찌면 소화가 아주 잘 돼요.\n"
                        "2️⃣ 대파 달걀국 (12분) — 자극 없이 속이 따뜻해지는 맑은 국이에요."
                    ),
                    image_prompt="Cute robot Alli cheering beside a floating warm chat window, NO text",
                    beats=[
                        Beat(
                            narration="실제로 붙여넣어 보면, 10분 만에 만드는 달걀두부찜과 대파 달걀국을 순서대로 알려줘요.",
                            subtitle="실제로 붙이면 15분 맞춤 레시피가 뚝딱 나와요!",
                        ),
                    ],
                ),
                Scene(
                    scene_id="S07",
                    layout="homework",
                    heading="🌟 오늘의 1분 숙제 (타이머 켜고 도전!)",
                    steps=[
                        "1. 설명란 '따라하기 교실' 링크 눌러 오른쪽 타이머 시작하기",
                        "2. 프롬프트 복사 버튼 누르고 ChatGPT에 오늘 저녁 메뉴 물어보기",
                        "3. 완료 체크하고 내가 총 몇 분 걸렸는지 기록해 보기!",
                    ],
                    image_prompt="Cute robot Alli holding a friendly golden stopwatch trophy, NO text",
                    beats=[
                        Beat(
                            narration="영상 아래 링크에 들어가면 오른쪽에 체크리스트와 시간 측정 타이머가 준비되어 있어요.",
                            subtitle="설명란 링크에 체크리스트·타이머가 있어요!",
                        ),
                        Beat(
                            narration="지금 바로 직접 따라 해 보시고, 몇 분 만에 성공했는지 댓글로 자랑해 주세요!",
                            subtitle="몇 분 만에 성공했는지 댓글로 알려주세요!",
                        ),
                    ],
                ),
                Scene(
                    scene_id="S08",
                    layout="outro",
                    heading="수고하셨어요! 다음 2강에서 또 만나요",
                    subheading="링크 하나로 프롬프트 복사 + 다운로드 + 시간 측정까지!",
                    bullets=[
                        "고정 댓글 · 설명란에서 오늘 프롬프트.txt 바로 다운로드",
                        "구독과 좋아요 누르시면 다음 쉬운 AI 강의도 자동 알림!",
                    ],
                    image_prompt="Cute robot Alli waving goodbye warmly under soft confetti stars, NO text",
                    beats=[
                        Beat(
                            narration="오늘도 정말 잘 하셨어요! 다음 시간엔 코드깎는노인의 비밀 질문 공식을 배워볼게요. 안녕!",
                            subtitle="오늘도 최고예요! 다음 2강에서 또 만나요!",
                        ),
                    ],
                ),
            ],
        )

    def _mock_shorts(self, lesson_id: str, title: str, tool_url: str) -> ShortsScript:
        return ShortsScript(
            lesson_id=lesson_id,
            youtube_title="AI한테 아직도 이렇게 물어보세요? 버튼 3개면 끝! #Shorts",
            youtube_description=(
                f"초등학생·어르신도 3분 만에 따라 하는 AI 첫걸음!\n"
                f"📋 통째로 복붙 프롬프트 + 스톱워치 교실:\n{self.config.channel.pages_base_url}/lessons/{lesson_id}/\n"
                "#Shorts #챗GPT #AI기초 #모두의AI교실"
            ),
            tags=["Shorts", "챗GPT", "AI기초", "모두의AI교실"],
            hook_headline="버튼 3개만 알면\n오늘부터 AI 박사!",
            scenes=[
                Scene(
                    scene_id="SH01",
                    layout="title",
                    heading="AI, 어려워 보인다고요?",
                    subheading="딱 3개 버튼만 누르면 됩니다!",
                    image_prompt="Cute robot Alli waving excitedly holding a glowing button, NO text",
                    beats=[
                        Beat(
                            narration="아직도 AI 화면이 복잡해서 꺼버리셨나요? 딱 3개 버튼만 알면 끝이에요!",
                            subtitle="딱 3개 버튼만 알면 끝!",
                        )
                    ],
                ),
                Scene(
                    scene_id="SH02",
                    layout="comparison",
                    heading="질문 1줄이 10배 차이를 만들어요",
                    comparison=PromptComparison(
                        bad_prompt="저녁 메뉴 추천해줘",
                        bad_result_note="못 먹는 재료·매운 음식만 잔뜩!",
                        good_prompt="두부랑 달걀로 아이와 할머니가 먹을 15분 메뉴 알려줘!",
                        good_result_note="딱 맞춘 초간단 레시피 완성!",
                    ),
                    image_prompt="Cute robot Alli comparing bad and good idea cards, NO text",
                    beats=[
                        Beat(
                            narration="그냥 메뉴 추천해줘 대신, 누가 왜 먹는지 한 줄만 더 적어 보세요.",
                            subtitle="누가 왜 쓰는지 1줄만 추가!",
                            highlight_index=1,
                        )
                    ],
                ),
                Scene(
                    scene_id="SH03",
                    layout="steps",
                    heading="오늘 핵심 3단계",
                    steps=[
                        "1. 하얀 칸에 말 쓰기",
                        "2. '+' 버튼으로 사진 올리기",
                        "3. 마이크 눌러 말로 묻기",
                    ],
                    image_prompt="Cute robot Alli pointing to three colorful floating circles, NO text",
                    beats=[
                        Beat(
                            narration="하얀 칸에 적기, 더하기로 사진 올리기, 마이크 눌러 말하기. 이 3개면 충분해요!",
                            subtitle="적기 · '+'사진 · 마이크 3개!",
                            highlight_index=0,
                        )
                    ],
                ),
                Scene(
                    scene_id="SH04",
                    layout="prompt_box",
                    heading="이 문장 통째로 복사하세요!",
                    prompt_example="초등학생도 이해할 수 있게 1) 한줄요약 2) 3단계 설명으로 쉽게 알려줘!",
                    image_prompt="Cute robot Alli holding a glowing clipboard, NO text",
                    beats=[
                        Beat(
                            narration="설명란 링크 누르면 이 문장을 버튼 한 번으로 통째로 복사할 수 있어요!",
                            subtitle="설명란에서 원클릭 복붙!",
                        )
                    ],
                ),
                Scene(
                    scene_id="SH05",
                    layout="outro",
                    heading="3분 따라하기 웹 교실 무료!",
                    subheading="타이머 켜고 지금 바로 도전해 보세요!",
                    image_prompt="Cute robot Alli cheering with a stopwatch, NO text",
                    beats=[
                        Beat(
                            narration="지금 링크 눌러 스톱워치 켜고 3분 만에 성공해 보세요!",
                            subtitle="링크 누르고 3분 도전!",
                        )
                    ],
                ),
            ],
        )


def build_ai_client(config: AppConfig, mock: bool = False) -> AIClientProtocol:
    """Create either MockGeminiClient or live GeminiClient."""
    if mock:
        return MockGeminiClient(config)
    return GeminiClient(config)
