const state = {
  lastPayload: null,
  toastTimer: null,
  serverConfig: null,
  settings: {
    apiBase: "",
    apiKey: "",
    model: "",
    timeout: 180,
    fallbackEnabled: true,
  },
};

const elements = {
  questionInput: document.querySelector("#questionInput"),
  pageQuestion: document.querySelector("#pageQuestion"),
  charCount: document.querySelector("#charCount"),
  sendButton: document.querySelector("#sendQuestion"),
  baselineMetrics: document.querySelector("#baselineMetrics"),
  oursMetrics: document.querySelector("#oursMetrics"),
  baselineAnswer: document.querySelector("#baselineAnswer"),
  oursAnswer: document.querySelector("#oursAnswer"),
  agentGrid: document.querySelector("#agentGrid"),
  agentSubtitle: document.querySelector("#agentSubtitle"),
  toast: document.querySelector("#toast"),
  settingsButton: document.querySelector("#settingsButton"),
  settingsPopover: document.querySelector("#settingsPopover"),
  settingsForm: document.querySelector("#settingsForm"),
  apiBaseInput: document.querySelector("#apiBaseInput"),
  apiKeyInput: document.querySelector("#apiKeyInput"),
  modelInput: document.querySelector("#modelInput"),
  modelOptions: document.querySelector("#modelOptions"),
  timeoutInput: document.querySelector("#timeoutInput"),
  fallbackEnabled: document.querySelector("#fallbackEnabled"),
  settingsStatus: document.querySelector("#settingsStatus"),
  testSettings: document.querySelector("#testSettings"),
  modelBadge: document.querySelector("#modelBadge"),
  clearInput: document.querySelector("#clearInput"),
  newChat: document.querySelector("#newChat"),
  exportChat: document.querySelector("#exportChat"),
  sessionState: document.querySelector("#sessionState"),
};

const SOON_TEXT = "系统正在完善，请稍后展示。";
const SETTINGS_KEY = "eduAgentsUiSettings";
const API_KEY_SESSION_KEY = "eduAgentsUiApiKey";

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  updateCounter();
  renderReadyState();
  loadServerConfig();
});

function bindEvents() {
  document.querySelectorAll(".js-soon").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      showToast(SOON_TEXT);
    });
  });

  elements.questionInput.addEventListener("input", updateCounter);
  elements.questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitQuestion();
    }
  });

  elements.sendButton.addEventListener("click", () => submitQuestion());
  elements.clearInput.addEventListener("click", () => {
    elements.questionInput.value = "";
    updateCounter();
    elements.questionInput.focus();
  });

  elements.newChat.addEventListener("click", () => {
    elements.questionInput.value = "";
    updateCounter();
    renderReadyState();
    elements.questionInput.focus();
  });

  elements.exportChat.addEventListener("click", exportLastPayload);
  elements.settingsButton.addEventListener("click", () => {
    elements.settingsPopover.hidden = !elements.settingsPopover.hidden;
    elements.settingsButton.setAttribute("aria-expanded", String(!elements.settingsPopover.hidden));
  });
  elements.settingsForm.addEventListener("submit", saveSettings);
  elements.testSettings.addEventListener("click", testSettings);

  document.addEventListener("click", (event) => {
    if (!elements.settingsPopover.hidden && !event.target.closest(".top-actions") && !event.target.closest("#settingsPopover")) {
      elements.settingsPopover.hidden = true;
      elements.settingsButton.setAttribute("aria-expanded", "false");
    }
  });
}

async function loadServerConfig() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    state.serverConfig = await response.json();
    state.settings = mergeSettings(state.serverConfig, readSavedSettings());
    applySettingsToForm();
    setSettingsStatus(
      state.serverConfig.hasApiKey ? "已读取本地 API.md，可直接使用。" : "未检测到本地 API Key，请手动填写。"
    );
  } catch (error) {
    state.settings = mergeSettings(null, readSavedSettings());
    applySettingsToForm();
    setSettingsStatus(`配置读取失败：${errorMessage(error)}`);
  }
  renderReadyState();
}

function readSavedSettings() {
  let saved = {};
  try {
    saved = JSON.parse(window.localStorage.getItem(SETTINGS_KEY) || "{}");
  } catch {
    saved = {};
  }
  return {
    apiBase: typeof saved.apiBase === "string" ? saved.apiBase : "",
    model: typeof saved.model === "string" ? saved.model : "",
    timeout: Number.isFinite(Number(saved.timeout)) ? Number(saved.timeout) : null,
    fallbackEnabled: typeof saved.fallbackEnabled === "boolean" ? saved.fallbackEnabled : true,
    apiKey: window.sessionStorage.getItem(API_KEY_SESSION_KEY) || "",
  };
}

function mergeSettings(serverConfig, saved) {
  return {
    apiBase: saved.apiBase || serverConfig?.apiBase || "",
    apiKey: saved.apiKey || "",
    model: saved.model || serverConfig?.model || "",
    timeout: saved.timeout || serverConfig?.timeout || 180,
    fallbackEnabled: saved.fallbackEnabled,
  };
}

function applySettingsToForm() {
  elements.apiBaseInput.value = state.settings.apiBase;
  elements.apiKeyInput.value = state.settings.apiKey;
  elements.modelInput.value = state.settings.model;
  elements.timeoutInput.value = String(state.settings.timeout || 180);
  elements.fallbackEnabled.checked = state.settings.fallbackEnabled;
  elements.apiKeyInput.placeholder = state.serverConfig?.hasApiKey ? "留空使用本地 API.md" : "请输入 API Key";
  renderModelOptions(state.serverConfig?.models || []);
  updateModelBadge();
}

function renderModelOptions(models) {
  elements.modelOptions.textContent = "";
  models.forEach((model) => {
    const option = document.createElement("option");
    option.value = model;
    elements.modelOptions.append(option);
  });
}

function collectSettings() {
  return {
    apiBase: elements.apiBaseInput.value.trim(),
    apiKey: elements.apiKeyInput.value.trim(),
    model: elements.modelInput.value.trim(),
    timeout: Number(elements.timeoutInput.value || state.serverConfig?.timeout || 180),
    fallbackEnabled: elements.fallbackEnabled.checked,
  };
}

function saveSettings(event) {
  event.preventDefault();
  state.settings = collectSettings();
  persistSettings(state.settings);
  applySettingsToForm();
  setSettingsStatus("配置已保存。");
  showToast("AI 配置已保存。");
}

function persistSettings(settings) {
  window.localStorage.setItem(
    SETTINGS_KEY,
    JSON.stringify({
      apiBase: settings.apiBase,
      model: settings.model,
      timeout: settings.timeout,
      fallbackEnabled: settings.fallbackEnabled,
    })
  );
  if (settings.apiKey) {
    window.sessionStorage.setItem(API_KEY_SESSION_KEY, settings.apiKey);
  } else {
    window.sessionStorage.removeItem(API_KEY_SESSION_KEY);
  }
}

async function testSettings() {
  state.settings = collectSettings();
  persistSettings(state.settings);
  setSettingsStatus("正在测试连接...");
  elements.testSettings.disabled = true;
  try {
    const response = await fetch("/api/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ settings: state.settings }),
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const payload = await response.json();
    if (!payload.ok) {
      throw new Error(payload.error || "连接失败");
    }
    setSettingsStatus(`连接正常：${payload.model}`);
    showToast("AI 连接测试通过。");
  } catch (error) {
    setSettingsStatus(`连接失败：${errorMessage(error)}`);
    showToast("AI 连接测试失败。");
  } finally {
    elements.testSettings.disabled = false;
    updateModelBadge();
  }
}

function setSettingsStatus(message) {
  elements.settingsStatus.textContent = message;
}

function updateModelBadge() {
  elements.modelBadge.textContent = currentModelLabel();
}

function currentModelLabel() {
  return state.settings.model || state.serverConfig?.model || "未配置";
}

async function submitQuestion() {
  const question = elements.questionInput.value.trim();
  if (!question) {
    showToast("请输入问题后再发送。");
    elements.questionInput.focus();
    return;
  }

  state.settings = collectSettings();
  persistSettings(state.settings);
  setLoading(true);
  setSessionState("真实调用中");
  renderPayload(pendingPayload(question));

  try {
    const response = await fetch("/api/answer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, settings: state.settings }),
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const payload = await response.json();
    renderPayload(payload);
    setSessionState(sessionLabelForMode(payload.mode));
    if (payload.mode === "simulated_fallback") {
      showToast("真实调用失败，已展示模拟兜底。");
    } else if (payload.mode === "live_error" && payload.error) {
      showToast("真实调用失败，请检查 AI 配置。");
    } else if (payload.mode === "partial") {
      showToast("Baseline 已完成，多智能体链路暂不可用。");
    }
  } catch (error) {
    renderPayload(clientErrorPayload(question, error));
    setSessionState("本地请求失败");
    showToast("本地 UI 服务请求失败。");
  } finally {
    setLoading(false);
  }
}

function renderPayload(payload) {
  state.lastPayload = payload;
  elements.pageQuestion.textContent = payload.question || "向 AI 导师提问";
  if (payload.model) {
    elements.modelBadge.textContent = payload.model;
  }
  renderMetrics(elements.baselineMetrics, payload.baseline?.metrics || []);
  renderMetrics(elements.oursMetrics, payload.ours?.metrics || []);
  renderBaseline(payload.baseline || {});
  renderOurs(payload.ours || {});
}

function sessionLabelForMode(mode) {
  if (mode === "live") {
    return "回答完成";
  }
  if (mode === "partial") {
    return "部分完成";
  }
  if (mode === "simulated_fallback") {
    return "模拟兜底";
  }
  return "真实调用失败";
}

function renderReadyState() {
  setSessionState("等待提问");
  renderPayload({
    question: "向 AI 导师提问",
    mode: "ready",
    baseline: {
      metrics: [
        { label: "链路", value: "Baseline" },
        { label: "状态", value: "待提问" },
        { label: "模型", value: currentModelLabel() },
      ],
      answer: "输入问题后，这里会展示直接调用基础模型得到的真实回答。",
      sections: [],
    },
    ours: {
      metrics: [
        { label: "链路", value: "多智能体" },
        { label: "状态", value: "待提问" },
        { label: "模型", value: currentModelLabel() },
      ],
      elapsed: "待开始",
      agents: [
        { name: "规划 Agent", duration: "-", status: "待开始", description: "等待问题输入后拆解学习困惑。" },
        { name: "检索 Agent", duration: "-", status: "待开始", description: "等待问题输入后检索视频知识库。" },
        { name: "回答 Agent", duration: "-", status: "待开始", description: "等待上下文后生成启发式回答。" },
        { name: "检查 Agent", duration: "-", status: "待开始", description: "等待回答后检查准确性与启发性。" },
      ],
      summary: "输入问题并发送后，这里会展示多智能体系统生成的真实回答。",
      details: [],
    },
  });
}

function renderMetrics(container, metrics) {
  container.textContent = "";
  metrics.forEach((metric) => {
    const item = document.createElement("span");
    item.className = "metric";
    item.append(document.createTextNode(metric.label || ""));
    const value = document.createElement("b");
    value.textContent = metric.value ?? "";
    item.append(value);
    container.append(item);
  });
}

function renderBaseline(data) {
  elements.baselineAnswer.textContent = "";
  if (data.answer) {
    const paragraph = document.createElement("p");
    paragraph.textContent = data.answer;
    elements.baselineAnswer.append(paragraph);
  }

  (data.sections || []).forEach((section) => {
    const title = document.createElement("h3");
    title.textContent = section.title || "";
    elements.baselineAnswer.append(title);

    if (section.bullets?.length) {
      const list = document.createElement("ul");
      section.bullets.forEach((item) => {
        const li = document.createElement("li");
        li.textContent = item;
        list.append(li);
      });
      elements.baselineAnswer.append(list);
    }

    if (section.body) {
      const body = document.createElement("p");
      body.textContent = section.body;
      elements.baselineAnswer.append(body);
    }
  });
}

function renderOurs(data) {
  elements.agentGrid.textContent = "";
  const agents = data.agents || [];
  const total = data.elapsed || estimateTotalDuration(agents);
  elements.agentSubtitle.textContent = `回答链路 · ${total}`;
  agents.forEach((agent) => elements.agentGrid.append(agentCard(agent)));

  elements.oursAnswer.textContent = "";
  const summaryTitle = document.createElement("h3");
  summaryTitle.textContent = "回答结果";
  elements.oursAnswer.append(summaryTitle);
  renderTextBlock(elements.oursAnswer, data.summary || data.answer || "");

  const details = data.details || [];
  if (details.length) {
    const detailTitle = document.createElement("h3");
    detailTitle.textContent = "链路说明";
    elements.oursAnswer.append(detailTitle);
    const steps = document.createElement("div");
    steps.className = "steps";
    details.forEach((detail, index) => {
      const step = document.createElement("div");
      step.className = "step";
      const number = document.createElement("span");
      number.className = "step-number";
      number.textContent = String(index + 1);
      const content = document.createElement("div");
      const title = document.createElement("h3");
      title.textContent = detail.title || "";
      const body = document.createElement("p");
      body.textContent = detail.body || "";
      content.append(title, body);
      step.append(number, content);
      steps.append(step);
    });
    elements.oursAnswer.append(steps);
  }
}

function agentCard(agent) {
  const card = document.createElement("div");
  card.className = "agent-card";
  card.innerHTML = `
    <div class="agent-head">
      <span class="agent-icon" aria-hidden="true">${agentIconSvg()}</span>
      <span class="agent-name"></span>
    </div>
    <div class="agent-status"><span></span><span></span></div>
    <p></p>
  `;
  card.querySelector(".agent-name").textContent = agent.name || "Agent";
  card.querySelector(".agent-status span:first-child").textContent = agent.status || "已完成";
  card.querySelector(".agent-status span:last-child").textContent = agent.duration || "";
  card.querySelector("p").textContent = agent.description || "";
  return card;
}

function agentIconSvg() {
  return '<svg viewBox="0 0 24 24"><path d="M7 7h10v10H7z"/><path d="M9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4"/></svg>';
}

function renderTextBlock(container, text) {
  String(text || "")
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean)
    .forEach((line) => {
      const paragraph = document.createElement("p");
      paragraph.textContent = line;
      container.append(paragraph);
    });
}

function estimateTotalDuration(agents) {
  const sum = agents.reduce((total, agent) => total + Number.parseFloat(agent.duration || "0"), 0);
  return `${Math.max(sum, 0.1).toFixed(1)} 秒`;
}

function updateCounter() {
  elements.charCount.textContent = String(elements.questionInput.value.length);
}

function setLoading(isLoading) {
  document.body.classList.toggle("loading", isLoading);
  elements.sendButton.disabled = isLoading;
}

function setSessionState(value) {
  elements.sessionState.textContent = value;
}

function showToast(message) {
  window.clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.hidden = false;
  state.toastTimer = window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 2200);
}

function errorMessage(error) {
  return error instanceof Error ? error.message : String(error || "unknown error");
}

function exportLastPayload() {
  if (!state.lastPayload || state.lastPayload.mode === "ready") {
    showToast("暂无可导出的问答结果。");
    return;
  }
  const blob = new Blob([JSON.stringify(state.lastPayload, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `edu-agents-${Date.now()}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

function clientErrorPayload(question, error) {
  const message = error instanceof Error ? error.message : String(error || "unknown error");
  return {
    question,
    mode: "client_error",
    error: message,
    baseline: {
      metrics: [
        { label: "调用状态", value: "失败" },
        { label: "链路", value: "Baseline" },
      ],
      answer: `本地 UI 服务请求失败：${message}`,
      sections: [
        {
          title: "处理建议",
          bullets: ["确认本地 UI 服务仍在运行。", "刷新页面后重试。", "如果服务已停止，请重新运行 python -m edu_agents ui。"],
        },
      ],
    },
    ours: {
      metrics: [
        { label: "调用状态", value: "失败" },
        { label: "链路", value: "多智能体" },
      ],
      agents: [
        { name: "规划 Agent", duration: "-", status: "未执行", description: "本地请求失败，未执行。" },
        { name: "检索 Agent", duration: "-", status: "未执行", description: "本地请求失败，未执行。" },
        { name: "回答 Agent", duration: "-", status: "未执行", description: "本地请求失败，未执行。" },
        { name: "检查 Agent", duration: "-", status: "未执行", description: "本地请求失败，未执行。" },
      ],
      elapsed: "调用失败",
      summary: `本地 UI 服务请求失败：${message}`,
      details: [
        { title: "为什么没有真实回答", body: "浏览器未能从本地 UI 服务拿到有效响应，因此没有执行 Baseline 或多智能体调用。" },
      ],
    },
  };
}

function pendingPayload(question) {
  return {
    question,
    mode: "pending",
    baseline: {
      metrics: [
        { label: "调用状态", value: "生成中" },
        { label: "链路", value: "Baseline" },
        { label: "模型", value: currentModelLabel() },
      ],
      answer: "正在直接调用 Baseline 模型生成回答，请稍候。",
      sections: [],
    },
    ours: {
      metrics: [
        { label: "调用状态", value: "生成中" },
        { label: "链路", value: "多智能体" },
        { label: "模型", value: currentModelLabel() },
      ],
      elapsed: "生成中",
      agents: [
        { name: "规划 Agent", duration: "...", status: "执行中", description: "正在拆解问题与知识点。" },
        { name: "检索 Agent", duration: "...", status: "等待", description: "等待规划结果后检索视频知识库。" },
        { name: "回答 Agent", duration: "...", status: "等待", description: "等待上下文后生成启发式回答。" },
        { name: "检查 Agent", duration: "...", status: "等待", description: "等待回答后检查质量。" },
      ],
      summary: "多智能体系统正在按链路生成真实回答。",
      details: [],
    },
  };
}
