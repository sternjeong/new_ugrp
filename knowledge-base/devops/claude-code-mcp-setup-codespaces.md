# Claude Code MCP 서버 설정 (Codespaces 환경)

**도메인**: devops
**작성일**: 2026-05-02 07:48
**최근 수정**: 2026-05-02 07:48
**버전**: v1

---

## 문제 상황

GitHub Codespaces 환경에서 Python 기반 MCP 서버를 Claude Code VSCode 익스텐션에 연결하려 했으나, `/mcp` 명령에서 서버가 인식되지 않는 문제가 발생했다.

`~/.claude/settings.json`과 `.claude/settings.local.json`에 `mcpServers` 설정을 직접 작성했지만 전혀 반영되지 않았다. 또한 `claude` 명령어가 PATH에 없어서 `claude mcp add`를 바로 사용할 수도 없었다.

JSON 파일에 `//` 주석을 추가했다가 "Invalid or malformed JSON" 파싱 오류가 발생하는 부차적인 문제도 겪었다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| 실제 설정 파일 | Claude Code VSCode 익스텐션의 MCP 설정은 ~/.claude/settings.json이 아닌 ~/.claude.json에 저장된다 |
| 번들 CLI 바이너리 | Codespaces에서 claude 명령은 PATH에 없고, 익스텐션 폴더 안에 번들로 존재한다 (~/.vscode-remote/extensions/anthropic.claude-code-*/resources/native-binary/claude) |
| MCP 등록 방법 | 파일 직접 편집이 아닌 반드시 `claude mcp add` 명령으로 등록해야 ~/.claude.json에 정상 반영된다 |
| MCP 스코프 | -s user 옵션으로 사용자 전역 등록, -s local이면 프로젝트 local 등록 (.claude/settings.local.json) |
| JSON 주석 불가 | 표준 JSON은 // 주석을 지원하지 않으며, 주석이 있으면 파싱 오류로 설정 전체가 무효화된다 |
| MCP 연결 검증 | `claude mcp list` 실행 시 '✓ Connected' 표시로 서버 정상 기동 확인 가능 |

---

## 상세 설명

Claude Code VSCode 익스텐션은 Codespaces 컨테이너 안에 자체 CLI 바이너리를 번들로 포함하고 있으며, 이 바이너리가 MCP 설정의 실질적인 관리 주체다. 설정의 저장 위치는 `~/.claude.json`으로, 이 파일은 기능 플래그, 계정 정보, MCP 서버 목록을 함께 관리한다.

`~/.claude/settings.json`은 권한(permissions)이나 훅(hooks) 등 다른 설정을 위한 파일이며 MCP 등록에는 사용되지 않는다. 따라서 이 파일을 아무리 수정해도 `/mcp` 목록에는 반영되지 않는다.

올바른 등록 절차는 번들 바이너리를 직접 호출하여 `mcp add` 명령을 실행하는 것이다. `-s user` 스코프를 사용하면 `~/.claude.json`에 전역 등록되어 모든 프로젝트에서 사용 가능하다. MCP 서버 자체의 stdout 오염(일반 print문 혼재)도 프로토콜 파싱 오류를 유발하므로 주의해야 한다.

---

## 코드 예제

```python
# 번들 바이너리 경로 확인
find ~/.vscode-server -name 'claude' -type f 2>/dev/null
# 결과 예시: ~/.vscode-remote/extensions/anthropic.claude-code-2.1.126-linux-x64/resources/native-binary/claude
```

```python
# MCP 서버 등록 (-s user: 전역, -s local: 프로젝트)
CLAUDE=~/.vscode-remote/extensions/anthropic.claude-code-*/resources/native-binary/claude

$CLAUDE mcp add <서버이름> -s user -- <python경로> <서버스크립트경로>
```

```python
# 등록 확인
$CLAUDE mcp list
# 정상 시 출력: <서버이름>: <command> - ✓ Connected
```

```python
# Python 경로 확인 (절대경로 필수)
which python3
# Codespaces 예시: /usr/local/python/3.12.1/bin/python3
```

---

## 실전 팁

- claude mcp add 등록 후 반드시 Developer: Reload Window (Ctrl+Shift+P)를 해야 /mcp 목록에 반영된다
- MCP 서버 Python 코드에 print()문이 있으면 stdout이 오염되어 프로토콜 파싱 실패 — 로깅은 stderr로만 해야 한다
- JSON 설정 파일에는 절대 // 주석을 쓰지 말 것 — 파일 전체가 무효화된다
- 주의: Codespaces 재시작 시 Python PATH가 바뀔 수 있으므로 which python3로 절대경로를 항상 확인 후 등록할 것
- mcp add 시 -- 구분자 뒤에 command와 args를 순서대로 입력해야 한다 (-- <command> <arg1> <arg2>)

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-02 07:48 | 초기 작성 |

---

## 다음 단계

MCP 서버에 새로운 tool 추가하기 / knowledge-base 인덱스(index.md) 자동 갱신 기능 구현 / Codespaces 재시작 후 Python 경로 자동 재등록 스크립트 작성
