# Task2 模块结构

Task2 代码按职责拆分在 `edu_agents/qa/` 包内，避免把多智能体、评测、CLI 和模型调用堆在单个文件中。

## 文件职责

* `models.py`：核心数据结构和协议。
* `constants.py`：模型名、默认路径、评分维度。
* `client.py`：OpenAI-compatible LLM client 与 `API.md` 运行时读取。
* `dataset.py`：固定学生问题数据集读取。
* `retrieval.py`：复用 Task1 SQLite FTS5 检索，并扩展同视频邻近片段。
* `prompts.py`：baseline、4 个 agent 和 judge 的 prompt。
* `agents.py`：问题分析、定位器、回答者、检查员的单步逻辑。
* `pipeline.py`：baseline 和 ours 批量运行、JSONL 续跑和按 key 压缩。
* `evaluation.py`：LLM-as-a-Judge、失败重试后的 judgment 压缩与 summary 聚合。
* `persistence.py`：JSONL 读写、稳定 key 和续跑判断。
* `cli.py`：Task2 CLI 参数注册和命令分发。

## 数据流

`dataset -> baseline/ours -> answer JSONL -> judge -> judgment JSONL -> summary`

ours 内部数据流：

`question -> analyst -> retrieval -> locator -> tutor -> inspector -> optional revision -> final answer`

## 扩展方式

新增 agent 时优先在 `agents.py` 增加单步函数，并在 `pipeline.py` 调整编排。新增评分维度时同步修改 `constants.py`、`prompts.py` 和 `evaluation.py`。新增输出格式时优先扩展 `persistence.py`，避免各模块重复写文件逻辑。
