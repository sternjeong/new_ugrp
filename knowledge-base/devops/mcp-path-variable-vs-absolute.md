# MCP 경로 설정 — 변수 vs 고정 경로, 루트 폴더 개념

**도메인**: devops
**작성일**: 2026-05-02 10:25
**최근 수정**: 2026-05-02 10:25
**버전**: v1

---

## 문제 상황

Claude Code와 GitHub Copilot의 MCP 설정 파일이 서버 경로를 저장하는 방식이 달라서 혼란이 생겼다. Copilot은 `${workspaceFolder}` 변수를 써서 어느 환경에서나 동작하지만, Claude Code는 절대 경로 문자열을 그대로 저장해 경로가 바뀌면 수동 재등록이 필요하다. 또한 두 도구 모두 "루트 폴더"를 기준으로 경로를 잡는데, 루트 폴더가 정확히 무엇인지, Codespaces에서 어떻게 확인하는지 명확히 알 필요가 있었다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| ${workspaceFolder} (동적 변수) | VS Code가 .vscode/mcp.json을 읽을 때 실시간으로 실제 경로로 치환. 환경이 달라져도 올바른 경로를 가리킴 |
| Claude Code 절대 경로 (고정 문자열) | claude mcp add 실행 시점의 경로가 ~/.claude.json에 문자열로 저장. 경로 변경 시 mcp remove → mcp add 재실행 필요 |
| 루트 폴더 (Root Folder) | VS Code에서 현재 열려 있는 프로젝트의 최상위 디렉토리. ${workspaceFolder}가 가리키는 곳이며 .vscode/, .git/ 등이 위치함 |
| Codespaces 루트 폴더 경로 | /workspaces/[레포지토리명] 형태. 레포 이름이 바뀌지 않는 한 고정되어 안정적 |

---

## 핵심 용어

- **루트 폴더(Root Folder)**: VS Code에서 열어 놓은 프로젝트의 가장 상위 폴더. 모든 상대 경로의 기준점이 됨
- **${workspaceFolder}**: VS Code 설정 파일에서 쓸 수 있는 변수. 실행 시 루트 폴더의 절대 경로로 자동 치환됨
- **절대 경로**: /workspaces/2026-UGRP/.venv/bin/python처럼 루트(/)부터 시작하는 전체 경로. 환경이 달라지면 깨질 수 있음

---

## 상세 설명

Copilot의 `.vscode/mcp.json`은 VS Code 설정 파일로, `${workspaceFolder}` 같은 변수를 지원한다. VS Code가 이 파일을 읽는 매 순간 변수를 실제 경로로 치환하므로, Codespaces를 새로 만들거나 레포를 다른 위치에 클론해도 설정 파일을 수정할 필요가 없다.

반면 Claude Code의 `claude mcp add` 명령은 실행 시점의 절대 경로를 `~/.claude.json`에 문자열로 저장한다. 이후 경로가 변경되면 Claude Code는 이를 감지하지 못하고 예전 경로로 계속 접근을 시도해 연결에 실패한다. 재등록이 필요한 실제 시나리오는 Codespaces를 새로 생성해 레포 경로가 달라지거나, `.venv`를 삭제 후 다른 위치에 재생성하는 경우다.

루트 폴더는 VS Code의 탐색기(Explorer) 사이드바 최상단에 표시되는 폴더이며, 터미널을 열면 기본적으로 이 경로에서 시작한다. GitHub Codespaces에서는 `/workspaces/[레포명]` 형태로 고정되어 있어, 레포 이름이 바뀌지 않는 한 안정적이다.

---

## 코드 예제

```python
# 현재 루트 폴더 확인 방법 (터미널)
pwd                          # /workspaces/2026-UGRP
git rev-parse --show-toplevel # /workspaces/2026-UGRP
```

```python
# Copilot: 변수 사용 → 경로 변경에 자동 대응
# .vscode/mcp.json
{
  "servers": {
    "learning-summarizer": {
      "command": "${workspaceFolder}/.venv/bin/python",
      "args": ["${workspaceFolder}/mcp-servers/learning_mcp.py"]
    }
  }
}
```

```python
# Claude Code: 절대 경로 고정 → 경로 변경 시 재등록 필요
# 재등록 방법
CLAUDE=~/.vscode-remote/extensions/anthropic.claude-code-*/resources/native-binary/claude
$CLAUDE mcp remove learning-summarizer -s user
$CLAUDE mcp add learning-summarizer -s user \
  -- $(pwd)/.venv/bin/python $(pwd)/mcp-servers/learning_mcp.py
```

---

## 실전 팁

- claude mcp add 재등록 시 경로를 직접 타이핑하지 말고 $(pwd)를 활용하면 현재 위치 기반으로 자동 입력됨
- Codespaces에서 루트 폴더는 /workspaces/[레포명]으로 레포 이름이 같으면 항상 동일 — 현재 환경에서는 재등록 빈도가 낮음
- VS Code 탐색기 사이드바 최상단 폴더명 = 루트 폴더 이름으로 빠르게 확인 가능

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-02 10:25 | 초기 작성 |

---

## 다음 단계

Claude Code mcp add 재등록을 자동화하는 쉘 스크립트 작성 검토 (setup.sh 등)
