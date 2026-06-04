# Local Environment and Index Notes

## Local Facts

* `.venv` uses Python 3.14.3.
* `.venv` currently only has `pip` installed.
* `ffmpeg` and `ffprobe` are not available on PATH.
* Python `sqlite3` supports FTS5; a minimal FTS5 table and query succeeded.
* User confirmed missing dependencies may be installed directly, but only into project `.venv`.
* Installed into `.venv`: `openai-whisper`, `torch`, `imageio-ffmpeg`, `pillow`, `requests`, `tqdm`.
* Import verification passed for `whisper`, `torch`, and `imageio_ffmpeg`.
* `torch` is CPU-only: `2.12.0+cpu`.
* `imageio_ffmpeg.get_ffmpeg_exe()` resolves a bundled FFmpeg binary under `.venv`.
* `python -m whisper --help` hit a GBK console encoding error while printing help text, but library imports are healthy.

## Implications

* SQLite FTS5 is the lowest-risk index baseline because it uses the Python standard library and works in the current environment.
* Vector indexing can be added later through embeddings plus a vector store, but it increases dependency risk and processing scope.
* OpenAI Whisper and OCR dependencies must be validated against Python 3.14.3 before implementation. If a dependency lacks Python 3.14 wheels, the task needs either a compatible alternative or a `.venv` rebuild with a supported Python version.
* Use Whisper through the Python API rather than relying on CLI help/output. Ensure subprocess environments use UTF-8 where text output is needed.
* Video input duration is about 2,297 seconds total, roughly 38 minutes across 15 short videos.

## Recommended MVP Index

Use structured JSONL files as the source of truth and generate a SQLite database under `./knowledge base/index.sqlite` with FTS5 tables for local retrieval. Keep stable IDs and text fields so a future vector index can be generated from the same records without changing the knowledge schema.

## Decision

Task1 will use SQLite FTS5 as the local index. Vector retrieval is deferred but the record schema should stay compatible with future embedding generation.

## OCR Dependency Check

* `rapidocr-onnxruntime` dry-run succeeded. It would add `onnxruntime`, `opencv-python`, `PyYAML`, `pyclipper`, `shapely`, and small support packages. It does not require changing the installed `numpy`.
* `easyocr` dry-run succeeded, but it would add `torchvision`, `opencv-python-headless`, `scipy`, `scikit-image`, and several geometry/image packages.
* `paddleocr` dry-run succeeded but has a large dependency graph and would install `numpy 2.3.5`, conflicting with the already installed `numpy 2.4.6` selected by the whisper stack.

## OCR Recommendation

Use `rapidocr-onnxruntime` if Task1 includes a fully local OCR fallback. Avoid PaddleOCR for this environment unless the project later isolates OCR in a separate environment.

## OCR Decision

Task1 will include a fully working RapidOCR fallback. `rapidocr-onnxruntime` was installed into `.venv`, and `RapidOCR()` initialization succeeded.
