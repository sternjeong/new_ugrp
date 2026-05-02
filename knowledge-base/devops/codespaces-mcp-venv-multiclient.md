# Codespaces MCP 환경 안정화 — 가상환경 + 다중 클라이언트 연결

**도메인**: devops
**작성일**: 2026-05-02 10:15
**최근 수정**: 2026-05-02 10:15
**버전**: v1

---

## 문제 상황

GitHub Codespaces에서 MCP 서버를 Python 절대 경로(`/usr/local/python/3.12.1/bin/python3`)로 등록했을 때 두 가지 문제가 잠재했다.

첫째, Codespaces는 단순 재시작(restart)과 컨테이너 리빌드(rebuild)를 구분해야 한다. 재시작은 상태가 보존되지만, devcontainer 설정 변경 등으로 리빌드가 발생하면 시스템 Python에 `pip install`로 설치한 패키지(`mcp`)가 유실된다. 절대 경로에 버전 번호(`3.12.1`)가 박혀 있어 Python 버전 업데이트 시 경로 자체가 깨지는 부가 위험도 있었다.

둘째, MCP 서버가 Claude Code 전용으로만 등록되어 있었다. GitHub Copilot Chat(VS Code)도 MCP 프로토콜을 지원하지만 설정 파일 위치와 형식이 달라 별도 구성이 필요했다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| Codespaces restart vs rebuild | restart는 컨테이너 상태 보존, rebuild는 이미지 재생성으로 pip 패키지 유실. /workspaces 볼륨만 rebuild 후에도 살아남음 |
| 프로젝트 내 가상환경(.venv) | /workspaces 내에 생성한 .venv는 rebuild 후에도 유지됨. 패키지와 경로를 함께 고정하는 가장 안정적인 방법 |
| postCreateCommand | .devcontainer/devcontainer.json의 postCreateCommand로 rebuild 시 venv 자동 재생성 및 패키지 설치를 보장 |
| Copilot MCP 설정 파일 | .vscode/mcp.json에 servers를 정의. ${workspaceFolder} 변수를 지원해 절대 경로 하드코딩 없이 portable하게 구성 가능 |
| Claude Code MCP 설정 파일 | ~/.claude.json에 저장, claude mcp add/remove 명령으로만 변경. ${workspaceFolder} 미지원으로 절대 경로 사용 |

---

## 핵심 용어

- **가상환경(venv)**: 프로젝트별로 독립된 Python 패키지 공간. 시스템 Python과 분리되어 패키지 충돌과 경로 문제를 방지
- **postCreateCommand**: devcontainer.json 설정. Codespaces 컨테이너가 새로 만들어질 때 자동 실행할 명령어를 지정
- **컨테이너 리빌드(rebuild)**: Codespaces 환경을 처음부터 다시 구성하는 것. /workspaces 외의 설치 파일이 초기화됨
- **${workspaceFolder}**: VS Code가 제공하는 변수. 현재 열린 프로젝트 폴더의 절대 경로로 자동 치환되어 하드코딩을 피할 수 있음

---

## 상세 설명

Codespaces의 파일시스템은 두 계층으로 나뉜다. 컨테이너 이미지 레이어(시스템 Python, apt 패키지 등)는 rebuild 시 초기화되고, `/workspaces` 마운트 볼륨은 rebuild 후에도 유지된다. 따라서 pip로 설치한 패키지는 rebuild 후 유실되지만, `/workspaces` 안에 만든 `.venv`는 살아남는다.

해결책은 프로젝트 루트에 가상환경을 생성하는 것이다(`python3 -m venv .venv`). 이렇게 하면 패키지가 `/workspaces/2026-UGRP/.venv/lib/` 아래에 저장되어 볼륨과 함께 유지되고, Python 실행 경로도 `/workspaces/2026-UGRP/.venv/bin/python`으로 버전에 무관하게 고정된다.

두 클라이언트의 MCP 설정 방식은 다르다. Copilot(VS Code)은 `.vscode/mcp.json`을 읽으며 `${workspaceFolder}` 변수를 지원해 이식성이 좋다. Claude Code는 번들 CLI 바이너리를 통해 `~/.claude.json`에 절대 경로로 등록한다. 두 파일을 모두 유지하면 하나의 MCP 서버를 두 AI 클라이언트에서 동시에 사용할 수 있다.

마지막 방어선으로 `.devcontainer/devcontainer.json`의 `postCreateCommand`에 venv 생성과 pip install을 등록해두면, 만에 하나 `.venv`가 없어지는 상황(초기 클론 등)에서도 자동으로 복구된다.

---

## 코드 예제

```python
# 1. 프로젝트 내 가상환경 생성 및 패키지 설치
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

```python
# 2. .vscode/mcp.json — Copilot Chat 연결 (${workspaceFolder} 사용)
{
  "servers": {
    "learning-summarizer": {
      "type": "stdio",
      "command": "${workspaceFolder}/.venv/bin/python",
      "args": ["${workspaceFolder}/mcp-servers/learning_mcp.py"]
    }
  }
}
```

```python
# 3. .devcontainer/devcontainer.json — rebuild 후 자동 복구
{
  "name": "2026-UGRP",
  "postCreateCommand": "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
}
```

```python
# 4. Claude Code MCP 재등록 (venv 경로로)
CLAUDE=~/.vscode-remote/extensions/anthropic.claude-code-*/resources/native-binary/claude
$CLAUDE mcp remove learning-summarizer -s user
$CLAUDE mcp add learning-summarizer -s user \
  -- /workspaces/2026-UGRP/.venv/bin/python /workspaces/2026-UGRP/mcp-servers/learning_mcp.py
```

---

## 실전 팁

- .venv는 반드시 .gitignore에 추가할 것 — 수백 MB의 바이너리를 커밋하는 실수를 방지
- Copilot의 ${workspaceFolder}는 VS Code가 열린 루트 폴더를 가리킴 — 멀티루트 워크스페이스에서는 주의
- Claude Code는 ${workspaceFolder}를 지원하지 않으므로 절대 경로 필수. 경로 변경 시 mcp remove → mcp add 재실행
- rebuild와 restart 차이: VS Code 팔레트에서 'Rebuild Container'는 이미지 재생성, 'Restart'는 단순 재시작
- postCreateCommand는 Codespaces 최초 생성 및 rebuild 시에만 실행됨 — restart에는 실행되지 않음

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-02 10:15 | 초기 작성 |

---

## 다음 단계

새로운 MCP 스킬 추가 시 requirements.txt에 의존성 추가 후 .venv에도 설치할 것 / Claude Code mcp add는 경로 변경 시마다 수동 재등록 필요 — 자동화 스크립트 검토
