# mcp-servers/ — 프로젝트 MCP 서버

MCP(Model Context Protocol) 서버를 보관하는 단일 디렉토리.  
Anthropic 표준 프로토콜이므로 Continue, VS Code GitHub Copilot, Cursor, Claude Desktop 등 모든 MCP 클라이언트에서 동일하게 사용할 수 있다.

## 서버 목록

| 파일 | 서버명 | 도구 | 설명 |
|------|--------|------|------|
| `plan_sync_server.py` | `plan-sync` | `sync_plan`, `plan_status`, `get_plan_index` | dev_plan.md 변경 시 분할 파일 자동 갱신 |
| `learning_mcp.py` | `learning-summarizer` | `save_learning`, `list_learnings`, `get_learning` | 학습 내용을 knowledge-base에 구조화해 저장 |

## 새 MCP 서버 추가 규칙

1. `mcp-servers/` 안에 `{기능명}_server.py` 또는 `{기능명}_mcp.py`로 추가
2. `FastMCP` (간단) 또는 `mcp.server.Server` (저수준) 사용
3. ROOT 경로: `Path(__file__).parent.parent` → 프로젝트 루트
4. 다음 세 곳에 동시 등록:

| 클라이언트 | 설정 파일 |
|-----------|----------|
| VS Code / GitHub Copilot | `.vscode/mcp.json` |
| Continue IDE | `~/.continue/config.yaml` + `.devcontainer/continue-config.yaml` |

## plan-sync 사용법

1. `docs/plans/dev_plan.md` 수정
2. Continue 에이전트 모드 또는 Claude Code에서 `sync_plan` 도구 호출
3. `plan_status`로 동기화 확인

## learning-summarizer 사용법

Claude Code 또는 Continue에서:
- `save_learning`: 새 학습 내용 저장 (도메인: ai-agent / backend / frontend / devops)
- `list_learnings`: 도메인별 저장된 학습 목록 조회
- `get_learning`: 특정 학습 내용 읽기
