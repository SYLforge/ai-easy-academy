# 🛠️ 하루 만에 끝내는 유튜브 완전자동화 1일 셋업 가이드 (`SETUP.md`)

> 🌐 **웹 버전(사이드바 체크리스트 + 실시간 타이머 포함)**: https://sylforge.github.io/ai-easy-academy/setup/

총 예상 시간 **약 65분**이면 GitHub, GitHub Pages, Google Gemini API, YouTube 채널 연동, 무인 자동 발행까지 모두 완료됩니다.

---

## Phase 1. GitHub 워크플로우 권한 추가 & GitHub Pages 켜기 (약 5분)

1. 로컬 터미널(`d:\ai_learn`)에서 GitHub `workflow` 권한을 1회 추가하고 푸시합니다:
   ```powershell
   gh auth refresh -s workflow
   git push -u origin main
   ```
2. [GitHub Pages 설정](https://github.com/SYLforge/ai-easy-academy/settings/pages)으로 이동합니다.
3. **Build and deployment → Source**를 **`GitHub Actions`**로 선택합니다.
4. [Actions 탭](https://github.com/SYLforge/ai-easy-academy/actions)에서 `Deploy Interactive Classroom` 실행 완료 후 `https://sylforge.github.io/ai-easy-academy/setup/`에 접속해 옆에 타이머를 띄워놓고 나머지 단계를 진행하세요!

---

## Phase 2. Google Gemini API 키 발급 (약 10분)

1. [Google AI Studio API Key](https://aistudio.google.com/apikey)에 접속해 **`API 키 만들기`**를 누릅니다.
2. `d:\ai_learn\.env.example`을 복사해 `d:\ai_learn\.env`를 만들고 발급받은 키를 입력합니다:
   ```env
   GEMINI_API_KEY=여기에_발급받은_키_붙여넣기
   YOUTUBE_PRIVACY_STATUS=private
   GITHUB_REPO=SYLforge/ai-easy-academy
   ```
3. 연결 확인:
   ```powershell
   uv run academy doctor
   ```

---

## Phase 3. YouTube 채널 연동 (Google Cloud OAuth 1회 설정 · 약 25분)

> ⚠️ **실패 방지 핵심 2가지**
> 1. OAuth 동의 화면이 `테스트(Testing)` 상태면 **Refresh Token이 7일 뒤 만료**됩니다. 반드시 **`앱 게시 (Publish App)`** 버튼을 눌러 프로덕션 상태로 바꾸세요.
> 2. Google의 무료 [YouTube API 감사(Audit)](https://support.google.com/youtube/contact/yt_api_form) 승인 전까지는 비인증 앱이 올린 영상이 자동으로 `비공개(private)`로 잠깁니다. 초기엔 `private` 안전 모드로 올려 검수하고, 무인 `unlisted`/`public` 발행이 필요할 때 감사 신청을 진행하세요.

1. **프로젝트 만들기**: [Google Cloud Project Create](https://console.cloud.google.com/projectcreate) → 이름 `ai-easy-academy` → 만들기.
2. **YouTube API 사용 설정**: [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) → **`사용(Enable)`** 클릭.
3. **OAuth 동의 화면**: [OAuth Consent Screen](https://console.cloud.google.com/apis/credentials/consent)
   - User Type: **`외부(External)`** → 앱 이름 `모두의 AI 교실`, 지원 이메일 입력.
   - 범위(Scopes) 추가: `.../auth/youtube.upload`, `.../auth/youtube`.
   - 테스트 사용자에 본인 유튜브 채널 구글 계정 추가.
   - 요약 화면에서 **`앱 게시 (Publish App)`** 클릭!
4. **데스크톱 OAuth JSON 다운로드**: [Credentials](https://console.cloud.google.com/apis/credentials)
   - `+ 사용자 인증 정보 만들기` → **`OAuth 클라이언트 ID`** → 유형: **`데스크톱 앱`** → 만들기 → **`JSON 다운로드`**.
   - 내려받은 파일을 **`d:\ai_learn\secrets\youtube_client_secret.json`** 으로 저장합니다.
5. **1회 로그인 실행**:
   ```powershell
   uv run academy setup-youtube
   ```
   - 브라우저에서 유튜브 채널 구글 계정으로 로그인 (`확인되지 않은 앱` 경고 시 `고급 → 안전하지 않음으로 이동` 클릭 → 허용).
   - `d:\ai_learn\secrets\youtube_token.json` 자동 저장 완료!

---

## Phase 4. GitHub Actions Secrets 원클릭 등록 (약 5분)

```powershell
uv run academy setup-github
```
등록 확인: [GitHub Repository Secrets](https://github.com/SYLforge/ai-easy-academy/settings/secrets/actions)에 `GEMINI_API_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` 4개가 들어갔는지 확인합니다.

---

## Phase 5. 1강 실전 실행 & 완전 무인 스케줄 ON (약 20분)

1. 로컬에서 1강 실전 생성 + 안전모드(`private`) 업로드:
   ```powershell
   uv run academy run --lesson L001 --format both --privacy private --upload
   ```
2. [YouTube Studio](https://studio.youtube.com/)에서 롱폼, 쇼츠, 썸네일, 한국어 자막, 재생목록을 확인합니다.
3. [GitHub Actions → Publish AI Academy Lesson](https://github.com/SYLforge/ai-easy-academy/actions)에서 `Run workflow`를 눌러 클라우드 실행을 확인하면 끝!
4. 이후 매주 화·목·토 오전 9시(KST)마다 완전 무인 자동 실행됩니다. (주기 변경은 `.github/workflows/publish-lesson.yml`의 `cron` 수정)
