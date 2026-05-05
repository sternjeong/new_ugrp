# MCP 서버 개발 규칙 (프로젝트 표준)

> 작성: 2026-05-05 | 실전 적용 기반

## 디렉토리 규칙

```
mcp-servers/           ← 모든 MCP 서버의 유일한 위치
  plan_sync_server.py  — dev_plan.md 분할 파일 동기화
  learning_mcp.py      — knowledge-base 학습 기록
  README.md            — 서버 목록 + 추가 규칙
```

**금지 위치**: `.mcp/`, `.continue/mcpServers/`, `scripts/`

### 이유

MCP는 Anthropic 표준 프로토콜 — Continue, VS Code GitHub Copilot, Cursor, Claude Desktop이 동일 서버를 공유한다.  
`.mcp/`처럼 숨김 디렉토리나 `.continue/mcpServers/`처럼 클라이언트 전용 위치에 두면 오해를 유발하고 등록 누락이 생긴다.

---

## ROOT 경로 계산

```python
ROOT = Path(__file__).parent.parent  # mcp-servers/ → 프로젝트 루트
```

### ⚠️ 자주 하는 실수

| 위치 | 잘못된 코드 | 올바른 코드 |
|------|------------|------------|
| `mcp-servers/server.py` | `parent.parent.parent` → `/workspaces/` (틀림) | `parent.parent` → 프로젝트 루트 ✓ |
| `.mcp/server.py` | `parent.parent.parent` → `/workspaces/` (틀림) | `parent.parent` → 프로젝트 루트 ✓ |

`mcp-servers/`는 프로젝트 루트 바로 아래에 있으므로 **항상 `parent.parent`**.

---

## 코드 템플릿

### FastMCP (간단한 도구)

```python
#!/usr/bin/env python3
from pathlib import Path
from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).parent.parent
mcp = FastMCP("서버명")

@mcp.tool()
def 도구명(인자: str) -> str:
    """도구 설명 — MCP 클라이언트 UI에 표시됨"""
    ...

if __name__ == "__main__":
    mcp.run()
```

### mcp.server.Server (저수준 제어)

```python
#!/usr/bin/env python3
import asyncio
from pathlib import Path
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

ROOT = Path(__file__).parent.parent
server = Server("서버명")

@server.list_tools()
async def list_tools() -> list[Tool]:
    return [Tool(name="도구명", description="설명", inputSchema={...})]

@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    ...

async def main():
    async with stdio_server() as (r, w):
        await server.run(r, w, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 등록 위치 — 3곳 동시 업데이트

새 서버를 추가하면 반드시 세 파일 모두 업데이트한다.

### `.vscode/mcp.json`

```json
{
  "servers": {
    "서버명": {
      "type": "stdio",
      "command": "python3",
      "args": ["${workspaceFolder}/mcp-servers/파일명.py"]
    }
  }
}
```

venv Python을 써야 하면 `"command": "${workspaceFolder}/.venv/bin/python"` 사용.

### `~/.continue/config.yaml` 및 `.devcontainer/continue-config.yaml`

```yaml
mcpServers:
  - name: 서버명
    command: python3
    args:
      - /workspaces/2026-UGRP/mcp-servers/파일명.py
    env: {}
```

두 파일은 내용이 동일해야 한다 (devcontainer 템플릿이 복사됨).

---

## Continue .continue/rules/ 폴더와의 차이

| | `.continue/rules/` | `mcp-servers/` |
|--|-------------------|----------------|
| 목적 | AI 대화에 컨텍스트 자동 주입 | AI가 능동적으로 호출하는 도구 |
| 트리거 | 대화 시작 시 자동 | 에이전트 모드에서 명시적 호출 |
| 형식 | Markdown (frontmatter 포함) | Python MCP 서버 |

---

## 참조

- [Continue IDE 컨텍스트 관리](./continue-context-management.md)
- [mcp-servers/README.md](../../mcp-servers/README.md)
- [CLAUDE.md](../../CLAUDE.md)
