(function () {
  const PAGE_ID = document.body.dataset.pageId || "default";
  const STORAGE_KEY = "ai_academy_progress_" + PAGE_ID;
  const PREFS_KEY = "ai_academy_a11y_prefs";

  // 1. Accessibility (Font size + High contrast)
  const prefs = JSON.parse(localStorage.getItem(PREFS_KEY) || '{"size":0,"contrast":false}');
  const sizeClasses = ["", "font-lg", "font-xl"];
  function applyPrefs() {
    document.body.classList.remove("font-lg", "font-xl", "high-contrast");
    if (sizeClasses[prefs.size]) document.body.classList.add(sizeClasses[prefs.size]);
    if (prefs.contrast) document.body.classList.add("high-contrast");
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  }
  applyPrefs();

  const fontBtn = document.getElementById("btn-font-size");
  if (fontBtn) {
    fontBtn.addEventListener("click", () => {
      prefs.size = (prefs.size + 1) % 3;
      applyPrefs();
      showToast(["기본 글씨 크기", "큰 글씨 모드", "아주 큰 글씨 모드"][prefs.size]);
    });
  }
  const contrastBtn = document.getElementById("btn-contrast");
  if (contrastBtn) {
    contrastBtn.addEventListener("click", () => {
      prefs.contrast = !prefs.contrast;
      applyPrefs();
      showToast(prefs.contrast ? "고대비 모드 켜짐" : "기본 밝기 모드");
    });
  }

  // 2. Toast helper
  const toastEl = document.getElementById("toast");
  let toastTimer = null;
  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
  }

  // 3. One-click copy buttons
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const targetId = btn.getAttribute("data-copy-target");
      const target = document.getElementById(targetId);
      if (!target) return;
      const text = target.innerText || target.textContent || "";
      try {
        await navigator.clipboard.writeText(text);
        showToast("✅ 통째로 복사 완료! 이제 Ctrl+V로 붙여넣으세요!");
      } catch {
        const range = document.createRange();
        range.selectNodeContents(target);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        document.execCommand("copy");
        showToast("✅ 복사 완료! Ctrl+V로 붙여넣으세요!");
      }
    });
  });

  // 4. Live Stopwatch + Step Checklists
  const timerDisplay = document.getElementById("timer-display");
  const startBtn = document.getElementById("timer-start");
  const pauseBtn = document.getElementById("timer-pause");
  const resetBtn = document.getElementById("timer-reset");
  const progressFill = document.getElementById("progress-fill");
  const progressLabel = document.getElementById("progress-label");
  const celebrationEl = document.getElementById("celebration-box");
  const celebrationSummary = document.getElementById("celebration-summary");
  const stepCards = Array.from(document.querySelectorAll(".step-card[data-step]"));

  if (!timerDisplay || stepCards.length === 0) return;

  let state = JSON.parse(
    localStorage.getItem(STORAGE_KEY) ||
      '{"elapsedSec":0,"lastCheckpointSec":0,"completed":{},"lapSeconds":{}}'
  );
  let intervalId = null;

  function fmtSec(sec) {
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return String(m).padStart(2, "0") + ":" + String(rem).padStart(2, "0");
  }

  function fmtKoreanDuration(sec) {
    const s = Math.max(1, Math.round(sec));
    if (s < 60) return s + "초";
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return rem ? `${m}분 ${rem}초` : `${m}분`;
  }

  function saveState() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  }

  function renderUI() {
    timerDisplay.textContent = fmtSec(state.elapsedSec);
    let doneCount = 0;
    let firstPendingFound = false;

    stepCards.forEach((card) => {
      const stepId = card.dataset.step;
      const cb = card.querySelector(".step-checkbox");
      const lapEl = card.querySelector(".step-actual-time");
      const isDone = Boolean(state.completed[stepId]);
      card.classList.remove("done", "active");
      if (cb) cb.checked = isDone;

      if (isDone) {
        doneCount += 1;
        card.classList.add("done");
        if (lapEl) {
          const lap = state.lapSeconds[stepId] || 0;
          lapEl.textContent = lap > 0 ? `✓ 실제 소요: ${fmtKoreanDuration(lap)}` : "✓ 완료!";
        }
      } else {
        if (!firstPendingFound) {
          card.classList.add("active");
          firstPendingFound = true;
        }
        if (lapEl) lapEl.textContent = "";
      }
    });

    const pct = Math.round((doneCount / stepCards.length) * 100);
    if (progressFill) progressFill.style.width = pct + "%";
    if (progressLabel) progressLabel.textContent = `${doneCount} / ${stepCards.length} 단계 완료 (${pct}%)`;

    if (celebrationEl && celebrationSummary) {
      if (doneCount === stepCards.length) {
        celebrationEl.classList.add("show");
        celebrationSummary.textContent =
          state.elapsedSec > 0
            ? `모든 단계를 총 ${fmtKoreanDuration(state.elapsedSec)} 만에 완주하셨습니다! 정말 대단해요!`
            : "모든 단계를 완료하셨습니다! 스톱워치를 켜고 다시 연습해 보실 수도 있어요.";
        stopTimer();
      } else {
        celebrationEl.classList.remove("show");
      }
    }
  }

  function startTimer() {
    if (intervalId) return;
    intervalId = setInterval(() => {
      state.elapsedSec += 1;
      timerDisplay.textContent = fmtSec(state.elapsedSec);
      saveState();
    }, 1000);
    if (startBtn) startBtn.textContent = "⏱️ 측정 중...";
  }

  function stopTimer() {
    if (intervalId) {
      clearInterval(intervalId);
      intervalId = null;
    }
    if (startBtn) startBtn.textContent = "▶ 측정 시작";
  }

  if (startBtn) startBtn.addEventListener("click", startTimer);
  if (pauseBtn) pauseBtn.addEventListener("click", stopTimer);
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      stopTimer();
      state = { elapsedSec: 0, lastCheckpointSec: 0, completed: {}, lapSeconds: {} };
      saveState();
      renderUI();
      showToast("타이머와 체크리스트를 초기화했어요.");
    });
  }

  stepCards.forEach((card) => {
    const cb = card.querySelector(".step-checkbox");
    if (!cb) return;
    cb.addEventListener("change", () => {
      const stepId = card.dataset.step;
      if (cb.checked) {
        // Auto-start timer if user starts checking without clicking start
        if (!intervalId && state.elapsedSec === 0) startTimer();
        state.completed[stepId] = true;
        const delta = Math.max(1, state.elapsedSec - (state.lastCheckpointSec || 0));
        state.lapSeconds[stepId] = state.elapsedSec > 0 ? delta : 0;
        state.lastCheckpointSec = state.elapsedSec;
      } else {
        delete state.completed[stepId];
        delete state.lapSeconds[stepId];
      }
      saveState();
      renderUI();
    });
  });

  renderUI();
})();
