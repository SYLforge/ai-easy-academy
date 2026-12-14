# 🛠️ 3분 만에 끝내는 완전자동화 시작 가이드 (`SETUP.md`)

> 🌐 **웹 버전(음성 안내 + 타이머 + 체크리스트 포함)**: https://sylforge.github.io/ai-easy-academy/setup/

이제 복잡한 메모장 `.env` 편집이나 어려운 Google Cloud 개발자 콘솔 없이, **내 PC 폴더의 `시작하기.bat` 파일만 더블클릭**하면 누구나 버튼만 눌러 3~5분 만에 완전자동화를 켤 수 있습니다!

---

## ⭐ 가장 쉬운 방법: `시작하기.bat` 더블클릭 (권장 · 약 5분)

1. `d:\ai_learn\시작하기.bat` 파일을 더블클릭합니다. (터미널에선 `uv run academy setup-ui`)
   - 큰 버튼, **🔊 음성 안내 듣기**, **🌓 초고대비**, **가+ 글씨 확대**가 지원되는 쉬운 브라우저 설정 도우미가 자동으로 열립니다.
2. **1단계 — Gemini API 키 연결 (30초)**:
   - 설정 도우미의 파란 버튼([Gemini 키 발급 사이트 열기](https://aistudio.google.com/apikey)) 클릭 → `API 키 만들기` → 복사한 키를 입력 칸에 붙여넣고 **`[✅ 저장하고 연결 테스트하기]`** 클릭!
3. **2단계 — YouTube 완전자동 업로드 연결 (3분 · Google Cloud 불필요)**:
   - 설정 도우미에서 **`[⬇ 설계도 파일 받기 (blueprint.json)]`** 클릭 (`assets/make_youtube_blueprint.json`).
   - [Make.com 무료 가입/로그인](https://www.make.com/en/register) → 새 시나리오 → 아래 점 3개(`More`) → **`Import Blueprint`**로 방금 받은 파일 선택.
   - 3번째 **`YouTube`** 아이콘을 눌러 **구글 계정 로그인 1번만 허용** → 1번째 **`Webhook`** 아이콘을 눌러 주소(`https://hook...`) 복사 → 설정 도우미에 붙여넣고 **`[✅ Webhook 저장하기]`** 클릭!
4. **3단계 — GitHub 완전자동화 켜기 (30초)**:
   - 설정 도우미의 **`[🚀 GitHub Secrets에 자동 등록하기]`** 버튼 클릭!
   - GitHub Pages가 켜져 있지 않다면 [Pages 설정](https://github.com/SYLforge/ai-easy-academy/settings/pages)에서 Source를 **`GitHub Actions`**로 선택합니다.
5. **실행 확인**:
   - 설정 도우미의 **`[🎬 1강 모의 테스트 실행]`**을 눌러 보거나, [GitHub Actions](https://github.com/SYLforge/ai-easy-academy/actions)에서 `Publish AI Academy Lesson` → `Run workflow`를 누르면 매주 화·목·토 오전 9시(KST)마다 100% 무인 자동 실행됩니다!

---

## 💬 터미널 대화형 1줄 마법사 (`academy setup`)

브라우저 대신 터미널에서 바로 입력하고 싶을 땐 아래 1줄만 실행하세요:
```powershell
uv run academy setup
```

---

## ⚙️ (고급) Google Cloud OAuth로 직접 연동하고 싶을 때

Make.com 대신 본인 Google Cloud 프로젝트의 YouTube Data API v3로 직접 자막·썸네일·재생목록까지 올리고 싶다면:
1. [Google Cloud Project Create](https://console.cloud.google.com/projectcreate) → [YouTube Data API v3 사용](https://console.cloud.google.com/apis/library/youtube.googleapis.com)
2. [OAuth 동의 화면](https://console.cloud.google.com/apis/credentials/consent) → 외부(External) + **`앱 게시(Publish App)`** *(7일 토큰 만료 방지 필수!)*
3. [사용자 인증 정보](https://console.cloud.google.com/apis/credentials) → 데스크톱 앱 OAuth JSON 다운로드
4. `시작하기.bat`의 **`[⚙️ 고급: Google Cloud OAuth 직접 연동]`** 탭에서 내려받은 JSON 파일을 선택하고 로그인하면 자동으로 `secrets/youtube_token.json` 저장 + GitHub Secrets 동기화까지 지원됩니다.
