# Spec Kit Core

Spec Kit Core は仕様駆動開発向けの 8 つの Skill と、再開可能なワークフローを提供します。
エンジンは進捗を保存し、コーディングエージェント（Harness）が Skill を実行して結果を返します。

`uv` と Git を用意し、このフォークの検証済みコミットまたはタグから導入します。

```bash
uvx --from 'git+https://github.com/bigsmartben/spec-kit@<commit-or-tag>' speckit-install
```

Harness でプロジェクトを開き、`speckit-init` を実行します。
Core は `.specify/` に配置され、Harness の規約に従って Skill が公開されます。
コマンドを `PATH` に追加する必要はありません。

[クイックスタート](docs/quickstart.md) · [English](README.md) · [简体中文](README.zh-CN.md) · [한국어](README.ko.md)
