# Image Gen 提示词：系统流程图

## 目标

生成一张中文论文级白底系统流程图，用于 Task3 研究报告。流程图只呈现“视频 → 知识库 → 问答 → 评测”的项目主流程，以及 ours 的 4-agent 内部链路，不包含报告生成节点。

## Prompt

Use case: infographic-diagram
Asset type: Chinese research report system pipeline figure
Primary request: Generate a clean, publication-quality Chinese flowchart for a teaching-video multi-agent QA evaluation system.
Style/medium: academic conference paper figure, crisp white background, vector-like diagram aesthetics, clean module boxes, thin arrows, restrained visual hierarchy.
Composition/framing: landscape 16:9, two-layer pipeline. Top layer is the main system pipeline. Bottom layer expands the Ours multi-agent chain. Keep generous spacing and avoid crowded text.
Color palette: white background; dark gray text; module boxes with subtle blue, green, and orange accents only.

Text (verbatim, keep every Chinese label exact and legible):
Top layer title: "系统总流程"
Top layer nodes, left to right:
1. "教学视频"
2. "结构化知识库"
3. "问答对比"
4. "自动评测"

Inside "结构化知识库", include small sublabels:
"Whisper 转写"
"关键帧抽取"
"视觉分析/OCR"
"SQLite FTS5"

Inside "问答对比", show two branches:
"Baseline 直接回答"
"Ours 多智能体"

Bottom layer title: "Ours 多智能体链路"
Bottom layer nodes, left to right:
1. "问题分析/改写"
2. "定位器"
3. "苏格拉底式回答"
4. "检查员"
5. "最终回答"

Small evidence labels near the arrows:
"时间戳"
"视频上下文"
"评分维度"

Constraints:
- The figure must contain only the labels listed above; do not add any other text.
- Chinese text must be sharp, readable, and spelled exactly as provided.
- Do not include report generation, LaTeX, PDF, appendix, UI, dashboards, people, icons with faces, or decorative backgrounds.
- Do not use gradients, shadows, 3D effects, clipart, watermarks, logos, or dense paragraphs.
- Keep the design clean enough for a LaTeX research report.
