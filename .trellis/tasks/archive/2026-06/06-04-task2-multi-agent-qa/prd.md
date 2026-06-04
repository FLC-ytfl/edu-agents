# Task2 多智能体问答与自动评测

## Goal

构建可复现的多智能体教学视频问答实验流水线，基于 Task1 生成的结构化视频知识库，对比 baseline 直接问答与 ours 多智能体问答在视频上下文贴合度、启发性和教学适配性上的效果。

## What I Already Know

* Task2 来源于 `Tasks.md`。
* Task1 已完成，当前知识库位于 `./knowledge base`。
* 现有知识库包含 `segments.jsonl`、`manifest.json`、`index.sqlite` 和关键帧目录。
* `manifest.json` 显示当前知识库包含 15 个视频、1050 个片段、无处理失败。
* 当前知识库生成方式为 OCR，`visual_text` 可用，但 `corrected_text` 未必经过多模态校正。
* 现有代码提供 `search_index(index_path, query, limit)`，可返回片段标题、学科、时间戳、文本、视觉文本和检索分数。
* `API.md` 已被 `.gitignore` 忽略，运行时可读取，但不能提交敏感信息。
* `API.md` 模型行包含 Task2 所需模型：`Qwen3.6-35B-A3B`、`gpt-5.5`、`Qwen3.7-Max`、`deepseek-v4-pro`、`kimi-k2.5`。
* 现有项目是 Python CLI 风格，测试使用 `unittest`。

## Assumptions

* Task2 的首要交付是实验评测流水线，不是面向学生的 UI。
* baseline 使用同一个学生问题，直接调用 `Qwen3.6-35B-A3B` 回答，不注入检索上下文。
* ours 采用 4-agent 分工：问题分析/改写、定位检索、苏格拉底式回答、检查修订。
* LLM-as-a-Judge 评分结果需要结构化保存，便于复查和后续报告分析。
* 模型输出产物默认不提交 git，只提交可复现的代码、数据集定义、prompt 设计说明和测试。
* 用户已确认默认允许真实 API 调用、真实场景 API 测试和实验评测；后续不再把是否调用 API 作为交互确认问题。

## Open Questions

* 无。

## Requirements

* 复用 Task1 的本地知识库和 SQLite FTS5 检索索引。
* 构建 baseline：直接调用 `Qwen3.6-35B-A3B` 回答学生问题。
* 构建 ours：通过多智能体流程回答学生问题。
* 实现 4 个 agent：
  * 问题分析/改写：识别学科、知识点、学生困惑类型，并生成检索查询。
  * 定位器：根据分析结果检索相关视频片段和时间戳。
  * 问题回答：基于检索内容进行苏格拉底式回答，避免直接呈现答案。
  * 检查员：校验回答是否脱离视频内容、是否幻觉、难度是否合适、是否启发学生思考；必要时给出修订意见。
* ours 允许检查员触发一次回答修订，避免无限循环。
* 苏格拉底式回答采用“引导优先、必要时给最小脚手架”：先提出引导问题，再给关键提示和下一步思路，避免完整答案。
* 检查员二次校验仍不通过时，ours 输出带边界声明的保守回答，并在 trace 中标记检查未通过。
* 定位器给回答者的上下文采用 top-k 命中加同视频邻近片段，保留教学视频的时间连续性。
* 总 agent 数不超过 8 个。
* 构建 24 个针对视频内容的学生问题数据集，数学、物理、化学各 8 题。
* 数据集构建方式为 LLM 辅助生成候选问题后筛选固化，最终提交固定 JSONL 数据集。
* 保留每个 agent prompt 的设计思路。
* 使用 LLM-as-a-Judge 自动打分，评分模型为 `gpt-5.5`、`Qwen3.7-Max`、`deepseek-v4-pro`、`kimi-k2.5`。
* Judge 评分采用 4 个维度：上下文贴合、正确性、启发性、难度适配。
* 每个维度采用 1-10 分，并支持按 judge 模型计算维度均分和整体均分。
* Judge 评分时使用同一份参考视频上下文、学生问题和待评回答，不暴露 ours 内部 trace。
* 模型调用需要支持较长超时和失败记录。
* 长时间评测支持 JSONL 级别断点续跑：每个样本/模型结果逐条落盘，重跑时跳过已完成项。
* API 信息只能运行时读取，不能写入提交内容。
* 真实 API 测试默认允许执行；测试代码仍需支持 fake LLM，避免单元测试依赖网络。

## Acceptance Criteria

* [ ] 能通过命令运行 baseline，对数据集中的问题生成回答。
* [ ] 能通过命令运行 ours，对同一批问题生成多智能体回答。
* [ ] ours 输出包含问题分析/改写结果。
* [ ] ours 输出包含定位器检索到的片段、视频标题和时间戳引用。
* [ ] ours 输出包含检查员校验结果或修订记录。
* [ ] 数据集包含 24 个问题，数学、物理、化学各 8 题，并覆盖多个视频。
* [ ] 数据集是固定文件，同一版本代码重复运行使用同一批问题。
* [ ] 每个 agent 的 prompt 及设计思路可追溯。
* [ ] 能调用多个 judge 模型分别对 4 个维度打分，并计算维度平均分与整体平均分。
* [ ] baseline 和 ours 的 judge 输入使用同一份参考视频上下文。
* [ ] 评分结果结构化保存，能对比 baseline 与 ours。
* [ ] 模型调用失败时记录模型、样本和错误，不中断全部评测。
* [ ] 评测支持断点续跑，已完成样本/模型结果不会重复调用。
* [ ] 不提交 `API.md`、`knowledge base/`、`.venv/` 或模型输出临时产物。
* [ ] 新增公共函数有单元测试，核心流程使用 fake LLM 覆盖。

## Definition of Done

* 测试已新增或更新。
* 可运行验证命令通过。
* README 或等价文档说明 Task2 运行方式。
* 敏感 API 数据未进入 git。
* 代码保持模块化，可为后续 UI 或服务端复用。

## Technical Approach

采用 CLI-first 评测流水线：

* 新增独立 `edu_agents/qa/` 包，按数据结构、LLM client、检索、agent、pipeline、evaluation、persistence、CLI 分文件组织。
* 复用 `knowledge_base.search_index()`，不在 Task2 中重复实现 SQLite 检索。
* 用轻量函数编排 4 个 agent，避免引入重型 agent 框架。
* 使用统一 LLM client 封装 OpenAI-compatible chat completions 请求。
* 将学生问题数据集保存为非敏感、可提交的结构化文件。
* 数据集生成可使用 LLM 辅助，但评测默认读取已固化的数据集文件。
* 将 prompt 设计思路保存为非敏感文档或代码注释。
* 将运行结果输出到可配置目录，默认不提交模型输出。
* 结果写入 JSONL，按 question id、system 名称和 judge 模型组合形成可跳过的稳定 key。

## Implementation Plan

* PR1：新增 LLM client、数据结构、固定数据集和 prompt 设计说明。
* PR2：实现 baseline、4-agent ours 流程和 CLI 命令。
* PR3：实现 judge 评分、JSONL 续跑、汇总报告和测试。

## Research References

* [`research/repo-context-and-approaches.md`](research/repo-context-and-approaches.md) — 基于现有仓库结构比较 Task2 的 3 种交付方案，推荐 CLI-first 评测流水线。

## Decision (ADR-lite)

**Context**: Task2 同时涉及多智能体问答、数据集、baseline 对比和 LLM-as-a-Judge，范围超过单一函数改动。

**Decision**: 采用 CLI-first 评测流水线，并保留可导入模块边界。

**Consequences**: 优先保证可复现和可评测；UI 暂不进入 MVP，但后续可复用 QA 模块接入前端或服务端。ours 增加问题分析/改写 agent，以提升检索稳定性，但需要更清晰的中间结果记录和 prompt 测试。

## Out of Scope

* 重新构建 Task1 知识库。
* 提交 `knowledge base/` 产物。
* 提交 API URL、key 或运行时模型输出大文件。
* 本轮直接实现学生 UI，除非用户明确把 UI 纳入 Task2 MVP。

## Technical Notes

* Current task directory: `.trellis/tasks/06-04-task2-multi-agent-qa`。
* Existing retrieval function: `edu_agents/knowledge_base.py` 中的 `search_index()`。
* Existing CLI entry: `python -m edu_agents`。
* Existing tests: `tests/test_knowledge_base.py`。
* Relevant specs: `.trellis/spec/backend/index.md`、`.trellis/spec/guides/index.md`。
* Workflow sessions: `.workflow/` 不存在；未发现 7 天内 workflow 会话记录。
