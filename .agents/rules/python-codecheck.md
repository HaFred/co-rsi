---
description: CO-RSI 上游 OpenLiBing Python CodeCheck 人工自检规则（无法由本地 Linter 静态判定的部分）
---

# Python CodeCheck 人工自检规则

`G.FMT.02` / `G.FMT.04` / `G.EXP.04` / `G.OPR.04` / `G.TYP.08` / `G.ERR.07` / `G.ERR.09` / `G.ERR.13` / `G.TES.01` / `G.CLS.07` / `G.CLS.11` / `G.NAM.01` / `G.NAM.04` / `G.FMT.03` / `G.LOG.02` / `G.VAR.03` 与复杂度上限已由 `pyproject.toml` Ruff 配置与 Stop hook（`scripts/agent_lint/python_rules.py`）自动拦截，修改生产 `.py` 文件时另须人工自检以下无法静态精准判定的规则：

- **G.TYP.07（字典取值避免裸 `d[key]`）**：读取已知或动态键的字典值时，优先使用 `d.get(key)`、`for k, v in sorted(d.items()):` 或显式捕获 `KeyError`；即使在 `for k in sorted(d):` 循环内，直接 `d[k]` 仍会触发上游 CodeCheck 告警。
- **G.ERR.13（父类捕获前保留显式穿透守卫）**：无意义的末支 `except E: raise` 会被 Ruff `TRY203` 拦下；只有紧跟更宽泛父异常 `except`（如 `except ExecutionUncertain: raise` 后接 `except Exception:`）时才保留显式重抛。

```python
# ❌ 触发 G.TYP.07
for depth in sorted(depth_counts):
    counts = depth_counts[depth]

# ✅ 推荐写法
for depth, counts in sorted(depth_counts.items()):
    ...
```
