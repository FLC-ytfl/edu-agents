# Task3 系统完善与研究报告

## Goal

完善教学视频多智能体问答项目的可复现交付链路：补齐必要的数据处理与多智能体调用代码，基于已有知识库、学生问题集和真实评测结果完成 LaTeX 研究报告、系统流程图、Prompt 设计附录与失败案例分析。

## What I Already Know

* Task3 来源于 `Tasks.md`，前置 Task1 和 Task2 已完成。
* Task1 已提供 `edu_agents/knowledge_base.py`，支持视频扫描、Whisper 转写、FFmpeg 抽帧、多模态 API 或 OCR 视觉分析、JSONL 片段输出和 SQLite FTS5 索引。
* 当前知识库目录 `knowledge base/` 已存在，包含 `segments.jsonl`、`manifest.json`、`index.sqlite` 和 `frames/`。
* Task2 已提供 `edu_agents/qa/` 包，包含 baseline、4-agent ours、检索、评测、结果持久化和 CLI。
* 现有 Task2 agent 为：问题分析/改写、定位器、苏格拉底式回答、检查员。
* 固定学生问题集位于 `edu_agents/data/student_questions.jsonl`，共 24 题，数学、物理、化学各 8 题。
* 真实评测输出位于 `qa-results/full-real/`，包含 `baseline.jsonl`、`ours.jsonl`、`judgments.jsonl` 和 `summary.json`。
* `summary.json` 显示 baseline 整体均分为 6.851，ours 整体均分为 8.53；ours 在上下文贴合、启发性和难度适配上高于 baseline。
* `judgments.jsonl` 共 192 条 judge 记录，其中 40 条为失败或缺失记录；报告分析需要明确如何处理缺失评分。
* 当前问题级聚合中，`physics-03` 是 ours 均分最低的问题，也是唯一 baseline 平均分高于 ours 的问题。
* 本机存在 `xelatex` 和 `pdflatex`，研究报告可以按可编译 LaTeX 交付设计。
* README 已记录 Task1 和 Task2 的运行方式。
* `API.md`、`knowledge base/`、`qa-results/` 和 `.venv/` 不应提交到 git。

## Assumptions

* Task3 的“完善项目代码”不应重复实现 Task1/Task2，而是补齐研究报告所需的可复现实验分析、报告生成和交付脚手架。
* Task3 需要提交 LaTeX 源文件、Prompt 附录、图表/流程图资源和必要的生成脚本。
* 真实模型输出目录默认不提交；报告中使用的聚合结果与案例分析应可由脚本从运行产物再生成。
* 可以提交从真实评测结果生成的脱敏聚合分析产物，但不提交完整模型回答或原始 judge JSONL。
* 系统流程图需要先写清楚提示词，再用 Image Gen 生成干净的中文 pipeline 图。

## Open Questions

* 无。

## Requirements (Evolving)

* 完善必要代码，使数据处理脚本、多智能体调用代码和研究报告分析链路可复现。
* Task3 的代码完善范围优先定位为报告链路：补齐评测分析脚本、报告资源、图表生成说明和文档，不重写已完成的 Task1/Task2 核心问答链路。
* 报告分析链路接入现有 CLI，提供统一的可复现 report 命令入口。
* Report 命令需要能处理 judge 缺失或失败记录，并生成可复查的中间分析产物。
* 提交脱敏聚合分析产物，例如 summary 表格、问题级分数和失败案例摘要。
* 报告分析前需要尝试补跑全部 judge 失败或缺失记录。
* 生成完整研究报告，使用 LaTeX 编写。
* 研究报告最终交付包括两版 LaTeX 源文件、图片资源和编译后的 PDF：2-3 页简短报告，以及中等完整报告。
* 中等完整报告采用“项目技术报告 + 实验分析报告”的混合结构，不采用纯论文式结构。
* 简短报告聚焦系统流程、核心结果、失败案例摘要和下一步优化方向。
* 两版报告分工为“短摘要 + 完整细节”：简短版用于快速汇报，完整版承载 Prompt appendix、完整失败案例和复现实验细节。
* 生成系统流程图，中文，呈现完整 pipeline，风格干净利落。
* 系统流程图只使用 Image Gen 生成，不做矢量备份；如果文字或版式不达标，通过优化提示词和多轮迭代改进。
* 系统流程图采用论文级白底 pipeline 风格：横向 16:9、清晰模块框、短中文标签、少量蓝/绿/橙强调色。
* 系统流程图内容采用双层结构：上层展示“视频 → 知识库 → 问答 → 评测”总流程，不包含报告生成；下层展开 ours 的 4-agent 内部链路。
* 将 Prompt 设计思路整理为研究报告 appendix。
* Prompt appendix 采用结构化 Prompt 卡片：每个 agent 展示目标、输入、输出 JSON、关键约束、设计理由和原始 prompt 摘要。
* 针对全部学生问题评测结果做深入分析，重点分析失败案例、失败原因和下一步优化方向。
* 失败案例采用综合口径：同时分析 ours 低分样本、ours 低于 baseline 的样本、单维度短板和 judge 缺失记录。
* 失败案例主体采用宽松分析：选取 ours 问题级平均分最低的前 5 个问题重点展开。
* 不提交 API 密钥、真实知识库大文件、真实模型输出大文件或虚拟环境。

## Acceptance Criteria (Evolving)

* [x] Task3 PRD 经用户确认。
* [x] 明确代码完善范围：报告链路优先，不重写 Task1/Task2 核心逻辑。
* [x] 明确报告交付范围。
* [ ] 新增或更新的代码可通过单元测试或可复现命令验证。
* [ ] `python -m edu_agents report ...` 或等价现有 CLI 入口可以生成报告所需分析产物。
* [ ] Report 命令在存在 judge 缺失或失败记录时仍能完成分析，并输出实验限制说明所需数据。
* [ ] 全部 judge 失败或缺失记录已尝试补跑；仍失败的记录在报告中说明。
* [ ] LaTeX 研究报告包含方法、系统架构、实验设置、结果分析、失败案例分析和优化方向。
* [ ] 报告同时覆盖工程实现链路和实验结果深度分析。
* [ ] 简短报告保持 2-3 页，覆盖核心流程、关键结果、少量案例和优化方向。
* [ ] 中等完整报告覆盖 Prompt appendix、完整失败案例和复现细节。
* [ ] 简短报告 PDF 和中等完整报告 PDF 都可由本地 LaTeX 编译生成并直接阅读。
* [ ] Image Gen 系统流程图资源与生成提示词可追溯。
* [ ] Image Gen 流程图中文文字清晰、版式干净，并完整呈现项目 pipeline。
* [ ] 流程图符合论文级白底 pipeline 风格，适合插入 LaTeX 报告。
* [ ] 流程图上层不包含报告生成节点，下层清晰展示 4-agent 链路。
* [ ] Prompt 设计 appendix 美观、清晰，并覆盖所有 agent 与 judge prompt 的设计思路。
* [ ] Prompt appendix 使用结构化卡片呈现，而不是简单堆叠完整 prompt。
* [ ] 报告中的统计结果可从项目产物或脚本复现。
* [ ] 提交的聚合分析产物不包含 API 密钥，不包含完整原始模型输出大文件。
* [ ] 失败案例分析覆盖低分、相对退步、单维度短板和 judge 缺失限制。
* [ ] 报告重点分析 ours 问题级平均分最低的前 5 个案例。

## Definition of Done

* 测试新增或更新，并完成本地验证。
* README 或等价文档补充 Task3 交付说明。
* 研究报告 LaTeX 源文件与必要资源可打开、可追溯。
* 敏感信息和大体积运行产物未进入 git。
* 代码保持模块化，不影响 Task1/Task2 既有功能。

## Technical Approach

* 新增报告分析模块，读取 `summary.json`、`judgments.jsonl`、`baseline.jsonl`、`ours.jsonl` 和固定问题集，输出可复查分析产物。
* 新增 report CLI 入口，复用现有 `python -m edu_agents` 命令体系。
* 分析产物至少包含系统均分、维度均分、问题级对比、低分案例、相对退步案例、judge 缺失统计和报告可引用摘要。
* 新增 LaTeX 报告目录，包含主文档、Image Gen 流程图、流程图提示词、Prompt appendix 和必要表格。
* Prompt appendix 采用 LaTeX 内的视觉化卡片/分区呈现，不额外扩展 HTML/UI。
* 流程图使用 Image Gen 生成，最终图片保存到报告资源目录；提示词和迭代记录同时保存。

## Implementation Plan

* Step 1：实现 report 分析模块和 CLI，补充单元测试。
* Step 2：用现有真实结果生成分析产物，整理失败案例和实验限制。
* Step 3：撰写 Image Gen 流程图提示词，生成并迭代流程图。
* Step 4：撰写 LaTeX 研究报告与 Prompt appendix，编译 PDF。
* Step 5：运行测试、报告生成命令和 LaTeX 编译验证。

## Technical Notes

* Current task directory: `.trellis/tasks/06-06-task3-system-report`。
* Existing knowledge-base entry: `edu_agents/knowledge_base.py`。
* Existing QA entry: `edu_agents/qa/cli.py`。
* Existing Task2 docs: `docs/task2-architecture.md`、`docs/task2-prompts.md`。
* Existing tests: `tests/test_knowledge_base.py`、`tests/test_qa.py`。
* Relevant specs: `.trellis/spec/backend/index.md`、`.trellis/spec/guides/index.md`。

## Decision (ADR-lite)

**Context**: Task1 已完成知识库构建，Task2 已完成 4-agent 问答和 LLM-as-a-Judge 评测；Task3 同时要求代码完善和研究报告。

**Decision**: Task3 的代码完善优先补齐报告链路，包括评测分析脚本、报告资源、流程图提示词、LaTeX 源文件和交付说明；不在本任务重写 Task1/Task2 核心逻辑。

**Consequences**: 可以最大化利用已有真实评测结果，降低破坏前置功能的风险；如果后续分析发现 Task1/Task2 有明确缺陷，再做局部修复并记录原因。

## Analysis Decisions

* 失败案例采用综合口径，避免只看整体均分造成遗漏。
* 失败案例主体采用宽松分析，优先展开 ours 最低分前 5 个问题。
* Judge 调用失败或缺失不参与均分，但需要在报告中单独作为实验限制说明。
* 报告前先补跑全部 judge 失败或缺失记录；重试后仍失败的条目再作为实验限制。
* 系统流程图只使用 Image Gen 交付；如效果不佳，通过提示词迭代修正，不引入 LaTeX/TikZ 或 Mermaid 备份图。
* 流程图视觉风格采用论文级白底 pipeline。
* 流程图内容采用双层结构：上层总流程，下层 4-agent ours 链路；报告生成不作为流程图节点。
* 研究报告交付包括简短版和中等完整版的源文件与最终 PDF。
* 两版报告采用短摘要与完整细节分工。
* 报告链路接入现有 CLI，而不是新增分散的独立脚本或纯手工报告。
* MVP 采用稳健报告链路：处理缺失结果，保留中间分析产物，不扩展 UI 或在线服务。
* 提交聚合分析产物，不提交完整 `qa-results` 原始输出。
* 研究报告结构采用项目技术报告与实验分析报告结合：先说明系统、代码和复现链路，再深入分析实验结果、失败案例和优化方向。
* Prompt appendix 采用结构化卡片方式呈现。

## Out of Scope

* 重写 Task1 知识库构建核心逻辑。
* 重写 Task2 多智能体问答核心逻辑。
* 新增学生端 UI 或在线服务。
* 提交 `API.md`、`knowledge base/`、`qa-results/` 或 `.venv/`。
