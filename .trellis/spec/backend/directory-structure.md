# Directory Structure

> How backend code is organized in this project.

---

## Overview

<!--
Document your project's backend directory structure here.

Questions to answer:
- How are modules/packages organized?
- Where does business logic live?
- Where are API endpoints defined?
- How are utilities and helpers organized?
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

<!-- How should new features/modules be organized? -->

(To be filled by the team)

<spec-entry category="coding" keywords="module-organization,package,qa,agents,cli,extensibility" date="2026-06-04" source="docs/task2-architecture.md:1">
## Multi-Responsibility Backend Features Must Use a Package

### 1. Scope / Trigger
- Trigger: A backend feature spans three or more responsibilities such as CLI, data models, external clients, orchestration, persistence, and tests.

### 2. Signatures
- Package example: `edu_agents/qa/`.
- CLI registration boundary: `edu_agents/qa/cli.py::add_qa_parsers(subparsers)`.
- Runtime boundary: `edu_agents/qa/cli.py::handle_qa_command(args) -> bool`.

### 3. Contracts
- Keep feature-specific CLI arguments and handlers inside the feature package.
- Keep cross-feature entry points thin; `edu_agents/knowledge_base.py` may register and dispatch QA commands, but must not contain QA internals.
- Put shared constants in `constants.py`, dataclasses/protocols in `models.py`, file IO in `persistence.py`, and command handlers in `cli.py`.

### 4. Validation & Error Matrix
- A feature file grows unrelated responsibilities -> split into package modules before adding behavior.
- A top-level module imports feature internals beyond `cli.py` or `__init__.py` -> dependency boundary is leaking.
- New result files are written from multiple modules -> centralize JSONL/file helpers in `persistence.py`.

### 5. Good/Base/Bad Cases
- Good: `edu_agents/qa/agents.py`, `pipeline.py`, `evaluation.py`, and `cli.py` own separate responsibilities.
- Base: A small single-purpose utility can remain one file.
- Bad: Putting agent prompts, HTTP client, CLI arguments, evaluation, and JSONL resume logic into one monolithic file.

### 6. Tests Required
- CLI help test or smoke command confirms command registration.
- Unit tests import package modules directly, not only the top-level CLI.
- Regression tests cover persistence/resume behavior when a feature writes files.

### 7. Wrong vs Correct
#### Wrong
```python
# edu_agents/knowledge_base.py
def main(...):
    # all QA prompts, HTTP calls, judge scoring, and JSONL writes here
```

#### Correct
```python
# edu_agents/knowledge_base.py
from .qa.cli import add_qa_parsers, handle_qa_command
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
