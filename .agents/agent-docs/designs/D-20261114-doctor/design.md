---
title: 环境预检设计
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
type: D
id: D-20261114-doctor
modules:
- doctor
files:
- src/corsi/doctor.py
- src/corsi/doctor_probes.py
- src/corsi/kernel/execution/preflight.py
- src/corsi/substrate/input_resources.py
sources:
- id: S_20_doctor
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: d4af3aaaccf34556fe6ad288260ece969d1650a3
- id: D-20261114-1123-corsi-doctor
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: ca4f13e482c047f955ba27b9ad44880339754d0f
- id: D-20261114-1126-corsi-usage-skills
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 430e9c762aaec52131c969bf9abe06cd35515ea4
- id: F_20261114_1509_doctor-preflight-and-skills
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 03f09b553d267d92af914bc2ed81363d2791d81d
- id: B_20261114_1736_declared-input-resources
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 97f0f404cd6f43bec5020174af1a145b8e288a90
- id: B_20261125_1504_doctor-fixed-gate
  author: longyongliu
  author_email: longyongliu@huawei.com
  git_blob: e714e79d2d5e7db436eb3880ed961d1a2feabb51
---

# 环境预检设计

Doctor 在创建业务资源前核对所选组件、声明输入和必要环境；主动探测必须由明确选项触发。

## 职责与代码

声明式资源检查、主动探测与启动前校验。跨模块接口沿所属 Spec 维护。

```text
./
└── src/corsi/
    ├── doctor.py  # 检查编排与结果
    ├── doctor_probes.py  # 主动探测
    ├── kernel/execution/
    │   └── preflight.py  # 受管组件检查
    └── substrate/
        └── input_resources.py  # 输入声明
```

[doctor.py](../../../../src/corsi/doctor.py) · [doctor_probes.py](../../../../src/corsi/doctor_probes.py) · [preflight.py](../../../../src/corsi/kernel/execution/preflight.py) · [input_resources.py](../../../../src/corsi/substrate/input_resources.py)

## 机制与交接

```mermaid
flowchart TD
用户配置 --> 规范化
规范化 --> 组件输入声明
组件输入声明 --> 环境与资源检查
环境与资源检查 --> 准备交接
```

检查未知组件时不按字段名猜测路径。未声明输入与明确无输入是不同状态；待生成资源由准备计划精确延期。已规范化配置再次检查使用冻结语义，避免将 AHE 固定 Gate 误判为用户覆盖。预检成功不等于模型、远程硬件或整个实验已运行通过。

## 行为契约与经验

- [环境诊断与启动预检规约](../../specs/S-20-doctor.md)


## 配置来源与检查阶段

文件依赖来自显式 input_resources，而不是按 train、manifest 或 source_dir 等字段名猜测；普通标签不应被当作路径。计划生成资源只有字段、路径与类型精确匹配才延迟验证。已经注入固定绑定的配置再次检查时按 frozen 配置解释，不能把框架注入的 Gate 当成用户覆盖；原始配置仍检查用户覆盖权限。详见 [S-20](../../specs/S-20-doctor.md) 与 [S-11](../../specs/S-11-recipe-assembly.md)。

## 来源与署名

原署名与原文 Git blob 保存在 frontmatter 的 `sources`；可用 `git show <git_blob>` 读取。历史验证不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `S_20_doctor` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `D-20261114-1123-corsi-doctor` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `D-20261114-1126-corsi-usage-skills` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `F_20261114_1509_doctor-preflight-and-skills` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `B_20261114_1736_declared-input-resources` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `B_20261125_1504_doctor-fixed-gate` | longyongliu | longyongliu@huawei.com |
