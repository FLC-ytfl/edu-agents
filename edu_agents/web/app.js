const state = {
  lastPayload: null,
  toastTimer: null,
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
  liveMode: document.querySelector("#liveMode"),
  clearInput: document.querySelector("#clearInput"),
  newChat: document.querySelector("#newChat"),
  exportChat: document.querySelector("#exportChat"),
};

const SOON_TEXT = "系统正在完善，请稍后展示。";

document.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  updateCounter();
  submitQuestion({ silent: true, live: false });
});

function bindEvents() {
  document.querySelectorAll(".js-soon").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      showToast(SOON_TEXT);
    });
  });

  document.querySelectorAll("[data-question]").forEach((button) => {
    button.addEventListener("click", () => {
      setQuestion(button.dataset.question || "");
      document.querySelectorAll(".history-item").forEach((item) => item.classList.remove("active"));
      if (button.classList.contains("history-item")) {
        button.classList.add("active");
      }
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
    setQuestion("");
    elements.pageQuestion.textContent = "新的学习问题";
    elements.baselineAnswer.textContent = "";
    elements.oursAnswer.textContent = "";
    elements.agentGrid.textContent = "";
    elements.baselineMetrics.textContent = "";
    elements.oursMetrics.textContent = "";
    elements.agentSubtitle.textContent = "等待多智能体协作完成";
  });

  elements.exportChat.addEventListener("click", exportLastPayload);
  elements.settingsButton.addEventListener("click", () => {
    elements.settingsPopover.hidden = !elements.settingsPopover.hidden;
  });

  document.addEventListener("click", (event) => {
    if (!elements.settingsPopover.hidden && !event.target.closest(".top-actions") && !event.target.closest("#settingsPopover")) {
      elements.settingsPopover.hidden = true;
    }
  });
}

async function submitQuestion(options = {}) {
  const question = elements.questionInput.value.trim();
  if (!question) {
    if (!options.silent) showToast("请输入问题后再发送。");
    return;
  }

  setLoading(true);
  elements.pageQuestion.textContent = question;

  try {
    const response = await fetch("/api/answer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, live: options.live ?? shouldUseLiveQa() }),
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const payload = await response.json();
    renderPayload(payload);
    if (payload.mode === "demo_fallback" && payload.error) {
      showToast("真实调用暂不可用，已展示演示结果。");
    }
  } catch (error) {
    renderPayload(localFallback(question));
    if (!options.silent) showToast("服务暂不可用，已展示本地演示结果。");
  } finally {
    setLoading(false);
  }
}

function shouldUseLiveQa() {
  return elements.liveMode ? elements.liveMode.checked : true;
}

function renderPayload(payload) {
  state.lastPayload = payload;
  elements.pageQuestion.textContent = payload.question || "学习问题";
  renderMetrics(elements.baselineMetrics, payload.baseline?.metrics || []);
  renderMetrics(elements.oursMetrics, payload.ours?.metrics || []);
  renderBaseline(payload.baseline || {});
  renderOurs(payload.ours || {});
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

    if (section.formulas?.length) {
      section.formulas.forEach((item) => {
        const formula = document.createElement("div");
        formula.className = "formula";
        formula.textContent = item;
        elements.baselineAnswer.append(formula);
      });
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
  elements.agentSubtitle.textContent = `由多个智能体协作完成 · 耗时 ${total}`;
  agents.forEach((agent) => elements.agentGrid.append(agentCard(agent)));

  elements.oursAnswer.textContent = "";
  const summaryTitle = document.createElement("h3");
  summaryTitle.textContent = "核心总结";
  elements.oursAnswer.append(summaryTitle);
  renderTextBlock(elements.oursAnswer, data.summary || data.answer || "");

  const details = data.details || [];
  if (details.length) {
    const detailTitle = document.createElement("h3");
    detailTitle.textContent = "详细解释";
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
    <div class="agent-status"><span>✓ 已完成</span><span></span></div>
    <p></p>
  `;
  card.querySelector(".agent-name").textContent = agent.name || "Agent";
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

function setQuestion(question) {
  elements.questionInput.value = question;
  elements.pageQuestion.textContent = question || "新的学习问题";
  updateCounter();
  elements.questionInput.focus();
}

function updateCounter() {
  elements.charCount.textContent = String(elements.questionInput.value.length);
}

function setLoading(isLoading) {
  document.body.classList.toggle("loading", isLoading);
  elements.sendButton.disabled = isLoading;
}

function showToast(message) {
  window.clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.hidden = false;
  state.toastTimer = window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 2200);
}

function exportLastPayload() {
  if (!state.lastPayload) {
    showToast("暂无可导出的问答记录。");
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

function localFallback(question) {
  return {
    question,
    mode: "local",
    baseline: {
      metrics: [
        { label: "准确性", value: 78 },
        { label: "完整度", value: 72 },
        { label: "推理深度", value: 68 },
      ],
      answer: "可以先从定义和条件入手，直接回答会给出结论，再补充原因。",
      sections: [
        {
          title: "要点说明",
          bullets: ["找出核心概念", "确认题目条件", "用一个反例检查理解"],
        },
      ],
    },
    ours: {
      metrics: [
        { label: "准确性", value: 95 },
        { label: "完整度", value: 92 },
        { label: "推理深度", value: 90 },
      ],
      agents: [
        { name: "规划 Agent", duration: "2.1s", description: "拆解问题与知识点" },
        { name: "检索 Agent", duration: "6.3s", description: "检索相关视频上下文" },
        { name: "评估 Agent", duration: "4.8s", description: "检查回答质量" },
        { name: "汇总 Agent", duration: "3.4s", description: "生成结构化答案" },
      ],
      elapsed: "16.8 秒",
      summary: `先把“${question}”拆成一个更小的问题：它是在问定义、过程，还是条件变化？再回到视频中的关键词寻找证据。`,
      details: [
        { title: "定位问题类型", body: "找出题目中的核心名词与变化条件。" },
        { title: "回到视频上下文", body: "优先使用教师讲解中的定义、公式和例题。" },
        { title: "形成启发式回答", body: "先引导思考，再给必要解释。" },
      ],
    },
  };
}
