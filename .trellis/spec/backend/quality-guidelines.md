# Quality Guidelines

> Code quality standards for backend development.

---

## Overview

<!--
Document your project's quality standards here.

Questions to answer:
- What patterns are forbidden?
- What linting rules do you enforce?
- What are your testing requirements?
- What code review standards apply?
-->

(To be filled by the team)

---

## Forbidden Patterns

<!-- Patterns that should never be used and why -->

(To be filled by the team)

---

## Required Patterns

<!-- Patterns that must always be used -->

(To be filled by the team)

<spec-entry category="quality" keywords="whisper,ffmpeg,imageio-ffmpeg,venv,audio" date="2026-06-04" source="edu_agents/knowledge_base.py:179">
## Whisper Must Use the Project FFmpeg Binary

### 1. Scope / Trigger
- Trigger: Any backend pipeline that uses OpenAI Whisper to transcribe local video or audio.

### 2. Signatures
- Runtime adapter: `_install_whisper_ffmpeg_loader()`.
- FFmpeg source: `imageio_ffmpeg.get_ffmpeg_exe()`.

### 3. Contracts
- The project must not require a global `ffmpeg` command on `PATH`.
- Whisper audio loading must decode through the `.venv`-installed `imageio-ffmpeg` binary.
- CLI output should be configured for UTF-8 when Chinese filenames or transcripts can appear.

### 4. Validation & Error Matrix
- `WinError 2` during Whisper transcription -> Whisper is still trying to call global `ffmpeg`.
- Garbled Chinese output -> stdio encoding is not UTF-8.

### 5. Good/Base/Bad Cases
- Good: Patch Whisper audio loading before `model.transcribe(...)`.
- Base: Use `imageio-ffmpeg` for direct frame extraction as well.
- Bad: Installing system FFmpeg as an implicit prerequisite when `.venv` already carries the binary.

### 6. Tests Required
- `doctor`-style check asserts `imageio_ffmpeg.get_ffmpeg_exe()` exists.
- A real or smoke transcription path should fail clearly if the adapter is not installed.

### 7. Wrong vs Correct
#### Wrong
```python
model.transcribe(str(video_path), language="zh")
```

#### Correct
```python
_install_whisper_ffmpeg_loader()
model.transcribe(str(video_path), language="zh")
```
</spec-entry>

<spec-entry category="debug" keywords="rapidocr,onnxruntime,threading,ocr,thread-local" date="2026-06-04" source="edu_agents/knowledge_base.py:239">
## RapidOCR Engines Must Be Thread-Local

### 1. Scope / Trigger
- Trigger: Any backend pipeline that runs RapidOCR from a worker pool.

### 2. Signatures
- Provider state: `self._local = threading.local()`.
- Per-thread engine: `self._local.engine = RapidOCR()`.

### 3. Contracts
- Do not share a single RapidOCR engine instance across worker threads.
- If OCR is parallelized, each thread must lazily initialize its own engine.
- For full-batch production, prefer conservative worker counts unless throughput has been measured.

### 4. Validation & Error Matrix
- OCR stage consumes CPU for a long time without output -> check whether an OCR engine is shared across threads.
- Inconsistent OCR failures in parallel mode -> reduce worker count and verify thread-local engine initialization.

### 5. Good/Base/Bad Cases
- Good: Thread-local RapidOCR engine per worker.
- Base: Single worker OCR for stable full-batch generation.
- Bad: One global `RapidOCR()` reused by all threads.

### 6. Tests Required
- Unit-test the provider shape with a fake vision provider for pipeline behavior.
- Run a small OCR smoke test before full-batch OCR.
- For concurrency changes, run a bounded sample before all videos.

### 7. Wrong vs Correct
#### Wrong
```python
self._engine = RapidOCR()
result, _ = self._engine(str(frame_path))
```

#### Correct
```python
if not hasattr(self._local, "engine"):
    self._local.engine = RapidOCR()
result, _ = self._local.engine(str(frame_path))
```
</spec-entry>

<spec-entry category="quality" keywords="qa,llm,judge,jsonl,resume,api,cli" date="2026-06-04" source="edu_agents/qa/cli.py:23">
## QA Evaluation CLI Must Be Resumable and Non-Sensitive

### 1. Scope / Trigger
- Trigger: Any backend command that runs LLM-based QA, multi-agent orchestration, or LLM-as-a-Judge evaluation.

### 2. Signatures
- `python -m edu_agents qa-baseline [--limit N] [--output PATH]`.
- `python -m edu_agents qa-ours [--limit N] [--index PATH] [--segments PATH]`.
- `python -m edu_agents qa-judge [--judge-models A,B] [--summary PATH]`.
- `python -m edu_agents qa-run [--limit N] [--output-dir PATH]`.
- Core functions: `run_baseline(...)`, `run_ours(...)`, `run_judge(...)`.

### 3. Contracts
- Read API URL/key only from `API.md` at runtime; never copy secrets into docs, tests, task files, or committed outputs.
- Write model outputs to `qa-results/` or caller-provided paths; default output directories must be git-ignored.
- Each JSONL record needs stable identifiers: `question_id`, `system`, `model` or `answer_model`, and `judge_model` when applicable.
- Resume logic must skip successful records and retry failed records.
- Judge input must use the same reference context for baseline and ours and must not include ours-only internal trace.

### 4. Validation & Error Matrix
- Network/API failure -> append an error JSONL record with model, question id, and error text; do not abort the whole batch.
- Missing baseline/ours answer before judging -> append a judge error record instead of crashing.
- Invalid judge JSON or missing scores -> record an error and exclude it from summary averages.
- Existing successful key -> skip without another API call.

### 5. Good/Base/Bad Cases
- Good: Unit tests use fake LLM clients and assert resume behavior.
- Base: Real API smoke tests may run when policy permits.
- Bad: Unit tests require network or real API credentials.
- Bad: Writing API keys or full API config into result JSONL.

### 6. Tests Required
- Dataset size/distribution test for the fixed question set.
- Fake LLM tests for baseline and ours output records.
- Judge summary test for all score dimensions.
- Resume test showing a second run writes zero duplicate successful answers.

### 7. Wrong vs Correct
#### Wrong
```python
result = client.chat(model, messages)
path.write_text(result)
```

#### Correct
```python
record = safe_call(lambda: baseline_answer(client, model, question))
record.update({"question_id": question.id, "system": "baseline", "model": model})
append_jsonl(output_path, record)
```
</spec-entry>

---

## Testing Requirements

<!-- What level of testing is expected -->

(To be filled by the team)

---

## Code Review Checklist

<!-- What reviewers should check -->

(To be filled by the team)
