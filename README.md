# 🤖 모두의 AI 교실 (`SYLforge/ai-easy-academy`)

> **초등학생부터 어르신까지** — 링크 타고 들어가서 · 프롬프트 통째로 복붙하고 · 오른쪽 타이머로 시간까지 재며 따라 하는 **2026 완전자동화 AI 강의 유튜브 채널 & 무료 인터랙티브 웹 교실**

---

## 🌟 이 프로젝트의 4가지 핵심 특징

1. **누구나 5분 안에 따라 하는 2026 초간단 AI 레시피**
   - 비싼 ChatGPT Pro(\$100~\$500) 대신 **ChatGPT Plus (\$20/월) + 무료 2026 AI 툴**(NotebookLM, Gamma, Suno, Lovable, Sora/Veo/Kling, Genspark)을 기준으로 가르칩니다.
   - **코드깎는노인**의 '맥락(Why) 프롬프트', **조코딩**의 '바이브 코딩', **Jeff Su**의 '4칸 공식' 등 국내외 14개 핵심 채널 노하우를 초등학생·어르신 눈높이로 쉽게 변환했습니다.
2. **장애인·초등학생·어르신 모두를 위한 유니버설 접근성 (WCAG AAA)**
   - **🔊 한국어 음성 읽어주기(속도 조절)** + **🎯 한 단계씩 집중 보기 모드** + **4단계 글씨 확대** + **초고대비 모드** + **원터치 키보드 단축키**(`Space` 타이머, `R` 듣기, `N` 다음 단계, `C` 복사, `F` 집중 모드).
3. **100% 투명한 프롬프트 & 실시간 타이머 교실**
   - 모든 강의마다 **사이드바 체크리스트 + 실시간 스톱워치 + 통째로 복붙 프롬프트 + `.txt`/`.md` 다운로드** 웹페이지가 자동 생성되며, 파이프라인 프롬프트 전체도 [`prompts/`](prompts/)에 공개되어 있습니다.
4. **Google Cloud 없이도 가능한 완전 무인(Unattended) 자동화**
   - 윈도우에서 **[`시작하기.bat`](시작하기.bat)** 더블클릭(또는 `uv run academy setup-ui`)으로 키 입력 + [Make.com 설계도](assets/make_youtube_blueprint.json) 연결 + GitHub Secrets 동기화까지 한 번에 끝납니다.

---

## 🔗 바로가기

- 🌐 **인터랙티브 따라하기 웹 교실**: https://sylforge.github.io/ai-easy-academy/
- 🎓 **1강 따라하기 체험판(음성·집중모드·타이머)**: https://sylforge.github.io/ai-easy-academy/demo/
- 🛠️ **3분 셋업 가이드**: [`SETUP.md`](SETUP.md) | [웹 버전 열기](https://sylforge.github.io/ai-easy-academy/setup/)
- 🚀 **2026 AI 트렌드 & 14개 채널 벤치마크 리포트**: [`research/2026_ai_trends_and_channels.md`](research/2026_ai_trends_and_channels.md)
- 📋 **100% 투명 공개 프롬프트**: [`prompts/`](prompts/) (`ChatGPT Plus 웹 복붙용` 포함)

---

## ⚡ 빠른 명령어

```powershell
# 0. 가장 쉬운 방법: 브라우저 설정 도우미 열기 (윈도우에선 시작하기.bat 더블클릭)
uv run academy setup-ui

# 1. 터미널 1줄 대화형 셋업 & 환경 진단
uv run academy setup
uv run academy doctor

# 2. API 키 없이 1강 모의 영상 + 웹 교실 미리보기 생성
uv run academy run --lesson L001 --format both --no-upload --mock

# 3. ChatGPT Plus($20) 웹에서 만든 JSON 대본으로 영상 제작
uv run academy run --lesson L001 --from-script my_lesson.json --no-upload

# 4. 실전 생성 + 안전모드(private) 자동 YouTube 업로드 (Webhook 또는 OAuth)
uv run academy run --lesson L001 --format both --privacy private --upload
```

---

## 📚 전체 커리큘럼 & 공개 강의 목록 (자동 업데이트)

<!-- LESSONS_START -->
| 강의 | 트랙 | 제목 | 유튜브 | 따라하기 교실 | 상태 |
|---|---|---|---|---|---|
| L001 | 1단계 | ChatGPT Plus 첫 화면 3분 정복 & 버튼 위치 한눈에 | 준비 중 | [체험판](https://sylforge.github.io/ai-easy-academy/demo/) | pending |
| L002 | 1단계 | 코드깎는노인 비법! '왜(Why)'를 한 줄 넣는 질문 황금 공식 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L003 | 1단계 | ❌ 나쁜 질문 vs ✅ 좋은 질문: 10초 만에 답변 수준 10배 올리기 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L004 | 1단계 | 사진 1장만 찍어 올리면 약봉투·병원 안내문 10초 해설! | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L005 | 1단계 | 타자 치기 귀찮을 땐? AI랑 전화하듯 목소리로 대화하기 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L006 | 1단계 | AI가 가끔 뻔뻔하게 거짓말할 때! 3초 안전 확인 수칙 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L007 | 2단계 | ChatGPT Images로 우리 가족 동화 그림·생일 카드 30초 생성 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L008 | 2단계 | 긴 PDF·유튜브를 3분 영상 브리핑으로! NotebookLM Video Overview | 준비 중 | [실습 툴](https://notebooklm.google.com) | pending |
| L009 | 2단계 | 주제 1줄만 쓰면 발표 PPT 완성! Gamma 30초 슬라이드 만들기 | 준비 중 | [실습 툴](https://gamma.app) | pending |
| L010 | 2단계 | 내가 쓴 가사로 진짜 노래 만들기! Suno 1분 작사·작곡 | 준비 중 | [실습 툴](https://suno.com) | pending |
| L011 | 2단계 | 말 1줄로 영화 같은 짧은 영상! Sora·Veo·Kling 초간단 비교 | 준비 중 | [실습 툴](https://sora.com) | pending |
| L012 | 2단계 | 광고 없이 한 번에 깔끔한 조사! Genspark·Deep Research 활용 | 준비 중 | [실습 툴](https://www.genspark.ai) | pending |
| L013 | 3단계 | 코딩 몰라도 게임 완성! ChatGPT Canvas로 구구단·단어 퀴즈 만들기 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L014 | 3단계 | 말로 만드는 우리 가족 생일·여행 초대장 웹페이지 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L015 | 3단계 | Lovable·Bolt로 나만의 하루 할 일 & 약 복용 알림 웹앱 만들기 | 준비 중 | [실습 툴](https://lovable.dev) | pending |
| L016 | 3단계 | ChatGPT Projects로 가족 폴더 정리! 매번 설명 다시 안 하는 비법 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L017 | 3단계 | 내가 만든 맞춤 선생님! Custom GPT 3분 만에 조립하기 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L018 | 3단계 | 숙제 답 베끼기 NO! 힌트만 한 단계씩 주는 공부 선생님 설정법 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L019 | 4단계 | 냉장고 사진 찍으면 일주일 식단표·장보기 목록 10초 완성! | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L020 | 4단계 | 어렵고 어색한 문자·이메일·거절 답장 10초 만에 정중하게 쓰기 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L021 | 4단계 | 가계부·모임 회비 정산! 말만 하면 엑셀·체크리스트 표 자동 생성 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L022 | 4단계 | 매번 치기 귀찮을 땐? 나만의 '복붙 프롬프트 보물창고' 만들기 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
| L023 | 4단계 | 유튜브·뉴스·업무를 알아서 정리해 주는 자동화(n8n·GitHub) 맛보기 | 준비 중 | [실습 툴](https://github.com/SYLforge/ai-easy-academy) | pending |
| L024 | 4단계 | 총정리! AI와 함께 하루 1시간 아끼는 나만의 시간 절약 루틴 | 준비 중 | [실습 툴](https://chatgpt.com) | pending |
<!-- LESSONS_END -->
