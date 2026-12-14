"""Static GitHub Pages interactive classroom generator (site/)."""

from __future__ import annotations

import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ai_academy.config import AppConfig
from ai_academy.curriculum import load_roadmap
from ai_academy.gemini_client import MockGeminiClient
from ai_academy.models import CurriculumLesson, CurriculumTrack, LessonScript

TREND_CHANNELS = [
    {"name": "코드깎는노인 (Coding Artisan)", "region": "한국", "strength": "바이브 코딩, MCP, What/How를 넘어 'Why(왜)' 맥락을 주는 실전 엔지니어링", "adaptation": "누가 왜 쓰는지 한 줄만 덧붙이는 복붙 공식"},
    {"name": "조코딩 (JoCoding)", "region": "한국", "strength": "바이브 코딩으로 비개발자 1인 웹/앱 뚝딱 제작", "adaptation": "말로 만드는 3분 가족 초대장·구구단 게임"},
    {"name": "일잘러 장피엠", "region": "한국", "strength": "직장인 실무 프롬프트 공식 & 퇴근 시간 단축 팁", "adaptation": "정중한 문자·안내문 요약·체크리스트 표"},
    {"name": "퇴근후딴짓", "region": "한국", "strength": "n8n AI 에이전트 & 실전 업무 자동화 파이프라인", "adaptation": "클릭 3번 자동화 흐름 원리 체험"},
    {"name": "지피터스 (GPTERS)", "region": "한국", "strength": "국내 최대 AI 실무 커뮤니티 노코드 레시피", "adaptation": "검증된 생활 프롬프트 1클릭 복붙 도서관"},
    {"name": "유튜브신쌤", "region": "한국", "strength": "왕초보 눈높이 ChatGPT 기초 & NotebookLM 리뷰", "adaptation": "돋보기 속도 화면 버튼 위치 1·2·3 안내"},
    {"name": "Matt Wolfe (FutureTools)", "region": "해외", "strength": "매주 쏟아지는 최신 AI 영상·이미지·툴 요약", "adaptation": "이번 주 꼭 써볼 무료 AI 1개 엄선"},
    {"name": "Cole Medin", "region": "해외", "strength": "Vibe Coding, Claude Code, MCP, 멀티 에이전트", "adaptation": "기획→작성→검토 3단계로 나눠 시키기"},
    {"name": "Jeff Su", "region": "해외", "strength": "깔끔한 도식화와 4~6요소 프롬프트 프레임워크", "adaptation": "역할+상황+결과물+말투 4칸 네모 공식"},
    {"name": "Skill Leap AI", "region": "해외", "strength": "비전공자용 AI 영상(Sora/Kling)·이미지 단계별 강의", "adaptation": "어려운 설정 뺀 3클릭 그림·노래·영상 만들기"},
    {"name": "Matthew Berman", "region": "해외", "strength": "최신 LLM 비교 & 프롬프트 엔지니어링 분석", "adaptation": "❌ 나쁜 질문 vs ✅ 좋은 질문 나란히 비교"},
    {"name": "NetworkChuck", "region": "해외", "strength": "직접 만들면서 배우는 프로젝트 중심 교육", "adaptation": "오른쪽 타이머 켜고 1분 숙제 바로 완주"},
    {"name": "Nick Saraev & Liam Ottley", "region": "해외", "strength": "n8n 노코드 AI 자동화 워크플로우 실전 데모", "adaptation": "입력→AI 처리→자동 저장 그림 설명"},
    {"name": "Sabrina Ramonov & Fireship", "region": "해외", "strength": "생성형 미디어 워크플로우 & 군더더기 없는 초고속 설명", "adaptation": "핵심 1가지만 45초 세로 쇼츠로 압축"},
]

SETUP_STEPS = [
    {
        "title": "GitHub 워크플로우 권한 추가 및 저장소 푸시",
        "est_label": "2분",
        "desc": "터미널에서 왼쪽 Step 1 명령어(gh auth refresh -s workflow 및 git push)를 복사해 실행합니다.",
        "url": "https://github.com/SYLforge/ai-easy-academy",
        "url_label": "GitHub 저장소 열기",
    },
    {
        "title": "GitHub Pages 켜기 (인터랙티브 교실 배포)",
        "est_label": "2분",
        "desc": "저장소 Settings → Pages → Build and deployment Source를 'GitHub Actions'로 선택합니다.",
        "url": "https://github.com/SYLforge/ai-easy-academy/settings/pages",
        "url_label": "Pages 설정 바로가기",
    },
    {
        "title": "Google Gemini API 키 발급 및 .env 저장",
        "est_label": "8분",
        "desc": "Google AI Studio에서 API 키를 발급받아 .env.example을 복사한 .env 파일의 GEMINI_API_KEY= 뒤에 붙여넣으세요.",
        "url": "https://aistudio.google.com/apikey",
        "url_label": "AI Studio 키 발급",
    },
    {
        "title": "Google Cloud 프로젝트 생성 & YouTube Data API v3 사용 설정",
        "est_label": "5분",
        "desc": "새 프로젝트 ai-easy-academy를 만들고 YouTube Data API v3를 '사용(Enable)' 누르세요.",
        "url": "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
        "url_label": "YouTube API 켜기",
    },
    {
        "title": "OAuth 동의 화면 '외부 + 앱 게시(Publish App)' 설정",
        "est_label": "7분",
        "desc": "7일 만료 방지를 위해 동의 화면에서 반드시 [앱 게시]를 누르고, 범위(youtube.upload, youtube)를 추가하세요.",
        "url": "https://console.cloud.google.com/apis/credentials/consent",
        "url_label": "OAuth 동의 화면",
    },
    {
        "title": "데스크톱 OAuth 클라이언트 JSON 다운로드 & 1회 로그인",
        "est_label": "8분",
        "desc": "OAuth 클라이언트 ID(데스크톱 앱) JSON을 secrets/youtube_client_secret.json에 저장한 뒤 academy setup-youtube를 실행합니다.",
        "url": "https://console.cloud.google.com/apis/credentials",
        "url_label": "인증 정보 다운로드",
    },
    {
        "title": "GitHub Secrets 자동 등록 & 1강 안전모드 업로드 확인",
        "est_label": "10분",
        "desc": "왼쪽 Step 2~3 명령어로 시크릿 등록 후 1강을 private 모드로 업로드해 YouTube Studio에서 확인합니다.",
        "url": "https://studio.youtube.com/",
        "url_label": "YouTube Studio 확인",
    },
]


def _web_env() -> Environment:
    tpl_dir = Path(__file__).resolve().parent / "web_templates"
    return Environment(
        loader=FileSystemLoader(str(tpl_dir)),
        autoescape=select_autoescape(["html"]),
    )


def format_prompts_txt(script: LessonScript) -> str:
    lines = [
        f"=== {script.lesson_id}: {script.youtube_title} ===",
        f"실습 사이트: {script.primary_tool_url}",
        "",
    ]
    for idx, cp in enumerate(script.copyable_prompts, start=1):
        lines.extend(
            [
                f"[{idx}] {cp.title} ({cp.tool_name}: {cp.tool_url})",
                f"설명: {cp.description}",
                "--- 아래 내용 통째로 복사 ---",
                cp.prompt_text,
                "----------------------------",
                "",
            ]
        )
    return "\n".join(lines)


def format_lesson_guide_md(
    track: CurriculumTrack,
    lesson: CurriculumLesson,
    script: LessonScript,
) -> str:
    parts = [
        f"# {lesson.lesson_id}. {lesson.title}",
        "",
        f"- **트랙**: {track.title}",
        f"- **실습 사이트**: [{script.primary_tool_name}]({script.primary_tool_url})",
        f"- **예상 소요 시간**: 약 {script.estimated_total_minutes}분",
        f"- **참고 트렌드**: {lesson.inspired_by or '2026 표준'}",
        "",
    ]
    if lesson.longform_video_id:
        parts.append(f"- **유튜브 롱폼**: https://youtu.be/{lesson.longform_video_id}")
    if lesson.shorts_video_id:
        parts.append(f"- **유튜브 쇼츠**: https://youtube.com/shorts/{lesson.shorts_video_id}")
    if lesson.longform_video_id or lesson.shorts_video_id:
        parts.append("")

    parts.extend(["## 3줄 핵심 요약", script.summary_markdown, "", "## 단계별 따라하기 체크리스트"])
    for st in script.follow_along_steps:
        url_note = f" ([바로가기]({st.action_url}))" if st.action_url else ""
        parts.append(f"{st.step_number}. **{st.title}** (예상 {st.est_seconds}초){url_note} — {st.instruction}")

    parts.extend(["", "## 통째로 복사해서 쓰는 프롬프트"])
    for cp in script.copyable_prompts:
        parts.extend([f"### {cp.title}", cp.description, "", "```text", cp.prompt_text, "```", ""])

    if script.glossary:
        parts.extend(["## 쉬운 말 사전", "| 용어 | 쉬운 뜻 | 생활 비유 |", "|---|---|---|"])
        for g in script.glossary:
            parts.append(f"| {g.term} | {g.easy_meaning} | {g.analogy} |")
        parts.append("")

    return "\n".join(parts)


def publish_lesson_to_site(
    config: AppConfig,
    track: CurriculumTrack,
    lesson: CurriculumLesson,
    script: LessonScript,
    *,
    subdir: str | None = None,
) -> Path:
    """Write interactive HTML + downloadable prompts.txt & guide.md under site/."""
    env = _web_env()
    target_dir = config.site_dir / (subdir if subdir else f"lessons/{lesson.lesson_id}")
    target_dir.mkdir(parents=True, exist_ok=True)

    comparison = next((s.comparison for s in script.scenes if s.comparison is not None), None)
    root_prefix = "../" if subdir else "../../"
    active_nav = "demo" if subdir == "demo" else "home"

    html = env.get_template("lesson.html").render(
        page_title=f"{lesson.lesson_id} {lesson.title}",
        page_id=f"lesson_{subdir or lesson.lesson_id}",
        active_nav=active_nav,
        root_prefix=root_prefix,
        channel_name=config.channel.name,
        github_repo=config.channel.github_repo,
        track=track,
        lesson=lesson,
        script=script,
        comparison=comparison,
    )
    index_path = target_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")
    (target_dir / "prompts.txt").write_text(format_prompts_txt(script), encoding="utf-8")
    (target_dir / "guide.md").write_text(
        format_lesson_guide_md(track, lesson, script), encoding="utf-8"
    )
    return index_path


def build_site(config: AppConfig) -> Path:
    """Build or refresh all static GitHub Pages classroom pages under site/."""
    site_dir = config.site_dir
    assets_dst = site_dir / "assets"
    assets_dst.mkdir(parents=True, exist_ok=True)

    web_tpl_dir = Path(__file__).resolve().parent / "web_templates"
    shutil.copyfile(web_tpl_dir / "classroom.css", assets_dst / "classroom.css")
    shutil.copyfile(web_tpl_dir / "classroom.js", assets_dst / "classroom.js")

    roadmap = load_roadmap(config.roadmap_path)
    env = _web_env()

    # Ensure demo/ exists using L001 mock payload if not yet published
    if roadmap.tracks and roadmap.tracks[0].lessons:
        first_track = roadmap.tracks[0]
        first_lesson = first_track.lessons[0]
        mock_client = MockGeminiClient(config)
        demo_script = mock_client._mock_longform(
            first_lesson.lesson_id, first_lesson.title, first_lesson.tool_url
        )
        publish_lesson_to_site(config, first_track, first_lesson, demo_script, subdir="demo")

    # Discover already-built lesson pages under site/lessons/<ID>/index.html
    available_lessons: set[str] = set()
    lessons_root = site_dir / "lessons"
    if lessons_root.exists():
        for p in lessons_root.iterdir():
            if p.is_dir() and (p / "index.html").exists():
                available_lessons.add(p.name)

    # Setup page
    setup_dir = site_dir / "setup"
    setup_dir.mkdir(parents=True, exist_ok=True)
    setup_html = env.get_template("setup.html").render(
        page_title="1일 셋업 가이드",
        page_id="operator_setup",
        active_nav="setup",
        root_prefix="../",
        channel_name=config.channel.name,
        github_repo=config.channel.github_repo,
        setup_steps=SETUP_STEPS,
    )
    (setup_dir / "index.html").write_text(setup_html, encoding="utf-8")

    # Trends & transparent prompts page
    prompt_files = []
    if config.prompts_dir.exists():
        for pf in sorted(config.prompts_dir.glob("*.md")):
            prompt_files.append({"filename": pf.name, "content": pf.read_text(encoding="utf-8")})

    trends_dir = site_dir / "trends"
    trends_dir.mkdir(parents=True, exist_ok=True)
    trends_html = env.get_template("trends.html").render(
        page_title="2026 AI 트렌드 & 14개 채널",
        page_id="trends_hub",
        active_nav="trends",
        root_prefix="../",
        channel_name=config.channel.name,
        github_repo=config.channel.github_repo,
        channels=TREND_CHANNELS,
        prompt_files=prompt_files,
    )
    (trends_dir / "index.html").write_text(trends_html, encoding="utf-8")

    # Home index.html
    home_html = env.get_template("index.html").render(
        page_title="전체 강의",
        page_id="home",
        active_nav="home",
        root_prefix="",
        channel_name=config.channel.name,
        github_repo=config.channel.github_repo,
        roadmap=roadmap,
        available_lessons=available_lessons,
    )
    index_file = site_dir / "index.html"
    index_file.write_text(home_html, encoding="utf-8")
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")
    return index_file
