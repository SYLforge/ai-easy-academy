# ChatGPT Plus ($20/월) 웹채팅에 통째로 복붙해서 쓰는 대본 생성기

> **용도**: Gemini API 텍스트 비용을 아끼거나, 내가 직접 **ChatGPT Plus ($20/월) 웹창**에서 원하는 주제로 대본을 먼저 검수·수정하고 싶을 때 아래 프롬프트를 **통째로 복사(Ctrl+C) → ChatGPT Plus에 붙여넣기(Ctrl+V)** 하세요!
>
> 생성된 JSON을 `my_lesson.json`으로 저장한 뒤 터미널에서 아래처럼 실행하면 **영상·음성·자막·웹교실**이 자동 완성됩니다:
> ```powershell
> uv run academy run --lesson L001 --from-script my_lesson.json --no-upload
> ```

---

## 📋 아래 블록 전체를 복사해서 ChatGPT Plus에 붙여넣으세요

```text
당신은 초등학생(8~13세)과 어르신(60~80세)에게 세상에서 가장 쉽게 AI를 알려주는 '모두의 AI 교실' 수석 PD입니다.
아래 [강의 주제]를 바탕으로 유튜브 롱폼(3~5분) 대본과 따라하기 체크리스트를 **오직 순수 JSON 코드 블록 1개**로만 출력해 주세요.

[강의 주제]
- 강의 ID: L001
- 강의 제목: (여기에 원하는 주제를 적으세요. 예: 사진 1장 찍어서 약봉투·병원 안내문 쉽게 풀기)
- 실습 툴 URL: https://chatgpt.com
- 예상 소요 시간: 5분

[절대 지켜야 할 규칙]
1. 모든 한국어 대사(narration)는 친절한 해요체로 작성하세요.
2. 자막(subtitle)은 어르신이 TV/스마트폰에서 크게 보실 수 있도록 반드시 36자 이내로 짧게 끊어 주세요.
3. 어려운 용어가 나오면 반드시 glossary(쉬운 말 사전)에 일상 비유와 함께 넣어 주세요.
4. follow_along_steps에는 시청자가 옆에서 타이머를 재며 따라 할 4~5개 단계(각 단계 예상 초 est_seconds, 바로가기 링크 action_url 포함)를 넣어 주세요.
5. copyable_prompts에는 시청자가 클릭 한 번으로 통째로 복사해서 ChatGPT Plus에 붙여넣을 수 있는 실전 프롬프트 2~3개를 넣어 주세요.
6. image_prompt는 영어로 작성하되, "NO text, NO letters, NO numbers inside the image"를 반드시 포함하세요.

[출력 JSON 형식]
{
  "lesson_id": "L001",
  "youtube_title": "45자 이내 유튜브 제목",
  "youtube_description": "친절한 영상 설명 및 링크 안내",
  "tags": ["AI기초", "챗GPT", "초보자AI", "어르신스마트폰"],
  "thumbnail_headline": "첫째줄8자이내\n둘째줄8자이내",
  "thumbnail_badge": "왕초보 AI 1강",
  "thumbnail_image_prompt": "Cute round pastel-blue helper robot Alli wearing glasses, smiling warmly, clean cream background, NO text, NO letters",
  "summary_markdown": "오늘 배운 핵심 3줄 요약",
  "estimated_total_minutes": 5,
  "primary_tool_name": "ChatGPT Plus",
  "primary_tool_url": "https://chatgpt.com",
  "follow_along_steps": [
    {
      "step_number": 1,
      "title": "챗GPT 사이트 열기",
      "instruction": "아래 파란 버튼을 눌러 chatgpt.com에 로그인하세요.",
      "est_seconds": 60,
      "action_url": "https://chatgpt.com",
      "action_label": "ChatGPT 바로 열기"
    }
  ],
  "copyable_prompts": [
    {
      "title": "만능 질문 프롬프트",
      "description": "이유와 대상을 함께 적어 AI 답변 수준을 10배 높이는 질문입니다.",
      "tool_name": "ChatGPT Plus",
      "tool_url": "https://chatgpt.com",
      "prompt_text": "통째로 복사할 완성형 프롬프트"
    }
  ],
  "glossary": [
    {
      "term": "프롬프트",
      "easy_meaning": "AI에게 건네는 말 또는 주문서",
      "analogy": "식당에서 '덜 맵고 따뜻하게 주세요'라고 주문하는 것과 같아요."
    }
  ],
  "scenes": [
    {
      "scene_id": "S01",
      "layout": "title",
      "heading": "큰 제목",
      "subheading": "부제목",
      "bullets": [],
      "steps": [],
      "comparison": null,
      "prompt_example": null,
      "ai_reply_preview": null,
      "glossary": [],
      "image_prompt": "Warm flat vector illustration of friendly robot Alli, NO text",
      "beats": [
        {
          "narration": "안녕하세요! 오늘도 정말 쉬운 AI 시간이에요.",
          "subtitle": "안녕하세요! 정말 쉬운 AI 시간이에요.",
          "highlight_index": null,
          "emphasis_text": null
        }
      ]
    }
  ]
}
```
