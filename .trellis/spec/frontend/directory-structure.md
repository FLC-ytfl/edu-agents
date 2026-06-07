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
- Answer API: `POST /api/answer`.

### 3. Contracts
- Request JSON: `{"question": string, "live": boolean}`.
- `question` is required, trimmed, non-empty, and limited to 2000 characters.
- `live=true` attempts the real baseline and multi-agent QA pipeline through `API.md` and the knowledge base.
- `live=false` returns deterministic demo data for first-screen preview.
- Response includes `mode`, `question`, `baseline`, and `ours`. If live calls fail, response mode must be `demo_fallback` and include `error`.

### 4. Validation & Error Matrix
- Empty question -> reject with `QaError`.
- Missing API config, missing index, disabled live mode, or upstream HTTP failure -> return `demo_fallback` rather than crashing the UI.
- Unknown route -> JSON `404`.
- Unimplemented controls such as attachment and voice input -> toast: `系统正在完善，请稍后展示。`.

### 5. Good/Base/Bad Cases
- Good: First screen uses demo data, but user-initiated send defaults to `live=true`.
- Base: A simple static UI can live in `edu_agents/web/` with no package manager.
- Bad: Hard-coding every visible answer so the question input never reaches `/api/answer`.

### 6. Tests Required
- Unit tests cover demo payload shape, live fallback behavior, empty question validation, and the frontend default for live QA.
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
  body: JSON.stringify({ question, live: shouldUseLiveQa() }),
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
