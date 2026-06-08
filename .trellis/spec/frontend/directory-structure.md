# Directory Structure

> How frontend code is organized in this project.

---

## Overview

<!--
Document your project's frontend directory structure here.

Questions to answer:
- Where do components live?
- How are features/modules organized?
- Where are shared utilities?
- How are assets organized?
-->

(To be filled by the team)

---

## Directory Layout

```
<!-- Replace with your actual structure -->
src/
├── ...
└── ...
```

---

## Module Organization

<!-- How should new features be organized? -->

(To be filled by the team)

<spec-entry category="coding" keywords="task4,frontend,static-ui,local-api,qa" date="2026-06-07" source="edu_agents/ui.py:33">
## Local Static Web UI Contract

### 1. Scope / Trigger
- Trigger: A project UI is needed without introducing a JavaScript build chain.
- The UI must keep static assets in `edu_agents/web/` and expose them through the local Python command in `edu_agents/ui.py`.

### 2. Signatures
- CLI: `python -m edu_agents ui --host 127.0.0.1 --port 8000`.
- Static files: `GET /`, `GET /index.html`, and `GET /static/<asset>`.
- Config API: `GET /api/config`.
- Connection test API: `POST /api/test`.
- Answer API: `POST /api/answer`.

### 3. Contracts
- Answer request JSON: `{"question": string, "settings": UiSettings}`.
- `UiSettings` may contain `apiBase`, `apiKey`, `model`, `timeout`, and `fallbackEnabled`.
- `question` is required, trimmed, non-empty, and limited to 2000 characters.
- Every user-submitted request must attempt the real baseline and multi-agent QA pipeline through request-scoped settings, `API.md`, and the knowledge base.
- Response includes `mode`, `question`, `baseline`, and `ours`.
- Successful real calls use `mode="live"`. Partial multi-agent failures use `mode="partial"`. Upstream or configuration failures use either `mode="live_error"` or explicit `mode="simulated_fallback"` based on `fallbackEnabled`.
- The UI must not render canned demo answers as real model output.
- `/api/config` may expose API Base and model defaults, but must never return the API key value.
- The student-facing first screen must not prefill sample questions or historical example prompts.
- If no judge score is available, the UI must show call status and route labels, not fabricated accuracy/completeness scores.

### 4. Validation & Error Matrix
- Empty question -> reject with `QaError`.
- Missing API config, missing index, disabled live mode, or upstream HTTP failure -> return `live_error` or explicit `simulated_fallback` with an error reason.
- Missing knowledge base after Baseline succeeds -> keep the real Baseline answer and return a partial multi-agent error.
- Unknown route -> JSON `404`.
- Unimplemented controls such as attachment and voice input -> toast: `系统正在完善，请稍后展示。`.

### 5. Good/Base/Bad Cases
- Good: First screen shows a ready state; user-initiated send always calls the real QA endpoint.
- Base: A simple static UI can live in `edu_agents/web/` with no package manager.
- Bad: Hard-coding every visible answer so the question input never reaches `/api/answer`.
- Bad: Echoing API keys from `/api/config`, answer JSON, exported results, docs, or tests.
- Bad: Preloading sample questions such as textbook examples into the student input field.

### 6. Tests Required
- Unit tests cover settings payloads, key redaction, explicit fallback behavior, empty question validation, and the absence of stale demo-mode frontend paths.
- Smoke test `GET /` and `POST /api/answer` before delivery.

### 7. Wrong vs Correct
#### Wrong
```javascript
fetch("/api/answer", { body: JSON.stringify({ question, live: false }) });
```

#### Correct
```javascript
fetch("/api/answer", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ question, settings: state.settings }),
});
```
</spec-entry>

---

## Naming Conventions

<!-- File and folder naming rules -->

(To be filled by the team)

---

## Examples

<!-- Link to well-organized modules as examples -->

(To be filled by the team)
