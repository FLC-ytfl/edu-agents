# 教学视频知识库处理

Task1 将 `./video` 中的短篇理科教学视频处理为结构化知识库，输出到 `./knowledge base`。输出目录和 `API.md` 已在 `.gitignore` 中忽略，不应提交到 git。

## 环境

所有依赖安装到项目内 `.venv`：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 检查环境

```powershell
.\.venv\Scripts\python.exe -m edu_agents doctor
```

## 构建知识库

默认使用 Whisper `small`、多模态 API + RapidOCR 兜底、SQLite FTS5 索引：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --max-workers 4
```

仅验证扫描和输出结构，不转写视频：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --dry-run
```

如需只使用本地 OCR：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --vision-provider ocr --max-workers 4
```

如需同时保留 API 多模态分析和本地 OCR 结果：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --vision-provider both --max-workers 4
```

## 检索

```powershell
.\.venv\Scripts\python.exe -m edu_agents search "压强"
```

## Task2 多智能体问答评测

默认读取 `API.md` 调用模型，使用固定学生问题数据集 `edu_agents/data/student_questions.jsonl`。结果写入 `qa-results/`，该目录默认不提交。

运行完整 baseline、ours 和 LLM-as-a-Judge：

```powershell
.\.venv\Scripts\python.exe -m edu_agents qa-run --limit 1
```

分步运行：

```powershell
.\.venv\Scripts\python.exe -m edu_agents qa-baseline --limit 1
.\.venv\Scripts\python.exe -m edu_agents qa-ours --limit 1
.\.venv\Scripts\python.exe -m edu_agents qa-judge --limit 1
```

`qa-ours` 使用 4 个 agent：问题分析/改写、定位器、苏格拉底式回答、检查员。回答会先引导学生思考，再基于视频上下文给出解释解答。Judge 使用同一份参考视频上下文对 baseline 和 ours 做 4 维评分。

Task2 模块结构见 `docs/task2-architecture.md`，prompt 设计说明见 `docs/task2-prompts.md`。

## 输出

`./knowledge base` 中会生成：

* `segments.jsonl`：片段级结构化记录。
* `manifest.json`：构建元数据和失败记录。
* `index.sqlite`：SQLite FTS5 全文索引。
* `frames/`：按片段抽取的关键帧。

`./qa-results` 中会生成：

* `baseline.jsonl`：baseline 回答。
* `ours.jsonl`：多智能体回答，仅保留题目、答案和评测关键字段。
* `judgments.jsonl`：多模型 judge 分数、理由和状态。
* `summary.json`：baseline 与 ours 的聚合评分。
