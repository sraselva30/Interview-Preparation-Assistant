// Application state kept in memory during the active session
const state = {
  session: null,
  currentIndex: 0,
  isSubmitting: false,
  lastRetryAction: null,
};

// DOM elements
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

const progressLabel = document.getElementById("progress-label");
const sessionTopicBadge = document.getElementById("session-topic-badge");
const sessionDifficultyBadge = document.getElementById("session-difficulty-badge");
const questionTypeBadge = document.getElementById("question-type-badge");
const questionTextEl = document.getElementById("question-text");
const answerInput = document.getElementById("answer-input");
const inlineValidation = document.getElementById("inline-validation");

const submitAnswerBtn = document.getElementById("submit-answer-btn");
const skipQuestionBtn = document.getElementById("skip-question-btn");
const nextQuestionBtn = document.getElementById("next-question-btn");
const newSessionBtn = document.getElementById("new-session-btn");

const feedbackCard = document.getElementById("feedback-card");
const scoreBadge = document.getElementById("score-badge");
const correctList = document.getElementById("correct-list");
const missingList = document.getElementById("missing-list");
const modelAnswerBox = document.getElementById("model-answer-box");
const explanationText = document.getElementById("explanation-text");
const tipsList = document.getElementById("tips-list");

const summaryMeta = document.getElementById("summary-meta");
const summaryScore = document.getElementById("summary-score");
const summaryPercentage = document.getElementById("summary-percentage");
const weakAreasList = document.getElementById("weak-areas-list");
const summaryBreakdown = document.getElementById("summary-breakdown");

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
  setupView.classList.add("hidden");
  quizView.classList.add("hidden");
  summaryView.classList.add("hidden");
  historyView.classList.add("hidden");

  navPracticeBtn.classList.toggle("active", viewName !== "history");
  navHistoryBtn.classList.toggle("active", viewName === "history");

  if (viewName === "setup") setupView.classList.remove("hidden");
  if (viewName === "quiz") quizView.classList.remove("hidden");
  if (viewName === "summary") summaryView.classList.remove("hidden");
  if (viewName === "history") historyView.classList.remove("hidden");
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    throw new Error("Received an unexpected response from the server.");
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

  progressLabel.textContent = `Question ${state.currentIndex + 1} of ${session.questions.length}`;
  sessionTopicBadge.textContent = session.topic;
  sessionDifficultyBadge.textContent = session.difficulty;
  questionTypeBadge.textContent = question.question_type;
  questionTextEl.textContent = question.question_text;

  answerInput.value = "";
  answerInput.disabled = false;
  answerInput.classList.toggle("code-mode", question.question_type === "coding");
  answerInput.placeholder =
    question.question_type === "coding"
      ? "Write your code solution here (evaluated by review only)..."
      : "Type your explanation here...";

  inlineValidation.classList.add("hidden");
  submitAnswerBtn.disabled = false;
  skipQuestionBtn.disabled = false;
  feedbackCard.classList.add("hidden");
}

function renderFeedback(evaluation) {
  const score = evaluation.score;
  scoreBadge.textContent = `${score} / 10`;
  scoreBadge.className = "score-pill";
  if (score >= 7) scoreBadge.classList.add("good");
  else if (score >= 4) scoreBadge.classList.add("mid");
  else scoreBadge.classList.add("low");

  renderList(correctList, evaluation.what_was_correct, "No correct points recorded.");
  renderList(missingList, evaluation.what_was_missing, "Nothing major missing!");
  modelAnswerBox.textContent = evaluation.model_answer;
  explanationText.textContent = evaluation.explanation;
  renderList(tipsList, evaluation.improvement_tips, "Keep practicing!");

  const isLast = state.currentIndex === state.session.questions.length - 1;
  nextQuestionBtn.textContent = isLast ? "View Summary" : "Next Question";

  answerInput.disabled = true;
  submitAnswerBtn.disabled = true;
  skipQuestionBtn.disabled = true;
  feedbackCard.classList.remove("hidden");
}

function renderSummary(summary) {
  summaryMeta.textContent = `${summary.topic} • ${summary.difficulty} • ${summary.num_questions} Questions`;
  summaryScore.textContent = `${summary.total_score} / ${summary.max_score}`;
  summaryPercentage.textContent = `${summary.percentage}%`;

  renderList(weakAreasList, summary.weak_areas, "Great job! No major weak areas detected.");

  summaryBreakdown.innerHTML = "";
  summary.questions.forEach((q) => {
    const item = document.createElement("div");
    item.className = "breakdown-item";

    const top = document.createElement("div");
    top.className = "breakdown-top";

    const title = document.createElement("span");
    title.textContent = `Q${q.question_order} (${q.question_type})${q.is_skipped ? " — Skipped" : ""}`;

    const score = document.createElement("span");
    score.textContent = `${q.score} / 10`;

    top.appendChild(title);
    top.appendChild(score);

    const text = document.createElement("p");
    text.textContent = q.question_text;

    item.appendChild(top);
    item.appendChild(text);
    summaryBreakdown.appendChild(item);
  });

  showView("summary");
}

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

async function handleSubmission(skip) {
  if (state.isSubmitting) return;
  hideError();
  inlineValidation.classList.add("hidden");

  const userAnswer = answerInput.value.trim();
  if (!skip && !userAnswer) {
    inlineValidation.textContent = "Please enter an answer before submitting, or click Skip Question.";
    inlineValidation.classList.remove("hidden");
    return;
  }

  const question = state.session.questions[state.currentIndex];
  state.isSubmitting = true;
  submitAnswerBtn.disabled = true;
  skipQuestionBtn.disabled = true;
  showLoading(skip ? "Generating model answer..." : "Evaluating your answer...");

  let succeeded = false;
  try {
    const evaluation = await apiRequest(
      `/api/sessions/${state.session.id}/questions/${question.id}/answer`,
      {
        method: "POST",
        body: JSON.stringify({ user_answer: userAnswer, skip }),
      }
    );
    succeeded = true;
    renderFeedback(evaluation);
  } catch (err) {
    // Keep the typed answer in the box and offer a Retry button
    showError(err.message, () => handleSubmission(skip));
  } finally {
    state.isSubmitting = false;
    if (!succeeded) {
      submitAnswerBtn.disabled = false;
      skipQuestionBtn.disabled = false;
    }
    hideLoading();
  }
}

submitAnswerBtn.addEventListener("click", () => handleSubmission(false));
skipQuestionBtn.addEventListener("click", () => handleSubmission(true));

nextQuestionBtn.addEventListener("click", async () => {
  hideError();
  const isLast = state.currentIndex === state.session.questions.length - 1;
  if (!isLast) {
    state.currentIndex += 1;
    renderCurrentQuestion();
    return;
  }

  showLoading("Calculating your final score and weak areas...");
  try {
    const summary = await apiRequest(`/api/sessions/${state.session.id}/summary`);
    renderSummary(summary);
  } catch (err) {
    showError(err.message);
  } finally {
    hideLoading();
  }
});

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

  historyList.innerHTML = "";
  if (!sessions || sessions.length === 0) {
    historyList.innerHTML = '<p class="empty-state">No practice sessions yet. Start one in the Practice tab!</p>';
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
    title.textContent = `${s.topic} (${s.difficulty}) — ${scoreText}`;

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
    if (firstUnanswered === -1) {
      const summary = await apiRequest(`/api/sessions/${sessionMeta.id}/summary`);
      renderSummary(summary);
    } else {
      state.currentIndex = firstUnanswered;
      renderCurrentQuestion();
      showView("quiz");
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
    const response = await fetch(`/api/sessions/${sessionId}`, { method: "DELETE" });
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

navPracticeBtn.addEventListener("click", () => {
  hideError();
  showView(state.session ? "quiz" : "setup");
});

navHistoryBtn.addEventListener("click", loadHistoryAndDashboard);
