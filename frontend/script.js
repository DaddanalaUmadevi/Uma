const form = document.querySelector("#task-form");
const taskInput = document.querySelector("#task-input");
const runButton = document.querySelector("#run-button");
const activePanel = document.querySelector("#active-task");
const historyList = document.querySelector("#history-list");
const charCount = document.querySelector("#char-count");
let activeTaskId = null;
let pollTimer = null;
let latestResult = "";

const statusLabels = {
  queued: "Queued",
  planning: "Planning",
  executing: "Executing",
  reviewing: "Reviewing",
  awaiting_approval: "Awaiting approval",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Declined",
};

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      // Keep the HTTP status message when the server does not return JSON.
    }
    throw new Error(detail);
  }
  return response.json();
}

function showError(message) {
  const error = document.querySelector("#error-message");
  error.textContent = message;
  error.classList.remove("hidden");
}

function clearError() {
  document.querySelector("#error-message").classList.add("hidden");
}

function formatDate(value) {
  return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

function updateProgress(task) {
  const progress = task.progress || 0;
  document.querySelector("#progress-bar").style.width = `${progress}%`;
  document.querySelector("#progress-value").textContent = `${progress}%`;
  document.querySelector("#progress-label").textContent = task.status === "completed"
    ? "All stages complete"
    : task.status === "awaiting_approval"
      ? "Waiting for your approval"
      : task.status === "failed" || task.status === "cancelled"
        ? statusLabels[task.status]
        : statusLabels[task.status] || "Working";

  const status = document.querySelector("#task-status");
  status.textContent = statusLabels[task.status] || task.status;
  status.className = `status-pill ${task.status === "completed" ? "complete" : ""} ${["failed", "cancelled"].includes(task.status) ? task.status : ""}`;
  document.querySelector("#demo-banner").classList.toggle("hidden", !task.demo_mode);

  const approvalBox = document.querySelector("#approval-box");
  approvalBox.classList.toggle("hidden", task.status !== "awaiting_approval");
  document.querySelector("#approve-button").disabled = task.status !== "awaiting_approval";
  document.querySelector("#reject-button").disabled = task.status !== "awaiting_approval";

  const planSection = document.querySelector("#plan-section");
  if (task.plan?.length) {
    planSection.classList.remove("hidden");
    const list = document.querySelector("#plan-list");
    list.replaceChildren(...task.plan.map((step) => {
      const item = document.createElement("li");
      item.textContent = step;
      return item;
    }));
  }

  const resultSection = document.querySelector("#result-section");
  if (task.result) {
    latestResult = task.result;
    document.querySelector("#result-text").textContent = task.result;
    resultSection.classList.remove("hidden");
  }
  if (task.error) showError(task.error);
}

function setBusy(isBusy) {
  runButton.disabled = isBusy;
  runButton.innerHTML = isBusy
    ? '<span class="spinner" aria-hidden="true"></span> Running agent...'
    : '<span aria-hidden="true">✦</span> Run agent';
}

async function refreshTask(taskId) {
  try {
    const task = await api(`/tasks/${encodeURIComponent(taskId)}`);
    activeTaskId = task.id;
    document.querySelector("#active-title").textContent = task.task;
    updateProgress(task);
    const finished = ["completed", "failed", "cancelled", "awaiting_approval"].includes(task.status);
    setBusy(!finished);
    if (finished && pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
    if (["completed", "failed", "cancelled"].includes(task.status)) await loadHistory();
  } catch (error) {
    showError(error.message);
    setBusy(false);
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function loadHistory() {
  try {
    const tasks = await api("/history?limit=20");
    if (!tasks.length) {
      historyList.innerHTML = '<div class="empty-state">Your recent tasks will appear here.</div>';
      return;
    }
    historyList.replaceChildren(...tasks.map((task) => {
      const row = document.createElement("div");
      row.className = "history-row";
      const icon = document.createElement("span");
      icon.className = "history-icon";
      icon.textContent = "✦";
      icon.setAttribute("aria-hidden", "true");
      const copy = document.createElement("div");
      copy.className = "history-copy";
      const title = document.createElement("strong");
      title.textContent = task.task;
      title.title = task.task;
      const date = document.createElement("span");
      date.textContent = formatDate(task.created_at);
      copy.append(title, date);
      const state = document.createElement("span");
      state.className = `history-status ${task.status}`;
      state.textContent = statusLabels[task.status] || task.status;
      row.append(icon, copy, state);
      row.addEventListener("click", () => {
        activePanel.classList.remove("hidden");
        activeTaskId = task.id;
        latestResult = task.result || "";
        document.querySelector("#active-title").textContent = task.task;
        clearError();
        updateProgress(task);
        window.scrollTo({ top: activePanel.offsetTop - 20, behavior: "smooth" });
        if (pollTimer) clearInterval(pollTimer);
        if (!["completed", "failed", "cancelled", "awaiting_approval"].includes(task.status)) {
          setBusy(true);
          pollTimer = setInterval(() => refreshTask(task.id), 1500);
        } else {
          setBusy(false);
        }
      });
      row.setAttribute("role", "button");
      row.setAttribute("tabindex", "0");
      row.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          row.click();
        }
      });
      return row;
    }));
  } catch (error) {
    historyList.innerHTML = "";
    const message = document.createElement("div");
    message.className = "empty-state";
    message.textContent = `Could not load task history: ${error.message}`;
    historyList.append(message);
  }
}

taskInput.addEventListener("input", () => {
  charCount.textContent = `${taskInput.value.length} / 5000`;
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();
  const task = taskInput.value.trim();
  if (!task) {
    showError("Enter a task before running the agent.");
    return;
  }
  setBusy(true);
  activePanel.classList.remove("hidden");
  document.querySelector("#active-title").textContent = task;
  document.querySelector("#plan-section").classList.add("hidden");
  document.querySelector("#result-section").classList.add("hidden");
  document.querySelector("#approval-box").classList.add("hidden");
  document.querySelector("#demo-banner").classList.add("hidden");
  document.querySelector("#progress-bar").style.width = "0%";
  document.querySelector("#progress-value").textContent = "0%";
  document.querySelector("#progress-label").textContent = "Starting agent";
  latestResult = "";
  try {
    const created = await api("/tasks", {
      method: "POST",
      body: JSON.stringify({ task }),
    });
    activeTaskId = created.id;
    await refreshTask(created.id);
    if (!["completed", "failed", "cancelled", "awaiting_approval"].includes(created.status)) {
      if (pollTimer) clearInterval(pollTimer);
      pollTimer = setInterval(() => refreshTask(created.id), 1500);
    }
    await loadHistory();
  } catch (error) {
    setBusy(false);
    showError(error.message);
  }
});

async function decideApproval(approved) {
  if (!activeTaskId) return;
  clearError();
  document.querySelector("#approve-button").disabled = true;
  document.querySelector("#reject-button").disabled = true;
  try {
    const response = await api(`/tasks/${encodeURIComponent(activeTaskId)}/approval`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    });
    if (approved) {
      setBusy(true);
      if (pollTimer) clearInterval(pollTimer);
      pollTimer = setInterval(() => refreshTask(activeTaskId), 1500);
    } else {
      setBusy(false);
    }
    updateProgress(response);
    await loadHistory();
  } catch (error) {
    showError(error.message);
    document.querySelector("#approve-button").disabled = false;
    document.querySelector("#reject-button").disabled = false;
  }
}

document.querySelector("#approve-button").addEventListener("click", () => decideApproval(true));
document.querySelector("#reject-button").addEventListener("click", () => decideApproval(false));
document.querySelector("#download-button").addEventListener("click", () => {
  if (!latestResult) return;
  const blob = new Blob([latestResult], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `autonomous-ai-result-${activeTaskId || "task"}.txt`;
  link.click();
  URL.revokeObjectURL(url);
});
document.querySelector("#refresh-history").addEventListener("click", loadHistory);

loadHistory();
