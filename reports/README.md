# Task3 报告交付

## 生成聚合分析产物

```powershell
.\.venv\Scripts\python.exe -m edu_agents report `
  --baseline "qa-results/full-real/baseline.jsonl" `
  --ours "qa-results/full-real/ours.jsonl" `
  --judgments "qa-results/full-real/judgments.jsonl" `
  --output-dir "reports/task3/generated"
```

## 编译报告

```powershell
xelatex -interaction=nonstopmode -halt-on-error full-report.tex
xelatex -interaction=nonstopmode -halt-on-error full-report.tex
xelatex -interaction=nonstopmode -halt-on-error short-report.tex
```

编译命令需要在 `reports/task3` 目录内执行。完整版包含引用与交叉引用，建议至少运行两轮 XeLaTeX。
