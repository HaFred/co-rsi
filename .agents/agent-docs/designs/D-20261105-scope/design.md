---
title: Scope 权限设计
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
type: D
id: D-20261105-scope
modules:
- scope
files:
- src/corsi/substrate/storage/scope_guard.py
- src/corsi/adapters/workers/agentic/workspace.py
sources:
- id: S_03_surface-permissions
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: c4e78db62f470caf42eac1aa4f26e26626b245ec
- id: B_20261126_1210_duplicate-scope-inputs
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: fe22e4135b8b8c96d1a6cb229d97bc779c224a6d
- id: B_20261117_2317_worker-readonly-precedence
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 17b32abe40d2cd15800e0c9ade9a4742668c3c19
---

# Scope 权限设计

ScopeGuard 为每个路径求出访问权限，候选提交与 Worker 暂存共同使用这份规则。

## 职责与代码

文件可见性、只读优先级与实际差异约束。跨模块接口沿所属 Spec 维护。

```text
./
└── src/corsi/
    ├── substrate/storage/
    │   └── scope_guard.py  # 规则匹配与违规报告
    └── adapters/workers/agentic/
        └── workspace.py  # 受限暂存与写回
```

[scope_guard.py](../../../../src/corsi/substrate/storage/scope_guard.py) · [workspace.py](../../../../src/corsi/adapters/workers/agentic/workspace.py)

## 机制与交接

```mermaid
flowchart TD
路径规则 --> 可见文件
可见文件 --> Worker暂存
Worker暂存 --> 实际Diff
实际Diff --> 权限复核
```

多个规则重叠时只读约束优先，未授权路径不会因为 Filter 放行而变成可写。Scope 是文件能力边界；宿主进程的操作系统隔离由沙箱提供。重复声明的输入按实际文件去重，避免重复展开大资源。

## 行为契约与经验

- [Scope 路径权限规约](../../specs/S-03-surface-permissions.md)


## 权限优先级与输入体积

Worker 暂存可写集合扣除 no_access 和 readonly，后续写回审计再次执行同一权限边界；Filter 不代替底座授权。大只读输入在父本、候选及 runtime 请求内重复展开会同时放大文件与内存，不能只看 RSS 就判断泄漏。当前 wire 在单次载荷内去重并保持自包含与摘要校验，旧内联格式继续可读；这不等于跨调用快照去重，也不减少 Agent 获准读取的知识。详见 [S-03](../../specs/S-03-surface-permissions.md) 与 [S-10](../../specs/S-10-managed-execution.md)。

## 来源与署名

原署名与原文 Git blob 保存在 frontmatter 的 `sources`；可用 `git show <git_blob>` 读取。历史验证不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `S_03_surface-permissions` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `B_20261126_1210_duplicate-scope-inputs` | guoyork | yongkang_guo@pku.edu.cn |
| `B_20261117_2317_worker-readonly-precedence` | zhangzhongteng | zhangzhongteng1@huawei.com |
