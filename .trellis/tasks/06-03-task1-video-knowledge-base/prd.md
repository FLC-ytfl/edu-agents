# Task1 视频知识库处理流水线

## Goal

将 `./video` 中 15 个短篇理科教学视频处理为可复现、可扩展的结构化知识库，保存到 `./knowledge base`，为后续多智能体教学问答系统提供带时间戳的视频上下文。

## What I Already Know

* 视频共 15 个，覆盖数学、物理、化学，每个学科 5 个，位于 `./video`。
* 输出目录为 `./knowledge base`。
* 需要使用 openai whisper 开源项目提取语音，形成“时间戳 + 文本（音）”。
* 需要使用 FFmpeg 按时间戳抽取关键帧。
* 需要调用多模态模型分析关键帧，提取核心公式、板书等视觉信息。
* 多模态分析可结合图像信息矫正 whisper 转写文本。
* 需要准备 OCR 备用方案，用于 API 不可用时处理图像。
* `API.md` 提供本地可用的大模型 API 信息，但 API 信息不能提交到 git。
* Python 环境应使用项目内 `.venv`。
* 缺失依赖可直接安装，但必须安装到项目内 `.venv`，不得使用全局 Python 环境。
* `.gitignore` 已忽略 `API.md`、`video/`、`knowledge base/` 和 `.venv/`。
* 当前仓库没有既有业务代码；`1.py` 为空。
* `./video` 已存在 15 个视频：
  * 数学：`数轴.mp4`、`有理数的概念.mp4`、`正数与负数.mp4`、`相反数.mp4`、`绝对值.mp4`
  * 物理：`压强的定义、公式、单位、估算.mp4`、`帕斯卡定律.mp4`、`摩擦力及其分类.mp4`、`液体压强大小比较.mp4`、`连通器的定义及其特点.mp4`
  * 化学：`催化剂.mp4`、`加热高锰酸钾制氧气.mp4`、`化学性质和物理性质.mp4`、`氧气的化学性质和用途.mp4`、`简单仪器.mp4`
* `./knowledge base` 目录已存在。

## Assumptions

* Task1 的交付重点是可运行的数据处理流水线、一批可检查的知识库文件，以及可供后续问答系统使用的本地索引。
* 知识库应保留视频、片段、时间戳、音频文本、视觉文本、纠错文本、处理元数据等结构化字段。
* 处理流程需要能重复运行，并避免重复处理已成功的视频片段。

## Open Questions

* 无。

## Requirements

* 从 `./video` 读取教学视频输入。
* Task1 需要处理 `./video` 中全部 15 个视频。
* 生成包含“时间戳 + 文本（音）+ 文本（图）”的结构化知识库输出。
* 结构化输出以 JSONL 作为片段级 source of truth，并生成 manifest 记录全局元数据。
* 在结构化文件之外生成本地检索索引。
* 本地索引采用 SQLite FTS5 全文索引。
* 支持 whisper 语音转写。
* Whisper 默认模型采用 `small`，并保留命令行参数以便切换模型。
* 支持 FFmpeg 关键帧抽取。
* 支持多模态模型分析关键帧。
* 支持 OCR 备用路径。
* OCR 备用路径完整接入 RapidOCR。
* 多模态关键帧分析采用限流并发批处理，默认并发上限应可配置。
* 保证 API 密钥等敏感信息不写入仓库。

## Acceptance Criteria

* [ ] 能发现并枚举 `./video` 下的视频文件。
* [ ] 能处理全部 15 个视频，或在失败时记录具体失败视频与失败阶段。
* [ ] 能为视频生成带时间戳的语音转写结果。
* [ ] 能按片段抽取关键帧。
* [ ] 能为关键帧生成视觉文本描述或 OCR 结果。
* [ ] 当多模态 API 不可用时，能使用 RapidOCR 处理关键帧。
* [ ] 多模态处理失败的片段可记录状态并重试。
* [ ] 能输出结构化知识库文件到 `./knowledge base`。
* [ ] 能输出片段级 JSONL、全局 manifest 和 SQLite FTS5 索引。
* [ ] 能生成本地索引，并能通过验证命令检索片段。
* [ ] 索引实现不依赖提交敏感 API 配置。
* [ ] 能记录处理元数据，便于复现与排错。
* [ ] 关键流程有测试或可重复验证命令。

## Definition of Done

* Tests added/updated where appropriate.
* Lint/type-check or equivalent validation passes.
* Documentation or usage notes updated if behavior changes.
* Sensitive API data is not committed.
* Output structure is deterministic enough for later agent retrieval.

## Out of Scope

* 完整多智能体问答系统。
* 面向学生的 UI。
* 视频下载或视频选题。
* 独立向量数据库或 embedding 索引。
* 对 `./knowledge base` 产物进行 git 提交。

## Technical Approach

* 新建 Python 处理流水线，入口提供 `build` 和 `search` 等命令。
* 从 `./video` 扫描 `.mp4` 文件，并按文件名推断学科或使用内置映射。
* 使用 Whisper Python API 转写音频，得到片段时间戳和文本。
* 使用 `.venv` 内 `imageio-ffmpeg` 提供的 FFmpeg 二进制按片段时间戳抽关键帧。
* 调用 `API.md` 中的 OpenAI-compatible 多模态接口分析关键帧，并结合音频文本做纠错。
* 多模态 API 失败时使用 RapidOCR 读取关键帧文字。
* 将片段写入 JSONL，字段包含 video id、subject、source file、start/end、audio text、corrected text、visual text、frame path、provider、status 和 metadata。
* 基于 JSONL 生成 `index.sqlite`，使用 SQLite FTS5 支持本地全文检索。

## Technical Notes

* Source requirement: `Tasks.md` Task1。
* Current Trellis task directory: `.trellis/tasks/06-03-task1-video-knowledge-base`。
* API configuration source: `API.md`，仅运行时读取，不复制到任务文档或提交内容。
* Relevant specs discovered: `.trellis/spec/backend/index.md` and backend quality/error/logging/directory guidelines.
* Implementation pitfall: Whisper Python API hard-codes the `ffmpeg` command name. The pipeline patches Whisper audio loading at runtime to use the `.venv` `imageio-ffmpeg` binary.
* Implementation pitfall: `sqlite3.Connection` as a context manager commits or rolls back but does not close the database file. The pipeline closes SQLite connections explicitly to avoid Windows file locks.
* Implementation pitfall: RapidOCR engine instances should not be shared across worker threads. The implementation uses thread-local OCR engines.
* Batch API processing of all frames was not run because the safety policy rejected bulk workspace-frame exfiltration. A single-frame API smoke test succeeded after explicit user approval; full production knowledge base was generated with local OCR.

## Decision Log

* 知识库交付边界：结构化文件 + 本地索引。
* 环境策略：所有 Python 依赖安装到项目内 `.venv`。
* 索引方案：SQLite FTS5 全文索引；结构化记录保留未来生成向量索引的扩展字段。
* OCR 备用方案：完整接入 `rapidocr-onnxruntime`。
* 多模态 API 调用策略：限流并发，默认并发上限可配置。
* Whisper 默认模型：`small`，允许通过参数切换。
* 全量知识库生产方式：用户要求 API 多模态与本地 OCR 都执行，使用 `--vision-provider both`。
