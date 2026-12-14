(function () {
  const PAGE_ID = document.body.dataset.pageId || "default";
  const STORAGE_KEY = "ai_academy_progress_" + PAGE_ID;
  const PREFS_KEY = "ai_academy_a11y_prefs";

  const announcer = document.getElementById("sr-announcer");
  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  function showToast(msg) {
    if (announcer) announcer.textContent = msg;
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2600);
  }

  // 1. Accessibility Preferences (4-level zoom, WCAG AAA high contrast, Focus Mode, TTS speed)
  const prefs = JSON.parse(
    localStorage.getItem(PREFS_KEY) ||
      '{"size":0,"contrast":false,"focusMode":false,"slowVoice":true}'
  );
  const sizeClasses = ["", "font-lg", "font-xl", "font-2xl"];
  const sizeLabels = ["기본 글씨", "큰 글씨", "아주 큰 글씨", "초대형 글씨"];

  const focusBtn = document.getElementById("btn-focus-mode");
  const contrastBtn = document.getElementById("btn-contrast");
  const speedBtn = document.getElementById("btn-tts-speed");
  const ttsToggleBtn = document.getElementById("btn-tts-toggle");

  function applyPrefs() {
    document.body.classList.remove("font-lg", "font-xl", "font-2xl", "high-contrast", "focus-mode");
    if (sizeClasses[prefs.size]) document.body.classList.add(sizeClasses[prefs.size]);
    if (prefs.contrast) document.body.classList.add("high-contrast");
    if (prefs.focusMode) document.body.classList.add("focus-mode");
    if (focusBtn) focusBtn.setAttribute("aria-pressed", String(Boolean(prefs.focusMode)));
    if (contrastBtn) contrastBtn.setAttribute("aria-pressed", String(Boolean(prefs.contrast)));
    if (speedBtn) speedBtn.textContent = prefs.slowVoice ? "🐢 천천히" : "🐇 보통 속도";
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  }
  applyPrefs();

  const fontBtn = document.getElementById("btn-font-size");
  if (fontBtn) {
    fontBtn.addEventListener("click", () => {
      prefs.size = (prefs.size + 1) % sizeClasses.length;
      applyPrefs();
      showToast("글씨 크기: " + sizeLabels[prefs.size]);
    });
  }
  if (contrastBtn) {
    contrastBtn.addEventListener("click", () => {
      prefs.contrast = !prefs.contrast;
      applyPrefs();
      showToast(prefs.contrast ? "초고대비 모드 켜짐" : "기본 밝기 모드");
    });
  }
  if (focusBtn) {
    focusBtn.addEventListener("click", () => {
      prefs.focusMode = !prefs.focusMode;
      applyPrefs();
      showToast(prefs.focusMode ? "한 단계씩 집중 보기 켜짐" : "전체 단계 보기");
    });
  }
  if (speedBtn) {
    speedBtn.addEventListener("click", () => {
      prefs.slowVoice = !prefs.slowVoice;
      applyPrefs();
      showToast(prefs.slowVoice ? "음성 속도: 천천히" : "음성 속도: 보통");
    });
  }

  // 2. Korean Web Speech TTS Engine
  let currentSpeakingCard = null;
  function stopSpeaking() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (currentSpeakingCard) {
      currentSpeakingCard.classList.remove("speaking");
      currentSpeakingCard = null;
    }
    if (ttsToggleBtn) {
      ttsToggleBtn.setAttribute("aria-pressed", "false");
      ttsToggleBtn.textContent = "🔊 읽어주기";
    }
  }

  function speakText(text, cardEl) {
    if (!("speechSynthesis" in window)) {
      showToast("이 브라우저는 음성 읽기를 지원하지 않습니다.");
      return;
    }
    stopSpeaking();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "ko-KR";
    utter.rate = prefs.slowVoice ? 0.88 : 1.05;
    if (cardEl) {
      currentSpeakingCard = cardEl;
      cardEl.classList.add("speaking");
    }
    if (ttsToggleBtn) {
      ttsToggleBtn.setAttribute("aria-pressed", "true");
      ttsToggleBtn.textContent = "⏹️ 읽기 멈춤";
    }
    utter.onend = stopSpeaking;
    utter.onerror = stopSpeaking;
    window.speechSynthesis.speak(utter);
  }

  document.querySelectorAll("[data-speak-target]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-speak-target");
      const el = document.getElementById(targetId);
      if (!el) return;
      speakText(el.innerText || el.textContent || "", el.closest(".step-card, .prompt-card"));
    });
  });

  document.querySelectorAll("[data-speak-text]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const txt = btn.getAttribute("data-speak-text") || "";
      speakText(txt, btn.closest(".step-card, .card"));
    });
  });

  // 3. One-click copy buttons
  function copyTargetById(targetId) {
    const target = document.getElementById(targetId);
    if (!target) return;
    const text = target.innerText || target.textContent || "";
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        () => showToast("✅ 통째로 복사 완료! 이제 Ctrl+V로 붙여넣으세요!"),
        () => fallbackCopy(target)
      );
    } else {
      fallbackCopy(target);
    }
  }

  function fallbackCopy(target) {
    const range = document.createRange();
    range.selectNodeContents(target);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    document.execCommand("copy");
    showToast("✅ 복사 완료! Ctrl+V로 붙여넣으세요!");
  }

  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", () => {
      copyTargetById(btn.getAttribute("data-copy-target"));
    });
  });

  // 4. Live Stopwatch + Step Checklists + Focus Mode Index
  const timerDisplay = document.getElementById("timer-display");
  const startBtn = document.getElementById("timer-start");
  const pauseBtn = document.getElementById("timer-pause");
  const resetBtn = document.getElementById("timer-reset");
  const progressFill = document.getElementById("progress-fill");
  const progressLabel = document.getElementById("progress-label");
  const celebrationEl = document.getElementById("celebration-box");
  const celebrationSummary = document.getElementById("celebration-summary");
  const stepCards = Array.from(document.querySelectorAll(".step-card[data-step]"));
  const focusPrevBtn = document.getElementById("focus-prev");
  const focusNextBtn = document.getElementById("focus-next");

  let focusIdx = 0;

  if (ttsToggleBtn) {
    ttsToggleBtn.addEventListener("click", () => {
      if (window.speechSynthesis && window.speechSynthesis.speaking) {
        stopSpeaking();
        return;
      }
      if (stepCards.length > 0 && stepCards[focusIdx]) {
        const card = stepCards[focusIdx];
        speakText(card.innerText || "", card);
      } else {
        const mainEl = document.getElementById("main-content");
        speakText(mainEl ? mainEl.innerText.slice(0, 600) : "모두의 AI 교실입니다.");
      }
    });
  }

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

  function syncFocusIndexToFirstPending() {
    const idx = stepCards.findIndex((c) => !state.completed[c.dataset.step]);
    focusIdx = idx >= 0 ? idx : stepCards.length - 1;
  }

  function renderUI() {
    timerDisplay.textContent = fmtSec(state.elapsedSec);
    let doneCount = 0;
    let firstPendingFound = false;

    stepCards.forEach((card, i) => {
      const stepId = card.dataset.step;
      const cb = card.querySelector(".step-checkbox");
      const lapEl = card.querySelector(".step-actual-time");
      const isDone = Boolean(state.completed[stepId]);
      card.classList.remove("done", "active", "focus-current");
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

      if (i === focusIdx) {
        card.classList.add("focus-current");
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

  function completeStepCard(card) {
    const stepId = card.dataset.step;
    if (!intervalId && state.elapsedSec === 0) startTimer();
    state.completed[stepId] = true;
    const delta = Math.max(1, state.elapsedSec - (state.lastCheckpointSec || 0));
    state.lapSeconds[stepId] = state.elapsedSec > 0 ? delta : 0;
    state.lastCheckpointSec = state.elapsedSec;
    saveState();
    syncFocusIndexToFirstPending();
    renderUI();
    showToast(`${card.querySelector(".step-title")?.textContent || "단계"} 완료!`);
  }

  if (startBtn) startBtn.addEventListener("click", startTimer);
  if (pauseBtn) pauseBtn.addEventListener("click", stopTimer);
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      stopTimer();
      state = { elapsedSec: 0, lastCheckpointSec: 0, completed: {}, lapSeconds: {} };
      focusIdx = 0;
      saveState();
      renderUI();
      showToast("타이머와 체크리스트를 초기화했어요.");
    });
  }

  if (focusPrevBtn) {
    focusPrevBtn.addEventListener("click", () => {
      focusIdx = Math.max(0, focusIdx - 1);
      renderUI();
    });
  }
  if (focusNextBtn) {
    focusNextBtn.addEventListener("click", () => {
      const currentCard = stepCards[focusIdx];
      if (currentCard) completeStepCard(currentCard);
    });
  }

  stepCards.forEach((card, i) => {
    const cb = card.querySelector(".step-checkbox");
    if (!cb) return;
    cb.addEventListener("change", () => {
      const stepId = card.dataset.step;
      if (cb.checked) {
        completeStepCard(card);
      } else {
        delete state.completed[stepId];
        delete state.lapSeconds[stepId];
        focusIdx = i;
        saveState();
        renderUI();
      }
    });
  });

  // 5. One-Touch Keyboard Shortcuts (when not typing inside input/textarea)
  document.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (e.key === "Escape") {
      stopSpeaking();
      return;
    }
    if (e.code === "Space") {
      e.preventDefault();
      if (intervalId) stopTimer();
      else startTimer();
    } else if (e.key.toLowerCase() === "r") {
      const card = stepCards[focusIdx];
      if (card) speakText(card.innerText || "", card);
    } else if (e.key.toLowerCase() === "n") {
      const card = stepCards[focusIdx];
      if (card) completeStepCard(card);
    } else if (e.key.toLowerCase() === "c") {
      const firstCopyBtn = document.querySelector("[data-copy-target]");
      if (firstCopyBtn) copyTargetById(firstCopyBtn.getAttribute("data-copy-target"));
    } else if (e.key.toLowerCase() === "f" && focusBtn) {
      focusBtn.click();
    }
  });

  syncFocusIndexToFirstPending();
  renderUI();
})();
