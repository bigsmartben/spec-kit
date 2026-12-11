# Spec Kit Core

Spec Kit Core는 명세 기반 개발을 위한 Skill 8개와 재개 가능한 워크플로를 제공합니다.
엔진은 진행 상태를 저장하며, 코딩 에이전트(Harness)가 Skill을 실행하고 결과를 반환합니다.

`uv`와 Git을 준비하고, 이 포크에서 검증된 커밋 또는 태그를 사용하여 설치합니다.

```bash
uvx --from 'git+https://github.com/bigsmartben/spec-kit@<commit-or-tag>' speckit-install
```

Harness에서 프로젝트를 열고 `speckit-init`을 실행합니다. Core 파일은 `.specify/`에
설치되고 Skill은 Harness의 규칙에 따라 등록됩니다. `PATH`에 명령을 추가할 필요가 없습니다.

[빠른 시작](docs/quickstart.md) · [English](README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)
