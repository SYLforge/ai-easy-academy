"""Accessible local Setup Studio GUI (127.0.0.1) — zero manual .env editing required."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ai_academy.config import AppConfig
from ai_academy.gemini_client import GeminiClient
from ai_academy.models import GlossaryTerm
from ai_academy.pipeline import run_pipeline
from ai_academy.renderer import get_ffmpeg_path
from ai_academy.webhook_uploader import send_webhook_upload
from ai_academy.youtube_client import has_youtube_credentials, run_oauth_setup


def upsert_env_vars(env_path: Path, updates: dict[str, str]) -> None:
    """Safely insert or update key=value pairs in .env while preserving existing comments/keys."""
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    remaining = {k: v for k, v in updates.items() if v is not None}
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in remaining:
                val = remaining.pop(key).replace("\n", "").strip()
                new_lines.append(f"{key}={val}")
                os.environ[key] = val
                continue
        new_lines.append(line)

    for key, val in remaining.items():
        clean_val = val.replace("\n", "").strip()
        new_lines.append(f"{key}={clean_val}")
        os.environ[key] = clean_val

    env_path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")


def collect_github_secrets(config: AppConfig) -> dict[str, str]:
    """Collect configured Gemini, Webhook, and YouTube OAuth secrets without exposing them."""
    secrets_map: dict[str, str] = {}
    g_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if g_key:
        secrets_map["GEMINI_API_KEY"] = g_key

    for env_name in ("YOUTUBE_WEBHOOK_URL", "YOUTUBE_WEBHOOK_SECRET"):
        val = os.getenv(env_name, "").strip()
        if val:
            secrets_map[env_name] = val

    token_path = config.secrets_dir / "youtube_token.json"
    if token_path.exists():
        data = json.loads(token_path.read_text(encoding="utf-8"))
        for env_name, json_key in [
            ("YOUTUBE_CLIENT_ID", "client_id"),
            ("YOUTUBE_CLIENT_SECRET", "client_secret"),
            ("YOUTUBE_REFRESH_TOKEN", "refresh_token"),
        ]:
            val = str(data.get(json_key) or os.getenv(env_name) or "").strip()
            if val:
                secrets_map[env_name] = val
    else:
        for env_name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
            val = os.getenv(env_name, "").strip()
            if val:
                secrets_map[env_name] = val

    return secrets_map


def sync_secrets_to_github(config: AppConfig, repo: str | None = None) -> list[str]:
    """Push configured secrets to GitHub Actions Secrets via `gh secret set`."""
    target_repo = repo or config.channel.github_repo
    secrets_map = collect_github_secrets(config)
    if not secrets_map:
        raise ValueError(
            "등록할 키가 없습니다. 먼저 Gemini API 키 또는 YouTube 연동 정보를 저장해 주세요."
        )

    pushed: list[str] = []
    for key, val in secrets_map.items():
        proc = subprocess.run(
            ["gh", "secret", "set", key, "--repo", target_repo],
            input=val,
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"{key} 등록 실패: {proc.stderr.strip()}")
        pushed.append(key)
    return pushed


def get_setup_status(config: AppConfig) -> dict[str, Any]:
    """Return non-sensitive readiness flags for the Setup Studio dashboard."""
    g_key = bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())
    webhook_set = bool(os.getenv("YOUTUBE_WEBHOOK_URL", "").strip())
    oauth_token_set = has_youtube_credentials(config)
    client_secret_set = (config.secrets_dir / "youtube_client_secret.json").exists()

    ffmpeg_ok = True
    try:
        get_ffmpeg_path()
    except Exception:
        ffmpeg_ok = False

    gh_ok = False
    gh_bin = shutil.which("gh")
    if gh_bin:
        proc = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True)
        gh_ok = proc.returncode == 0

    return {
        "gemini_ready": g_key,
        "youtube_webhook_ready": webhook_set,
        "youtube_oauth_ready": oauth_token_set,
        "youtube_client_secret_ready": client_secret_set,
        "youtube_ready": webhook_set or oauth_token_set,
        "ffmpeg_ready": ffmpeg_ok,
        "gh_ready": gh_ok,
        "github_repo": config.channel.github_repo,
    }


def render_setup_studio_html(config: AppConfig) -> str:
    """Render the self-contained WCAG AAA accessible Setup Studio HTML page."""
    repo = config.channel.github_repo
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>쉬운 원클릭 시작 마법사 | {config.channel.name}</title>
  <style>
    :root {{
      --bg: #FFFDF7;
      --surface: #FFFFFF;
      --soft: #F8FAFC;
      --ink: #0F172A;
      --muted: #334155;
      --primary: #1D4ED8;
      --emerald: #047857;
      --amber: #B45309;
      --border: #94A3B8;
      --scale: 1;
    }}
    body.font-lg {{ --scale: 1.15; }}
    body.font-xl {{ --scale: 1.3; }}
    body.high-contrast {{
      --bg: #000000;
      --surface: #0B0F19;
      --soft: #111827;
      --ink: #FFFFFF;
      --muted: #F1F5F9;
      --primary: #60A5FA;
      --emerald: #34D399;
      --amber: #FDE047;
      --border: #FDE047;
    }}
    * {{ box-sizing: border-box; }}
    *:focus-visible {{ outline: 4px solid #F59E0B; outline-offset: 3px; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: 'NanumSquareRound', 'Noto Sans KR', 'Malgun Gothic', sans-serif;
      font-size: calc(19px * var(--scale));
      line-height: 1.6;
    }}
    .skip-link {{
      position: absolute; left: -9999px; top: 8px; background: #111827; color: #FFF; padding: 12px 18px; border-radius: 10px; z-index: 999;
    }}
    .skip-link:focus {{ left: 16px; }}
    header {{
      position: sticky; top: 0; z-index: 40;
      background: var(--surface); border-bottom: 3px solid var(--border);
      padding: 14px 24px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    }}
    .wrap {{ max-width: 1100px; margin: 0 auto; padding: 24px 20px 80px; }}
    .card {{
      background: var(--surface); border: 3px solid var(--border); border-radius: 24px;
      padding: 26px; margin-bottom: 22px;
    }}
    .btn {{
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      min-height: 56px; padding: 14px 22px; border-radius: 16px; border: 3px solid transparent;
      font-size: calc(18px * var(--scale)); font-weight: 900; cursor: pointer; text-decoration: none;
    }}
    .btn-primary {{ background: var(--primary); color: #FFFFFF; }}
    .btn-emerald {{ background: var(--emerald); color: #FFFFFF; }}
    .btn-outline {{ background: var(--surface); color: var(--ink); border-color: var(--border); }}
    body.high-contrast .btn-primary, body.high-contrast .btn-emerald {{ color: #000000; }}
    .input {{
      width: 100%; min-height: 56px; padding: 14px 16px; border-radius: 14px;
      border: 3px solid var(--border); background: var(--soft); color: var(--ink);
      font-size: calc(18px * var(--scale)); margin: 10px 0 14px;
    }}
    .status-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 14px;
    }}
    .status-pill {{
      border: 2px solid var(--border); border-radius: 16px; padding: 14px; background: var(--soft); font-weight: 800;
    }}
    .ok {{ border-color: var(--emerald); color: var(--emerald); }}
    .pending {{ border-color: var(--amber); color: var(--amber); }}
    .tabs {{ display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 16px; }}
    .tab-panel {{ display: none; }}
    .tab-panel.active {{ display: block; }}
    .msg {{
      margin-top: 12px; padding: 14px 16px; border-radius: 14px; font-weight: 800; display: none;
      border: 2px solid var(--border); background: var(--soft);
    }}
    .msg.show {{ display: block; }}
  </style>
</head>
<body>
  <a class="skip-link" href="#main-content">본문으로 바로가기</a>
  <div id="sr-announcer" aria-live="polite" style="position:absolute;left:-9999px;"></div>

  <header>
    <div style="font-weight:900; font-size:1.25em;">🤖 {config.channel.name} · 쉬운 자동 설정 도우미</div>
    <div style="display:flex; gap:10px; flex-wrap:wrap;">
      <button type="button" class="btn btn-outline" id="btn-tts">🔊 안내 음성 듣기</button>
      <button type="button" class="btn btn-outline" id="btn-font">가+ 글씨 크게</button>
      <button type="button" class="btn btn-outline" id="btn-contrast">🌓 초고대비</button>
    </div>
  </header>

  <main id="main-content" class="wrap">
    <section class="card" aria-label="현재 연결 상태">
      <h1 style="margin-top:0;">👋 파일 수정 없이 버튼만 눌러 3분 만에 완전자동화 연결!</h1>
      <p>메모장으로 숨겨진 파일을 고칠 필요가 없습니다. 아래 1·2·3단계만 차례대로 눌러 주세요.</p>
      <div class="status-grid" id="status-grid">
        <div class="status-pill" id="st-gemini">1. Gemini AI 키: 확인 중...</div>
        <div class="status-pill" id="st-youtube">2. YouTube 자동 업로드: 확인 중...</div>
        <div class="status-pill" id="st-github">3. GitHub 클라우드: 확인 중...</div>
        <div class="status-pill" id="st-tools">4. 영상 엔진(FFmpeg): 확인 중...</div>
      </div>
    </section>

    <section class="card" aria-labelledby="h-step1">
      <h2 id="h-step1">1단계. Gemini AI 키 연결 (30초 · 가장 중요!)</h2>
      <p>아래 파란 버튼을 눌러 Google AI Studio에서 <strong>[API 키 만들기]</strong>를 누른 뒤, 복사한 키를 아래 칸에 붙여넣으세요.</p>
      <div style="display:flex; gap:12px; flex-wrap:wrap; margin-bottom:10px;">
        <a class="btn btn-primary" href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">🌐 1) Gemini 키 발급 사이트 열기 ↗</a>
        <button type="button" class="btn btn-outline" onclick="speakText('1단계. Google AI Studio 사이트를 열어 API 키 만들기를 누른 뒤, 복사한 키를 아래 입력 칸에 붙여넣고 저장 버튼을 누르세요.')">🔊 이 단계 듣기</button>
      </div>
      <label for="gemini-key" style="font-weight:900;">복사한 Gemini API 키 붙여넣기</label>
      <input id="gemini-key" class="input" type="password" placeholder="AIza... 로 시작하는 키를 붙여넣으세요" autocomplete="off" />
      <div style="display:flex; gap:12px; flex-wrap:wrap;">
        <button type="button" class="btn btn-emerald" id="btn-save-gemini">✅ 저장하고 연결 테스트하기</button>
      </div>
      <div id="msg-gemini" class="msg" role="status"></div>
    </section>

    <section class="card" aria-labelledby="h-step2">
      <h2 id="h-step2">2단계. YouTube 채널 완전 자동 업로드 연결</h2>
      <p>어려운 Google Cloud 개발자 설정이 싫다면 <strong>[추천] Make.com 원클릭 연결</strong>을, 직접 연결을 원하시면 <strong>[고급] OAuth 파일 올리기</strong>를 선택하세요.</p>

      <div class="tabs" role="tablist">
        <button type="button" class="btn btn-primary" role="tab" aria-selected="true" id="tab-btn-webhook" onclick="switchTab('webhook')">✨ 추천: Make.com (Google 로그인 1번)</button>
        <button type="button" class="btn btn-outline" role="tab" aria-selected="false" id="tab-btn-oauth" onclick="switchTab('oauth')">⚙️ 고급: Google Cloud OAuth 직접 연동</button>
      </div>

      <div id="tab-webhook" class="tab-panel active">
        <ol style="font-weight:700; padding-left:22px;">
          <li>아래 <strong>[설계도 파일 받기]</strong> 버튼을 눌러 <code>make_youtube_blueprint.json</code>을 받으세요.</li>
          <li><strong>[Make.com 무료 열기]</strong> 로그인 → 새 시나리오 → 아래 점 3개(More) → <strong>Import Blueprint</strong>로 방금 받은 파일을 넣으세요.</li>
          <li><strong>YouTube 칸</strong>에서 구글 로그인 1번 허용하고, 첫 번째 <strong>Webhook 칸의 주소(https://hook...)</strong>를 복사해 아래에 붙여넣고 저장하세요!</li>
        </ol>
        <div style="display:flex; gap:12px; flex-wrap:wrap; margin:12px 0;">
          <a class="btn btn-emerald" href="/download/make-blueprint" download="make_youtube_blueprint.json">⬇ 설계도 파일 받기 (blueprint.json)</a>
          <a class="btn btn-primary" href="https://www.make.com/en/register" target="_blank" rel="noopener">🌐 Make.com 무료 열기 ↗</a>
        </div>
        <label for="webhook-url" style="font-weight:900;">Make.com Webhook 주소 붙여넣기</label>
        <input id="webhook-url" class="input" type="url" placeholder="https://hook.eu2.make.com/..." autocomplete="off" />
        <button type="button" class="btn btn-emerald" id="btn-save-webhook">✅ Webhook 저장하기</button>
        <div id="msg-webhook" class="msg" role="status"></div>
      </div>

      <div id="tab-oauth" class="tab-panel">
        <p>Google Cloud Console에서 받은 <code>client_secret....json</code> 파일을 아래에서 선택하면 자동으로 올바른 위치에 저장되고 브라우저 로그인 창이 열립니다.</p>
        <input id="oauth-file" class="input" type="file" accept=".json,application/json" aria-label="OAuth 클라이언트 JSON 파일 선택" />
        <div style="display:flex; gap:12px; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary" id="btn-upload-oauth">📤 파일 저장 &amp; YouTube 1회 로그인 시작</button>
        </div>
        <div id="msg-oauth" class="msg" role="status"></div>
      </div>
    </section>

    <section class="card" aria-labelledby="h-step3">
      <h2 id="h-step3">3단계. GitHub 클라우드 완전자동화 켜기 + 모의 테스트</h2>
      <p>저장한 모든 키를 <strong>{repo}</strong> GitHub 저장소에 안전하게 자동 전송하고, 1강 모의 영상을 만들어 테스트합니다.</p>
      <div style="display:flex; gap:12px; flex-wrap:wrap;">
        <button type="button" class="btn btn-primary" id="btn-sync-github">🚀 GitHub Secrets에 자동 등록하기</button>
        <button type="button" class="btn btn-outline" id="btn-run-mock">🎬 1강 모의 테스트 실행 (API 무료)</button>
        <a class="btn btn-outline" href="https://github.com/{repo}/actions" target="_blank" rel="noopener">⚙️ GitHub Actions 열기 ↗</a>
      </div>
      <div id="msg-step3" class="msg" role="status"></div>
    </section>
  </main>

  <script>
    const announcer = document.getElementById('sr-announcer');
    function announce(txt) {{
      if (announcer) announcer.textContent = txt;
    }}
    function speakText(txt) {{
      if (!('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(txt);
      u.lang = 'ko-KR';
      u.rate = 0.92;
      window.speechSynthesis.speak(u);
    }}
    document.getElementById('btn-tts').addEventListener('click', () => {{
      speakText('모두의 AI 교실 쉬운 자동 설정 도우미입니다. 1단계에서 제미나이 키를 저장하고, 2단계에서 유튜브 자동 업로드를 연결한 뒤, 3단계에서 깃허브 자동 등록 버튼을 누르시면 모든 설정이 끝납니다.');
    }});

    let fontStep = 0;
    document.getElementById('btn-font').addEventListener('click', () => {{
      fontStep = (fontStep + 1) % 3;
      document.body.classList.remove('font-lg', 'font-xl');
      if (fontStep === 1) document.body.classList.add('font-lg');
      if (fontStep === 2) document.body.classList.add('font-xl');
      announce('글씨 크기를 변경했습니다.');
    }});
    document.getElementById('btn-contrast').addEventListener('click', () => {{
      document.body.classList.toggle('high-contrast');
      announce('고대비 화면을 전환했습니다.');
    }});

    function switchTab(name) {{
      document.getElementById('tab-webhook').classList.toggle('active', name === 'webhook');
      document.getElementById('tab-oauth').classList.toggle('active', name === 'oauth');
      document.getElementById('tab-btn-webhook').className = name === 'webhook' ? 'btn btn-primary' : 'btn btn-outline';
      document.getElementById('tab-btn-oauth').className = name === 'oauth' ? 'btn btn-primary' : 'btn btn-outline';
    }}

    function showMsg(id, txt) {{
      const el = document.getElementById(id);
      el.textContent = txt;
      el.classList.add('show');
      announce(txt);
    }}

    async function refreshStatus() {{
      const res = await fetch('/api/status');
      const st = await res.json();
      const setPill = (id, label, ok) => {{
        const el = document.getElementById(id);
        el.textContent = label + (ok ? ' ✅ 준비됨' : ' ⏳ 설정 필요');
        el.className = 'status-pill ' + (ok ? 'ok' : 'pending');
      }};
      setPill('st-gemini', '1. Gemini AI 키', st.gemini_ready);
      setPill('st-youtube', '2. YouTube 자동화', st.youtube_ready);
      setPill('st-github', '3. GitHub 로그인', st.gh_ready);
      setPill('st-tools', '4. 영상 엔진(FFmpeg)', st.ffmpeg_ready);
    }}

    document.getElementById('btn-save-gemini').addEventListener('click', async () => {{
      const key = document.getElementById('gemini-key').value.trim();
      if (!key) {{ showMsg('msg-gemini', '❌ API 키를 먼저 붙여넣어 주세요.'); return; }}
      showMsg('msg-gemini', '⏳ 저장 및 연결 확인 중...');
      const res = await fetch('/api/save-gemini', {{
        method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ api_key: key }})
      }});
      const data = await res.json();
      showMsg('msg-gemini', data.message);
      refreshStatus();
    }});

    document.getElementById('btn-save-webhook').addEventListener('click', async () => {{
      const url = document.getElementById('webhook-url').value.trim();
      if (!url) {{ showMsg('msg-webhook', '❌ Webhook 주소를 입력해 주세요.'); return; }}
      const res = await fetch('/api/save-webhook', {{
        method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ webhook_url: url }})
      }});
      const data = await res.json();
      showMsg('msg-webhook', data.message);
      refreshStatus();
    }});

    document.getElementById('btn-upload-oauth').addEventListener('click', async () => {{
      const f = document.getElementById('oauth-file').files[0];
      if (!f) {{ showMsg('msg-oauth', '❌ JSON 파일을 먼저 선택해 주세요.'); return; }}
      const text = await f.text();
      showMsg('msg-oauth', '⏳ 파일 저장 후 브라우저 로그인 창을 여는 중...');
      const res = await fetch('/api/setup-oauth', {{
        method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ client_secret_json: text }})
      }});
      const data = await res.json();
      showMsg('msg-oauth', data.message);
      refreshStatus();
    }});

    document.getElementById('btn-sync-github').addEventListener('click', async () => {{
      showMsg('msg-step3', '⏳ GitHub Secrets에 등록 중...');
      const res = await fetch('/api/sync-github', {{ method: 'POST' }});
      const data = await res.json();
      showMsg('msg-step3', data.message);
    }});

    document.getElementById('btn-run-mock').addEventListener('click', async () => {{
      showMsg('msg-step3', '⏳ 1강 모의 쇼츠 영상 생성 중 (약 15초)...');
      const res = await fetch('/api/run-mock', {{ method: 'POST' }});
      const data = await res.json();
      showMsg('msg-step3', data.message);
    }});

    refreshStatus();
  </script>
</body>
</html>
"""


def _make_handler(config: AppConfig) -> type[BaseHTTPRequestHandler]:
    class SetupHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # Keep terminal clean and never log request bodies

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                body = render_setup_studio_html(config).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/status":
                self._send_json(200, get_setup_status(config))
            elif path == "/download/make-blueprint":
                bp = config.assets_dir / "make_youtube_blueprint.json"
                if not bp.exists():
                    self.send_error(404)
                    return
                raw = bp.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header(
                    "Content-Disposition", 'attachment; filename="make_youtube_blueprint.json"'
                )
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            else:
                self.send_error(404)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                if path == "/api/save-gemini":
                    data = self._read_json()
                    key = str(data.get("api_key", "")).strip()
                    if not key:
                        self._send_json(400, {"ok": False, "message": "❌ API 키가 비어 있습니다."})
                        return
                    upsert_env_vars(config.root_dir / ".env", {"GEMINI_API_KEY": key})
                    # Live check with Gemini 3.8 Flash
                    try:
                        client = GeminiClient(config, api_key=key)
                        resp = client.generate_json(
                            "Reply in JSON with term='확인', easy_meaning='성공', analogy='연결됨'.",
                            GlossaryTerm,
                        )
                        msg = f"✅ .env 저장 및 Gemini 실시간 연결 성공! ({resp.term})"
                    except Exception as exc:  # noqa: BLE001
                        msg = (
                            f"⚠️ .env에 키는 저장했지만 실시간 테스트에서 오류가 났습니다: {exc}"
                        )
                    self._send_json(200, {"ok": True, "message": msg})

                elif path == "/api/save-webhook":
                    data = self._read_json()
                    url = str(data.get("webhook_url", "")).strip()
                    if not url.startswith("http"):
                        self._send_json(
                            400, {"ok": False, "message": "❌ https:// 로 시작하는 주소를 입력하세요."}
                        )
                        return
                    upsert_env_vars(config.root_dir / ".env", {"YOUTUBE_WEBHOOK_URL": url})
                    try:
                        send_webhook_upload(
                            url,
                            {"event": "setup_ping", "channel": config.channel.name},
                            timeout=10,
                        )
                        msg = "✅ Webhook 주소 저장 및 연결 확인 완료!"
                    except Exception:
                        msg = "✅ Webhook 주소를 .env에 저장했습니다! (Make 시나리오를 ON으로 켜면 자동 업로드됩니다)"
                    self._send_json(200, {"ok": True, "message": msg})

                elif path == "/api/setup-oauth":
                    data = self._read_json()
                    secret_raw = str(data.get("client_secret_json", "")).strip()
                    json.loads(secret_raw)  # Validate JSON
                    config.secrets_dir.mkdir(parents=True, exist_ok=True)
                    secret_path = config.secrets_dir / "youtube_client_secret.json"
                    secret_path.write_text(secret_raw, encoding="utf-8")
                    token_path = config.secrets_dir / "youtube_token.json"
                    run_oauth_setup(secret_path, token_path)
                    self._send_json(
                        200,
                        {"ok": True, "message": "✅ YouTube 계정 OAuth 인증 완료!"},
                    )

                elif path == "/api/sync-github":
                    pushed = sync_secrets_to_github(config)
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "message": f"✅ GitHub Secrets 등록 완료: {', '.join(pushed)}",
                        },
                    )

                elif path == "/api/run-mock":
                    summary = run_pipeline(
                        config,
                        lesson_id="L001",
                        video_format="shorts",
                        upload=False,
                        mock=True,
                    )
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "message": f"✅ 모의 테스트 성공! 파일 위치: {summary.rendered['shorts'].video_path}",
                        },
                    )
                else:
                    self.send_error(404)
            except Exception as exc:  # noqa: BLE001
                self._send_json(500, {"ok": False, "message": f"❌ 오류: {exc}"})

    return SetupHandler


def create_setup_server(config: AppConfig, port: int = 8765) -> tuple[ThreadingHTTPServer, int]:
    """Bind ThreadingHTTPServer to 127.0.0.1 starting at port."""
    handler_cls = _make_handler(config)
    for offset in range(20):
        candidate = port + offset
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), handler_cls)
            return server, candidate
        except OSError:
            continue
    raise RuntimeError("사용 가능한 로컬 포트를 찾지 못했습니다.")


def run_setup_server(config: AppConfig, port: int = 8765, open_browser: bool = True) -> None:
    """Start the accessible localhost Setup Studio GUI and wait until Ctrl+C."""
    server, actual_port = create_setup_server(config, port=port)
    url = f"http://127.0.0.1:{actual_port}/"
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    print(f"쉬운 자동 설정 도우미 실행 중: {url} (종료하려면 Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
