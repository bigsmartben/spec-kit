# Spec Kit Core

Spec Kit Core 提供八个用于规格驱动开发的 Skill，以及可暂停和恢复的工作流。
引擎保存执行进度，编码助手（Harness）执行 Skill 并回报结果。Core 不会安装或启动编码助手。

安装 `uv` 和 Git 后，从本 fork 中已验证的提交或标签安装全局引导 Skill：

```bash
uvx --from 'git+https://github.com/bigsmartben/spec-kit@<commit-or-tag>' speckit-install
```

在 Harness 中打开项目并调用 `speckit-init`。它会将 Core 安装到 `.specify/`，
按当前 Harness 的约定注册八个 Skill，并验证工作流交接。不需要向 `PATH` 添加命令。

主流程为 **Specify → 人工审核 → Task → Implement**。Specify 冻结需求、原型和验收契约；
Task 生成可追溯的工作包；Implement 自主选择技术方案，完成工作并记录验收证据。

参见[安装说明](docs/installation.md)、[快速上手](docs/quickstart.md)和[从 1.x 迁移](docs/upgrade.md)。
其他语言：[English](README.md) · [日本語](README.ja.md) · [한국어](README.ko.md)。
