# Task2 仓库上下文与方案调研

## 已确认上下文

* 当前业务代码集中在 `edu_agents/knowledge_base.py`，提供知识库构建、SQLite FTS5 索引生成和 `search_index()` 检索入口。
* `knowledge base/manifest.json` 显示现有知识库包含 15 个视频、1050 个片段、无处理失败。
* 当前知识库生成方式为 `vision_provider=ocr`，因此 `visual_text` 主要来自 OCR，`corrected_text` 多数与 `audio_text` 相同。
* `API.md` 已被 `.gitignore` 忽略。Task2 运行时可以读取模型配置，但不能把 URL、key 或敏感配置写入提交内容。
* `requirements.txt` 当前只有 Task1 依赖：`requests` 已可复用，尚未引入额外 agent 框架。
* 现有测试使用 `unittest`、临时目录和 fake provider，适合继续沿用。

## 可行方案

### 方案 A：CLI-first 评测流水线（推荐）

以 Python 模块和 CLI 为主交付 Task2。新增问答模块、固定学生问题数据集、baseline/ours 运行命令、LLM-as-a-Judge 评分命令和结构化结果输出。

优点：
* 与现有 Task1 CLI 风格一致。
* 最容易做可复现测试和结果留痕。
* 不需要前端依赖，改动边界清晰。

代价：
* 没有交互式 UI，展示体验偏实验评测。

### 方案 B：库优先，CLI 最薄封装

先实现可导入的多智能体 QA 与评测 API，CLI 只负责参数解析。

优点：
* 后续接 UI 或服务端接口更容易。
* 单元测试颗粒度更细。

代价：
* 本次任务仍需要补齐 CLI 和结果格式，否则不利于用户直接运行对比实验。

### 方案 C：直接构建交互式问答界面

围绕学生提问构建 UI，同时在后台运行 baseline/ours 和评分。

优点：
* 更接近最终学生使用场景。

代价：
* 当前 Task2 明确强调多智能体设计、数据集和自动评分；UI 会显著扩大范围，并触发额外前端规范和设计工作。

## 推荐 MVP

采用方案 A，并在代码结构上保留方案 B 的可导入函数边界：先交付可复现 CLI 评测流水线，再为未来 UI 留出稳定模块接口。

## 设计约束

* 复用 `search_index()` 作为定位器 agent 的检索基础。
* 不引入重型 agent 框架，优先用清晰的 prompt、状态对象和函数编排表达多智能体流程。
* 所有 LLM 请求通过 OpenAI-compatible chat completions HTTP 接口封装，统一超时、错误处理和 JSON 解析。
* 运行结果应输出到被 git 忽略或可配置的结果目录，避免提交大体积或包含模型输出的临时产物。
* prompt 设计思路应作为非敏感文档或代码常量说明保留。
