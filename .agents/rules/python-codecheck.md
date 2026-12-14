---
description: CO-RSI 上游 OpenLiBing Python CodeCheck 高频规则（编写和修改 Python 代码时遵守）
---

# Python CodeCheck 高频规则

修改或新增 `.py` 文件时，除通过 `ruff check` 外，还须遵守以下上游 OpenLiBing CodeCheck 高频规则：

- **G.FMT.02（单行长度 ≤ 120 字符）**：每行严格不超过 120 字符；长 Prompt 或字符串使用括号内相邻字符串拼接折行，不用 `# ruff: noqa: E501` 绕过。
- **G.FMT.04（切片冒号前无空格）**：切片写法为 `items[start:end]`，禁止 `items[start : end]`。当边界含一元负号或表达式（如 `-self.window_size`、`end + 1`）时，先提取局部变量再切片（`items[-window_size:]`、`text[start:stop]`），同时满足 `ruff` 与 CodeCheck。
- **G.EXP.04（推导式与生成器表达式保持简单）**：推导式和生成器表达式不超过 2 个子句，且单个子句不得跨多行（多条件 `and`/`or` 换行过滤会触发告警）；逻辑稍复杂时直接改写为显式 `for` 循环。
- **G.TYP.07（字典取值避免裸 `d[key]`）**：读取字典值时使用 `d.get(key)`、`for k, v in sorted(d.items()):` 或显式捕获 `KeyError`；即使在 `for k in sorted(d):` 循环内，直接 `d[k]` 仍会触发静态检查。
- **G.ERR.13（捕获异常后避免直接重抛）**：不要写只含单行 `raise` 的 `except` 分支；确认异常不在后续 `except` 父类范围内时直接让其自然传播。
- **G.OPR.04（不使用海象运算符 `:=`）**：用常规赋值语句或辅助函数替代推导式/条件中的 `:=`。
- **结构与表达式简洁度**：
  - 避免过深或过于复杂的布尔表达式（`pyproject.toml` 同步限制 `max-bool-expr = 3`），按需拆为临时变量或早返回。
  - 不将 `lambda` 赋值给变量，改用 `def`。
  - 嵌套函数/类定义前后保持规范空行。

```python
# ❌ 触发 G.EXP.04 / G.FMT.04 / G.TYP.07 / G.OPR.04 / G.ERR.13
retryable = [
    n
    for n in nodes.values()
    if n.status == "needs_retry"
    and not n.children_ids
    and n.attempt <= max_retries
]
window = items[-self.window_size :]
slice_text = chunk[start : end + 1]
for depth in sorted(depth_counts):
    counts = depth_counts[depth]
entries = [entry for s in slots if (entry := outcomes.get(s)) is not None]
try:
    run_step()
except BudgetExhausted:
    raise
except FAILURES as exc:
    handle(exc)

# ✅ 推荐写法
retryable = []
for n in nodes.values():
    if n.status != "needs_retry" or n.children_ids:
        continue
    if n.attempt <= max_retries:
        retryable.append(n)

window_size = self.window_size
window = items[-window_size:]
stop = end + 1
slice_text = chunk[start:stop]

for depth, counts in sorted(depth_counts.items()):
    ...

entries = []
for s in slots:
    entry = outcomes.get(s)
    if entry is not None:
        entries.append(entry)

try:
    run_step()
except FAILURES as exc:
    handle(exc)
```
