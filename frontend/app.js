// Application state kept in memory during the active session
const state = {
  user: null,
  authMode: "login",
  session: null,
  currentIndex: 0,
  isSubmitting: false,
  lastRetryAction: null,
  jdDifficulty: "Medium",
  jdSkills: [],
};

// DOM elements
const authView = document.getElementById("auth-view");
const authTabLogin = document.getElementById("auth-tab-login");
const authTabSignup = document.getElementById("auth-tab-signup");
const authTitle = document.getElementById("auth-title");
const authSubtitle = document.getElementById("auth-subtitle");
const authForm = document.getElementById("auth-form");
const authNameGroup = document.getElementById("auth-name-group");
const authNameInput = document.getElementById("auth-name");
const authEmailInput = document.getElementById("auth-email");
const authPasswordInput = document.getElementById("auth-password");
const authSubmitBtn = document.getElementById("auth-submit-btn");

const userBar = document.getElementById("user-bar");
const userGreeting = document.getElementById("user-greeting");
const logoutBtn = document.getElementById("logout-btn");
const mainNav = document.getElementById("main-nav");

const setupView = document.getElementById("setup-view");
const quizView = document.getElementById("quiz-view");
const summaryView = document.getElementById("summary-view");
const historyView = document.getElementById("history-view");

const navPracticeBtn = document.getElementById("nav-practice-btn");
const navHistoryBtn = document.getElementById("nav-history-btn");

const statTotalSessions = document.getElementById("stat-total-sessions");
const statCompletedSessions = document.getElementById("stat-completed-sessions");
const statAvgScore = document.getElementById("stat-avg-score");
const topicStatsList = document.getElementById("topic-stats-list");
const dashboardWeakAreas = document.getElementById("dashboard-weak-areas");
const historyList = document.getElementById("history-list");

const setupForm = document.getElementById("setup-form");
const topicSelect = document.getElementById("topic-select");
const difficultySelect = document.getElementById("difficulty-select");
const numQuestionsInput = document.getElementById("num-questions-input");
const topicCards = document.querySelectorAll(".topic-card");
const difficultyPills = document.querySelectorAll(".pill-btn:not(.jd-pill)");

const modeTopicBtn = document.getElementById("mode-topic-btn");
const modeJdBtn = document.getElementById("mode-jd-btn");
const jdPanel = document.getElementById("jd-panel");
const jdTextarea = document.getElementById("jd-textarea");
const jdCharCount = document.getElementById("jd-char-count");
const jdValidation = document.getElementById("jd-validation");
const jdDifficultyPills = document.querySelectorAll(".jd-pill");
const extractSkillsBtn = document.getElementById("extract-skills-btn");
const jdSkillsStep = document.getElementById("jd-skills-step");
const jdJobTitleInput = document.getElementById("jd-job-title");
const jdSkillsList = document.getElementById("jd-skills-list");
const startJdTestBtn = document.getElementById("start-jd-test-btn");

const themeToggleBtn = document.getElementById("theme-toggle-btn");
const themeIconSun = document.getElementById("theme-icon-sun");
const themeIconMoon = document.getElementById("theme-icon-moon");

const quizQuestionCard = quizView.querySelector(".card");
const progressLabel = document.getElementById("progress-label");
const progressBarFill = document.getElementById("progress-bar-fill");
const progressTrack = document.querySelector(".progress-track");
const sessionTopicBadge = document.getElementById("session-topic-badge");
const sessionDifficultyBadge = document.getElementById("session-difficulty-badge");
const questionTypeBadge = document.getElementById("question-type-badge");
const questionTextEl = document.getElementById("question-text");
const answerInput = document.getElementById("answer-input");

const submitAnswerBtn = document.getElementById("submit-answer-btn");
const skipQuestionBtn = document.getElementById("skip-question-btn");
const finishCard = document.getElementById("finish-card");
const finishTestBtn = document.getElementById("finish-test-btn");
const newSessionBtn = document.getElementById("new-session-btn");

const summaryMeta = document.getElementById("summary-meta");
const summaryScore = document.getElementById("summary-score");
const summaryPercentage = document.getElementById("summary-percentage");
const scoreRingProgress = document.getElementById("score-ring-progress");
const weakAreasList = document.getElementById("weak-areas-list");
const summaryWeakChips = document.getElementById("summary-weak-chips");
const summaryWeakEmpty = document.getElementById("summary-weak-empty");
const practiceWeakResultBtn = document.getElementById("practice-weak-result-btn");
const summaryBreakdown = document.getElementById("summary-breakdown");

const dashboardWeakChips = document.getElementById("dashboard-weak-chips");
const dashboardWeakEmpty = document.getElementById("dashboard-weak-empty");
const practiceWeakDashboardBtn = document.getElementById("practice-weak-dashboard-btn");

const loadingOverlay = document.getElementById("loading-overlay");
const loadingText = document.getElementById("loading-text");
const errorBanner = document.getElementById("error-banner");
const errorMessage = document.getElementById("error-message");
const errorRetryBtn = document.getElementById("error-retry-btn");
const errorClose = document.getElementById("error-close");

function showLoading(message) {
  loadingText.textContent = message;
  loadingOverlay.classList.remove("hidden");
}

function hideLoading() {
  loadingOverlay.classList.add("hidden");
}

function showError(message, retryAction = null) {
  errorMessage.textContent = message;
  state.lastRetryAction = retryAction;
  errorRetryBtn.classList.toggle("hidden", !retryAction);
  errorBanner.classList.remove("hidden");
}

function hideError() {
  errorBanner.classList.add("hidden");
  state.lastRetryAction = null;
  errorRetryBtn.classList.add("hidden");
}

function showView(viewName) {
  authView.classList.add("hidden");
  setupView.classList.add("hidden");
  quizView.classList.add("hidden");
  summaryView.classList.add("hidden");
  historyView.classList.add("hidden");

  const isAuthenticated = Boolean(state.user);
  mainNav.classList.toggle("hidden", !isAuthenticated);
  userBar.classList.toggle("hidden", !isAuthenticated);

  navPracticeBtn.classList.toggle("active", viewName !== "history");
  navHistoryBtn.classList.toggle("active", viewName === "history");

  if (viewName === "auth") authView.classList.remove("hidden");
  if (viewName === "setup") setupView.classList.remove("hidden");
  if (viewName === "quiz") quizView.classList.remove("hidden");
  if (viewName === "summary") summaryView.classList.remove("hidden");
  if (viewName === "history") historyView.classList.remove("hidden");
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    throw new Error("Received an unexpected response from the server.");
  }

  if (response.status === 401 && !url.startsWith("/api/auth/")) {
    state.user = null;
    state.session = null;
    showView("auth");
    throw new Error(data?.detail || "Please log in to continue.");
  }

  if (!response.ok) {
    throw new Error(data?.detail || `Request failed (${response.status}).`);
  }

  return data;
}

function renderList(ulElement, items, emptyFallback) {
  ulElement.innerHTML = "";
  if (!items || items.length === 0) {
    const li = document.createElement("li");
    li.textContent = emptyFallback;
    ulElement.appendChild(li);
    return;
  }
  items.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    ulElement.appendChild(li);
  });
}

function renderCurrentQuestion() {
  const session = state.session;
  const question = session.questions[state.currentIndex];

  quizQuestionCard.classList.remove("hidden");
  finishCard.classList.add("hidden");

  progressLabel.textContent = `Question ${state.currentIndex + 1} of ${session.questions.length}`;
  const pct = Math.round(((state.currentIndex + 1) / session.questions.length) * 100);
  if (progressBarFill) progressBarFill.style.width = `${pct}%`;
  if (progressTrack) progressTrack.setAttribute("aria-valuenow", String(pct));

  sessionTopicBadge.textContent = session.job_title ? session.job_title : session.topic;
  sessionDifficultyBadge.textContent = session.difficulty;
  questionTypeBadge.textContent = question.question_type;
  questionTextEl.textContent = question.question_text;

  answerInput.value = "";
  answerInput.disabled = false;
  answerInput.classList.toggle("code-mode", question.question_type === "coding");
  answerInput.placeholder =
    question.question_type === "coding"
      ? "Write your code solution here (evaluated after you finish the test)..."
      : "Type your answer here (leave empty or click Skip to skip)...";

  submitAnswerBtn.disabled = false;
  skipQuestionBtn.disabled = false;
}

function showFinishCard() {
  quizQuestionCard.classList.add("hidden");
  finishCard.classList.remove("hidden");
  finishTestBtn.disabled = false;
}

function createBreakdownSection(titleText, contentNode) {
  const sec = document.createElement("div");
  sec.className = "breakdown-section";
  const h5 = document.createElement("h5");
  h5.textContent = titleText;
  sec.appendChild(h5);
  sec.appendChild(contentNode);
  return sec;
}

function renderSummary(summary) {
  summaryMeta.textContent = `${summary.topic} • ${summary.difficulty} • ${summary.num_questions} Questions`;
  summaryScore.textContent = `${summary.total_score} / ${summary.max_score}`;
  summaryPercentage.textContent = `${summary.percentage}%`;

  if (scoreRingProgress) {
    const circumference = 2 * Math.PI * 52;
    const clamped = Math.max(0, Math.min(100, summary.percentage));
    const offset = circumference - (clamped / 100) * circumference;
    scoreRingProgress.style.strokeDashoffset = String(offset);
    if (clamped >= 70) scoreRingProgress.style.stroke = "var(--success)";
    else if (clamped >= 40) scoreRingProgress.style.stroke = "var(--warning)";
    else scoreRingProgress.style.stroke = "var(--primary)";
  }

  renderList(weakAreasList, summary.weak_areas, "Great job! No major weak areas detected.");

  summaryWeakChips.innerHTML = "";
  const weakSubs = summary.weak_sub_concepts || [];
  if (weakSubs.length === 0) {
    summaryWeakEmpty.classList.remove("hidden");
    practiceWeakResultBtn.classList.add("hidden");
  } else {
    summaryWeakEmpty.classList.add("hidden");
    practiceWeakResultBtn.classList.remove("hidden");
    practiceWeakResultBtn.onclick = () => startWeakTopicsPractice(summary.session_id);
    weakSubs.forEach((sc) => {
      const chip = document.createElement("span");
      chip.className = "weak-chip";
      chip.textContent = sc;
      summaryWeakChips.appendChild(chip);
    });
  }

  summaryBreakdown.innerHTML = "";
  summary.questions.forEach((q, idx) => {
    const item = document.createElement("details");
    item.className = "breakdown-item";
    if (idx === 0) item.open = true;

    const summaryEl = document.createElement("summary");
    summaryEl.className = "breakdown-summary";

    const left = document.createElement("div");
    left.className = "breakdown-summary-left";

    const title = document.createElement("span");
    const subTag = q.sub_concept ? ` • ${q.sub_concept}` : "";
    title.textContent = `Q${q.question_order} (${q.question_type.toUpperCase()})${subTag}`;

    const scorePill = document.createElement("span");
    scorePill.className = "score-pill";
    if (q.is_skipped) {
      scorePill.classList.add("mid");
      scorePill.textContent = "Skipped (0 / 10)";
    } else {
      scorePill.textContent = `${q.score} / 10`;
      if (q.score >= 7) scorePill.classList.add("good");
      else if (q.score >= 4) scorePill.classList.add("mid");
      else scorePill.classList.add("low");
    }

    left.appendChild(title);
    left.appendChild(scorePill);

    const chevron = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    chevron.setAttribute("viewBox", "0 0 24 24");
    chevron.setAttribute("fill", "none");
    chevron.setAttribute("stroke", "currentColor");
    chevron.setAttribute("stroke-width", "2");
    chevron.setAttribute("class", "chevron-icon");
    chevron.innerHTML = '<polyline points="6 9 12 15 18 9"></polyline>';

    summaryEl.appendChild(left);
    summaryEl.appendChild(chevron);

    const body = document.createElement("div");
    body.className = "breakdown-body";

    const qText = document.createElement("p");
    qText.className = "breakdown-question";
    qText.textContent = q.question_text;
    body.appendChild(qText);

    // My Answer
    let myAnswerNode;
    if (q.is_skipped) {
      myAnswerNode = document.createElement("p");
      myAnswerNode.className = "skipped-note";
      myAnswerNode.textContent = "Skipped (no answer submitted)";
    } else {
      myAnswerNode = document.createElement("pre");
      myAnswerNode.className = "user-answer-box";
      myAnswerNode.textContent = q.user_answer;
    }
    body.appendChild(createBreakdownSection("My Answer", myAnswerNode));

    // Missing Points
    const missingUl = document.createElement("ul");
    renderList(missingUl, q.what_was_missing, "Nothing major missing!");
    body.appendChild(createBreakdownSection("Missing Points", missingUl));

    // Model Answer
    const modelPre = document.createElement("pre");
    modelPre.className = "model-answer";
    modelPre.textContent = q.model_answer;
    body.appendChild(createBreakdownSection("Model Answer", modelPre));

    // Improvement Tips
    const tipsUl = document.createElement("ul");
    renderList(tipsUl, q.improvement_tips, "Keep practicing!");
    body.appendChild(createBreakdownSection("Improvement Tips", tipsUl));

    item.appendChild(summaryEl);
    item.appendChild(body);
    summaryBreakdown.appendChild(item);
  });

  showView("summary");
}

// Theme initialization & toggle
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("theme", theme);
  const isDark = theme === "dark";
  themeIconSun.classList.toggle("hidden", !isDark);
  themeIconMoon.classList.toggle("hidden", isDark);
}

applyTheme(localStorage.getItem("theme") || "light");

themeToggleBtn.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  applyTheme(current === "dark" ? "light" : "dark");
});

// Home screen topic cards & difficulty pills
topicCards.forEach((card) => {
  card.addEventListener("click", () => {
    topicCards.forEach((c) => {
      c.classList.remove("active");
      c.setAttribute("aria-checked", "false");
    });
    card.classList.add("active");
    card.setAttribute("aria-checked", "true");
    topicSelect.value = card.dataset.topic;
  });
});

difficultyPills.forEach((pill) => {
  pill.addEventListener("click", () => {
    difficultyPills.forEach((p) => {
      p.classList.remove("active");
      p.setAttribute("aria-checked", "false");
    });
    pill.classList.add("active");
    pill.setAttribute("aria-checked", "true");
    difficultySelect.value = pill.dataset.difficulty;
  });
});

// Event listeners
errorClose.addEventListener("click", hideError);
errorRetryBtn.addEventListener("click", () => {
  if (state.lastRetryAction) {
    const action = state.lastRetryAction;
    hideError();
    action();
  }
});

setupForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.isSubmitting) return;
  hideError();

  const startBtn = setupForm.querySelector('button[type="submit"]');
  const payload = {
    topic: topicSelect.value,
    difficulty: difficultySelect.value,
    num_questions: Number(numQuestionsInput.value),
  };

  state.isSubmitting = true;
  if (startBtn) startBtn.disabled = true;
  showLoading("Generating interview questions with AI...");
  try {
    state.session = await apiRequest("/api/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.currentIndex = 0;
    renderCurrentQuestion();
    showView("quiz");
  } catch (err) {
    showError(err.message);
  } finally {
    state.isSubmitting = false;
    if (startBtn) startBtn.disabled = false;
    hideLoading();
  }
});

async function saveAndAdvance(skip) {
  if (state.isSubmitting) return;
  hideError();

  const userAnswer = answerInput.value.trim();
  const effectiveSkip = skip || !userAnswer;
  const question = state.session.questions[state.currentIndex];

  state.isSubmitting = true;
  submitAnswerBtn.disabled = true;
  skipQuestionBtn.disabled = true;
  showLoading("Saving your answer...");

  try {
    await apiRequest(
      `/api/sessions/${state.session.id}/questions/${question.id}/answer`,
      {
        method: "POST",
        body: JSON.stringify({
          user_answer: effectiveSkip ? "" : userAnswer,
          skip: effectiveSkip,
        }),
      }
    );

    if (state.currentIndex < state.session.questions.length - 1) {
      state.currentIndex += 1;
      renderCurrentQuestion();
    } else {
      showFinishCard();
    }
  } catch (err) {
    showError(err.message, () => saveAndAdvance(skip));
  } finally {
    state.isSubmitting = false;
    submitAnswerBtn.disabled = false;
    skipQuestionBtn.disabled = false;
    hideLoading();
  }
}

async function evaluateRemainingAndFinish() {
  if (state.isSubmitting) return;
  hideError();

  state.isSubmitting = true;
  finishTestBtn.disabled = true;

  const total = state.session.questions.length;
  showLoading(`Evaluating answers... (0 / ${total} completed)`);

  try {
    let remaining = total;
    while (remaining > 0) {
      const progress = await apiRequest(`/api/sessions/${state.session.id}/evaluate-batch`, {
        method: "POST",
        body: JSON.stringify({ batch_size: 3 }),
      });
      remaining = progress.remaining_count;
      const done = progress.total_questions - remaining;
      showLoading(`Evaluating answers... (${done} / ${progress.total_questions} completed)`);
      if (progress.evaluated_count === 0 && remaining === 0) break;
    }

    showLoading("Preparing your final summary...");
    const summary = await apiRequest(`/api/sessions/${state.session.id}/summary`);
    renderSummary(summary);
  } catch (err) {
    // All saved answers and already-completed batches remain in SQLite; Retry evaluates only remaining
    showError(err.message, evaluateRemainingAndFinish);
  } finally {
    state.isSubmitting = false;
    finishTestBtn.disabled = false;
    hideLoading();
  }
}

submitAnswerBtn.addEventListener("click", () => saveAndAdvance(false));
skipQuestionBtn.addEventListener("click", () => saveAndAdvance(true));
finishTestBtn.addEventListener("click", evaluateRemainingAndFinish);

newSessionBtn.addEventListener("click", () => {
  hideError();
  state.session = null;
  state.currentIndex = 0;
  showView("setup");
});

async function loadHistoryAndDashboard() {
  hideError();
  showLoading("Loading your history and stats...");
  try {
    const [stats, sessions] = await Promise.all([
      apiRequest("/api/dashboard/stats"),
      apiRequest("/api/sessions"),
    ]);
    renderDashboard(stats, sessions);
    showView("history");
  } catch (err) {
    showError(err.message);
  } finally {
    hideLoading();
  }
}

function renderDashboard(stats, sessions) {
  statTotalSessions.textContent = stats.total_sessions;
  statCompletedSessions.textContent = stats.completed_sessions;
  statAvgScore.textContent = `${stats.average_percentage}%`;

  topicStatsList.innerHTML = "";
  if (!stats.topic_stats || stats.topic_stats.length === 0) {
    topicStatsList.innerHTML = '<p class="empty-state">Complete a session to see topic averages.</p>';
  } else {
    stats.topic_stats.forEach((t) => {
      const row = document.createElement("div");
      row.className = "topic-stat-row";
      row.innerHTML = `<strong>${t.topic}</strong><span>${t.average_percentage}% avg (${t.sessions_count} session${t.sessions_count === 1 ? "" : "s"})</span>`;
      topicStatsList.appendChild(row);
    });
  }

  renderList(dashboardWeakAreas, stats.recent_weak_areas, "No weak areas recorded yet.");

  dashboardWeakChips.innerHTML = "";
  const weakSubs = stats.weak_sub_concepts || [];
  if (weakSubs.length === 0) {
    dashboardWeakEmpty.classList.remove("hidden");
    practiceWeakDashboardBtn.classList.add("hidden");
  } else {
    dashboardWeakEmpty.classList.add("hidden");
    practiceWeakDashboardBtn.classList.remove("hidden");
    weakSubs.forEach((w) => {
      const chip = document.createElement("span");
      chip.className = "weak-chip";
      chip.innerHTML = `${w.sub_concept} <span class="weak-chip-score">${w.lowest_score}/10</span>`;
      chip.title = `${w.topic} (${w.occurrences}x below 6/10)`;
      dashboardWeakChips.appendChild(chip);
    });
  }

  historyList.innerHTML = "";
  if (!sessions || sessions.length === 0) {
    historyList.innerHTML = `
      <div class="empty-box">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
          <polyline points="14 2 14 8 20 8"></polyline>
          <line x1="16" y1="13" x2="8" y2="13"></line>
          <line x1="16" y1="17" x2="8" y2="17"></line>
        </svg>
        <p>No practice sessions yet. Start your first test in the Practice tab!</p>
      </div>`;
    return;
  }

  sessions.forEach((s) => {
    const item = document.createElement("div");
    item.className = "history-item";

    const info = document.createElement("div");
    info.className = "history-info";

    const title = document.createElement("h3");
    const scoreText =
      s.status === "completed" && s.total_score !== null
        ? `${s.total_score} / ${s.max_score}`
        : "In Progress";
    const displayTopic = s.job_title ? `${s.job_title} (JD)` : s.topic;
    title.textContent = `${displayTopic} (${s.difficulty}) — ${scoreText}`;

    const meta = document.createElement("p");
    meta.className = "history-meta";
    meta.textContent = `${s.num_questions} questions • Started ${s.created_at}`;

    info.appendChild(title);
    info.appendChild(meta);

    const actions = document.createElement("div");
    actions.className = "history-actions";

    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "btn btn-secondary";
    openBtn.textContent = s.status === "completed" ? "View Summary" : "Resume";
    openBtn.addEventListener("click", () => openSavedSession(s));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", () => deleteSavedSession(s.id));

    actions.appendChild(openBtn);
    actions.appendChild(delBtn);

    item.appendChild(info);
    item.appendChild(actions);
    historyList.appendChild(item);
  });
}

async function openSavedSession(sessionMeta) {
  hideError();
  if (sessionMeta.status === "completed") {
    showLoading("Loading session summary...");
    try {
      const summary = await apiRequest(`/api/sessions/${sessionMeta.id}/summary`);
      renderSummary(summary);
    } catch (err) {
      showError(err.message);
    } finally {
      hideLoading();
    }
    return;
  }

  showLoading("Resuming your session...");
  try {
    const fullSession = await apiRequest(`/api/sessions/${sessionMeta.id}`);
    state.session = fullSession;
    const firstUnanswered = fullSession.questions.findIndex((q) => !q.is_answered && !q.is_skipped);
    showView("quiz");
    if (firstUnanswered === -1) {
      showFinishCard();
    } else {
      state.currentIndex = firstUnanswered;
      renderCurrentQuestion();
    }
  } catch (err) {
    showError(err.message);
  } finally {
    hideLoading();
  }
}

async function deleteSavedSession(sessionId) {
  hideError();
  showLoading("Deleting session...");
  try {
    const response = await fetch(`/api/sessions/${sessionId}`, {
      method: "DELETE",
      credentials: "same-origin",
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data?.detail || "Could not delete session.");
    }
    await loadHistoryAndDashboard();
  } catch (err) {
    showError(err.message);
    hideLoading();
  }
}

function setAuthMode(mode) {
  state.authMode = mode;
  const isSignup = mode === "signup";
  authTabLogin.classList.toggle("active", !isSignup);
  authTabSignup.classList.toggle("active", isSignup);
  authTabLogin.setAttribute("aria-selected", String(!isSignup));
  authTabSignup.setAttribute("aria-selected", String(isSignup));
  authNameGroup.classList.toggle("hidden", !isSignup);
  authNameInput.required = isSignup;
  authTitle.textContent = isSignup ? "Create Your Account" : "Welcome Back";
  authSubtitle.textContent = isSignup
    ? "Sign up to save your interview tests and track weak topics."
    : "Log in to access your tests, scores, and weak topics.";
  authSubmitBtn.textContent = isSignup ? "Sign Up" : "Log In";
  authPasswordInput.setAttribute("autocomplete", isSignup ? "new-password" : "current-password");
}

authTabLogin.addEventListener("click", () => setAuthMode("login"));
authTabSignup.addEventListener("click", () => setAuthMode("signup"));

authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.isSubmitting) return;
  hideError();

  const isSignup = state.authMode === "signup";
  const endpoint = isSignup ? "/api/auth/signup" : "/api/auth/login";
  const payload = isSignup
    ? {
        name: authNameInput.value.trim(),
        email: authEmailInput.value.trim(),
        password: authPasswordInput.value,
      }
    : {
        email: authEmailInput.value.trim(),
        password: authPasswordInput.value,
      };

  state.isSubmitting = true;
  authSubmitBtn.disabled = true;
  showLoading(isSignup ? "Creating your account..." : "Logging in...");
  try {
    state.user = await apiRequest(endpoint, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    userGreeting.textContent = `Hi, ${state.user.name}`;
    authPasswordInput.value = "";
    showView("setup");
  } catch (err) {
    showError(err.message);
  } finally {
    state.isSubmitting = false;
    authSubmitBtn.disabled = false;
    hideLoading();
  }
});

logoutBtn.addEventListener("click", async () => {
  hideError();
  try {
    await apiRequest("/api/auth/logout", { method: "POST" });
  } catch {
    // Ignore logout errors and clear client state
  }
  state.user = null;
  state.session = null;
  state.currentIndex = 0;
  showView("auth");
});

async function initAuth() {
  try {
    state.user = await apiRequest("/api/auth/me");
    userGreeting.textContent = `Hi, ${state.user.name}`;
    showView("setup");
  } catch {
    state.user = null;
    showView("auth");
  }
}

initAuth();

navPracticeBtn.addEventListener("click", () => {
  hideError();
  showView(state.session ? "quiz" : "setup");
});

navHistoryBtn.addEventListener("click", loadHistoryAndDashboard);
practiceWeakDashboardBtn.addEventListener("click", () => startWeakTopicsPractice(null));

// Job Description Mode
function setSetupMode(mode) {
  const isJd = mode === "jd";
  modeTopicBtn.classList.toggle("active", !isJd);
  modeJdBtn.classList.toggle("active", isJd);
  modeTopicBtn.setAttribute("aria-selected", String(!isJd));
  modeJdBtn.setAttribute("aria-selected", String(isJd));
  setupForm.classList.toggle("hidden", isJd);
  jdPanel.classList.toggle("hidden", !isJd);
}

modeTopicBtn.addEventListener("click", () => setSetupMode("topic"));
modeJdBtn.addEventListener("click", () => setSetupMode("jd"));

jdTextarea.addEventListener("input", () => {
  jdCharCount.textContent = `${jdTextarea.value.length.toLocaleString()} / 6,000`;
  jdValidation.classList.add("hidden");
});

jdDifficultyPills.forEach((pill) => {
  pill.addEventListener("click", () => {
    jdDifficultyPills.forEach((p) => {
      p.classList.remove("active");
      p.setAttribute("aria-checked", "false");
    });
    pill.classList.add("active");
    pill.setAttribute("aria-checked", "true");
    state.jdDifficulty = pill.dataset.difficulty;
  });
});

function renderJdSkills() {
  jdSkillsList.innerHTML = "";
  state.jdSkills.forEach((skill, idx) => {
    const chip = document.createElement("span");
    chip.className = "skill-chip";

    const label = document.createElement("span");
    label.textContent = skill;

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "skill-remove-btn";
    removeBtn.setAttribute("aria-label", `Remove ${skill}`);
    removeBtn.innerHTML = "&times;";
    removeBtn.addEventListener("click", () => {
      state.jdSkills.splice(idx, 1);
      renderJdSkills();
    });

    chip.appendChild(label);
    chip.appendChild(removeBtn);
    jdSkillsList.appendChild(chip);
  });
  startJdTestBtn.disabled = state.jdSkills.length === 0;
}

extractSkillsBtn.addEventListener("click", async () => {
  if (state.isSubmitting) return;
  hideError();
  jdValidation.classList.add("hidden");

  const text = jdTextarea.value.trim();
  if (!text) {
    jdValidation.textContent = "Please paste a job description first.";
    jdValidation.classList.remove("hidden");
    return;
  }
  if (text.length < 50) {
    jdValidation.textContent = `Job description is too short (${text.length} chars). Please paste at least 50 characters.`;
    jdValidation.classList.remove("hidden");
    return;
  }
  if (text.length > 6000) {
    jdValidation.textContent = "Job description exceeds 6,000 characters.";
    jdValidation.classList.remove("hidden");
    return;
  }

  state.isSubmitting = true;
  extractSkillsBtn.disabled = true;
  showLoading("Extracting key skills from job description...");
  try {
    const extracted = await apiRequest("/api/sessions/jd/extract-skills", {
      method: "POST",
      body: JSON.stringify({ job_description: text }),
    });
    jdJobTitleInput.value = extracted.job_title;
    state.jdSkills = extracted.skills;
    renderJdSkills();
    jdSkillsStep.classList.remove("hidden");
  } catch (err) {
    showError(err.message);
  } finally {
    state.isSubmitting = false;
    extractSkillsBtn.disabled = false;
    hideLoading();
  }
});

startJdTestBtn.addEventListener("click", async () => {
  if (state.isSubmitting || state.jdSkills.length === 0) return;
  hideError();

  state.isSubmitting = true;
  startJdTestBtn.disabled = true;
  showLoading("Generating 10 tailored interview questions...");
  try {
    state.session = await apiRequest("/api/sessions/jd", {
      method: "POST",
      body: JSON.stringify({
        job_title: jdJobTitleInput.value.trim() || "Target Role",
        skills: state.jdSkills,
        difficulty: state.jdDifficulty,
        num_questions: 10,
      }),
    });
    state.currentIndex = 0;
    renderCurrentQuestion();
    showView("quiz");
  } catch (err) {
    showError(err.message);
  } finally {
    state.isSubmitting = false;
    startJdTestBtn.disabled = state.jdSkills.length === 0;
    hideLoading();
  }
});

async function startWeakTopicsPractice(sessionId = null) {
  if (state.isSubmitting) return;
  hideError();

  state.isSubmitting = true;
  showLoading("Generating 5 questions focused on your weak sub-concepts...");
  try {
    state.session = await apiRequest("/api/sessions/practice-weak", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    });
    state.currentIndex = 0;
    renderCurrentQuestion();
    showView("quiz");
  } catch (err) {
    showError(err.message);
  } finally {
    state.isSubmitting = false;
    hideLoading();
  }
}
