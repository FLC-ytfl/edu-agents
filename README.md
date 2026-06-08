# 教学视频知识库与多智能体问答系统

本项目把 `./video` 中的短篇理科教学视频处理为可检索的结构化知识库，并在此基础上提供多智能体问答、自动评测、报告生成和本地 Web UI。

![Web UI 预览](docs/ui-preview.jpg)

## 项目结构

```text
edu_agents/
  knowledge_base.py      # 视频处理、知识库构建、检索、主 CLI
  ui.py                  # 本地 Web UI 后端服务
  qa/                    # baseline、多智能体问答、judge 评测
  report/                # Task3 聚合分析与报告数据生成
  web/                   # Web UI 静态页面、样式和交互脚本
  data/                  # 固定学生问题数据集
docs/                    # 架构、prompt 说明和 UI 预览
reports/                 # 已整理的报告与聚合结果
tests/                   # 单元测试
```

运行输出默认写入以下目录，且不应提交到 git：

- `knowledge base/`：结构化知识库、FTS5 索引和关键帧。
- `qa-results/`：baseline、ours、judge 和 summary 原始运行结果。
- `API.md`：本地模型 API 配置，包含密钥。

## 环境准备

所有依赖安装到项目内 `.venv`：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

检查本地运行环境：

```powershell
.\.venv\Scripts\python.exe -m edu_agents doctor
```

## API 配置

在项目根目录创建 `API.md`。该文件已被 `.gitignore` 忽略，不要提交真实密钥。

```markdown
API接口：https://example.com/v1
model：gpt-5.5
API-key：<your-api-key>
```

说明：

- `API接口` 需要是 OpenAI 兼容的 `/v1` 基础地址。
- `model` 可写单个模型名，也可用英文或中文逗号分隔多个模型；Web UI 默认使用第一个模型。
- Web UI 右上角可以临时覆盖 API Base、API Key、Model 和 Timeout。

## 构建知识库

默认使用 Whisper `small`、多模态 API 和 RapidOCR 兜底，输出 SQLite FTS5 索引：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --max-workers 4
```

仅验证扫描和输出结构，不转写视频：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --dry-run
```

只使用本地 OCR：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --vision-provider ocr --max-workers 4
```

同时保留 API 多模态分析和本地 OCR 结果：

```powershell
.\.venv\Scripts\python.exe -m edu_agents build --vision-provider both --max-workers 4
```

知识库输出：

- `knowledge base/segments.jsonl`：片段级结构化记录。
- `knowledge base/manifest.json`：构建元数据和失败记录。
- `knowledge base/index.sqlite`：SQLite FTS5 全文索引。
- `knowledge base/frames/`：按片段抽取的关键帧。

## 检索知识库

```powershell
.\.venv\Scripts\python.exe -m edu_agents search "压强"
```

## 多智能体问答评测

默认读取 `API.md` 调用模型，使用固定学生问题数据集 `edu_agents/data/student_questions.jsonl`。结果写入 `qa-results/`。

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

`qa-ours` 使用 4 个 agent：

- 问题分析与改写
- 视频知识库定位
- 苏格拉底式回答
- 回答检查

Judge 使用同一份参考视频上下文，对 baseline 和 ours 做 4 维评分：上下文依据、正确性、启发式引导和难度匹配。

相关说明：

- Task2 架构：`docs/task2-architecture.md`
- Prompt 设计：`docs/task2-prompts.md`

## 生成报告数据

从 `qa-results/` 读取评测结果，生成 Task3 报告聚合数据：

```powershell
.\.venv\Scripts\python.exe -m edu_agents report
```

常用参数：

```powershell
.\.venv\Scripts\python.exe -m edu_agents report `
  --baseline qa-results\baseline.jsonl `
  --ours qa-results\ours.jsonl `
  --judgments qa-results\judgments.jsonl `
  --output-dir reports\generated
```

报告相关文件位于 `reports/`，其中 `reports/generated/` 存放聚合 JSON、CSV 和 LaTeX 数据片段。

## 启动 Web UI

启动本地前端 UI：

```powershell
.\.venv\Scripts\python.exe -m edu_agents ui --host 127.0.0.1 --port 8000
```

浏览器打开：

```text
http://127.0.0.1:8000/
```

UI 功能：

- 左侧展示 Baseline 直接回答。
- 右侧展示多智能体系统回答。
- 中间 `VS` 用于对比两条回答链路。
- 右上角 `AI 配置` 可配置 API Base、API Key、Model、Timeout，并支持连接测试。
- API Key 不会从 `/api/config` 返回，也不会写入导出结果。
- 真实调用失败时，可选择显示明确标记的模拟兜底，避免界面完全不可用。

常用 UI 参数：

```powershell
.\.venv\Scripts\python.exe -m edu_agents ui `
  --host 127.0.0.1 `
  --port 8000 `
  --api-file API.md `
  --model gpt-5.5 `
  --index "knowledge base\index.sqlite" `
  --segments "knowledge base\segments.jsonl" `
  --timeout 180
```

停止 UI 服务：在启动服务的终端按 `Ctrl + C`。

## 测试

运行全部测试：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

只运行 UI 测试：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_ui
```

## 提交前检查

提交前建议执行：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
git diff --check
git status --short
```

不要提交：

- `API.md`
- `knowledge base/`
- `qa-results/`
- `.venv/`
- `__pycache__/` 和 `*.pyc`
- 本地 agent/Trellis 运行态目录，如 `.agents/`、`.codex/`、`.trellis/`
