# CLAUDE.md — 3분커리 프로젝트 개발 가이드

> Claude Code가 이 저장소에서 작업할 때 항상 참조하는 규칙 문서.  
> 프로젝트 개요는 `docs/PROJECT_BRIEF.md` 참조.

## 프로젝트 개요

**3분커리 (3-min Curri)** — POSTECH 학생 맞춤형 AI 진로·학술 추천 플랫폼  
스택: Python 3.14 + FastAPI + LiteLLM (백엔드) / React + Vite (프론트엔드)  
환경: GitHub Codespaces (CPU only, GPU 없음)

## 언어 규칙

- 모든 설명·주석·커밋 메시지는 **한국어** 우선
- 코드 식별자(변수·함수·클래스명)는 **영어**
- 키릴 문자·중국어 등 제3언어 절대 사용 금지

---

## MCP 서버 작성 규칙

새 MCP 서버를 만들 때 반드시 이 규칙을 따른다.

### 위치

```
mcp-servers/{기능명}_server.py   # 도메인 중심 기능 (plan-sync 등)
mcp-servers/{기능명}_mcp.py      # 유틸리티성 기능 (learning-summarizer 등)
```

**절대 `.mcp/`, `.continue/mcpServers/` 등 다른 위치에 두지 않는다.**

### 코드 템플릿

```python
#!/usr/bin/env python3
from pathlib import Path
from mcp.server.fastmcp import FastMCP  # 간단한 경우
# 또는: from mcp.server import Server   # 저수준 제어 필요 시

ROOT = Path(__file__).parent.parent  # mcp-servers/ → 프로젝트 루트
mcp = FastMCP("서버명")

@mcp.tool()
def 도구명(인자: str) -> str:
    """도구 설명 — MCP 클라이언트에 표시됨"""
    ...

if __name__ == "__main__":
    mcp.run()
```

> `ROOT = Path(__file__).parent.parent` — mcp-servers/에서 프로젝트 루트까지 2단계

### 등록 (3곳 동시)

새 서버를 만들면 반드시 세 파일 모두 업데이트한다:

| 파일 | 형식 |
|------|------|
| `.vscode/mcp.json` | `"서버명": {"type": "stdio", "command": "python3", "args": ["${workspaceFolder}/mcp-servers/파일명.py"]}` |
| `~/.continue/config.yaml` | `mcpServers:` 블록에 추가 |
| `.devcontainer/continue-config.yaml` | 동일 (devcontainer 템플릿) |

### 현재 MCP 서버 목록

| 파일 | 서버명 | 주요 도구 |
|------|--------|-----------|
| `mcp-servers/plan_sync_server.py` | `plan-sync` | `sync_plan`, `plan_status`, `get_plan_index` |
| `mcp-servers/learning_mcp.py` | `learning-summarizer` | `save_learning`, `list_learnings` |

자세한 사용법: `mcp-servers/README.md`

---

## Continue IDE 규칙 (`.continue/rules/`)

- 워크스페이스 루트의 `.continue/rules/*.md` 파일이 모든 대화에 자동 주입
- `project-brief.md` → `docs/PROJECT_BRIEF.md`의 심링크 (단일 소스 유지)
- **새 규칙 추가**: `.continue/rules/` 아래에 frontmatter 있는 `.md` 파일 생성

```markdown
---
description: 규칙 한 줄 설명
---
규칙 내용
```

- `docs/PROJECT_BRIEF.md`를 수정하면 심링크를 통해 Continue에 즉시 반영

---

## 코드 작성 규칙

### Python (백엔드)

- **LLM 호출**: 반드시 `backend/app/core/llm.py`의 `get_llm_client()` 사용
  - `LLM_PROVIDER` 환경변수로 provider 교체 (코드 수정 불필요)
- **새 엔드포인트**: `backend/app/routers/` 아래 라우터 파일에 추가
- **의존성**: `requirements.txt` 업데이트 후 `pip install -r requirements.txt`
- 타입 힌트 필수, docstring은 한국어로 간결하게

### 보안

- API 키는 `.env`에만, 코드에 하드코딩 절대 금지
- `.env`는 `.gitignore`에 포함됨 — 커밋하지 않는다
- 새 API 키 추가 시 `backend/.env.example`에 주석과 함께 예시 추가

### 파일 구조 규칙

```
backend/app/core/     — 핵심 비즈니스 로직 (FDV, 베이지안, 매칭)
backend/app/routers/  — FastAPI 라우터
data/processed/       — JSONL 데이터 (courses, labs)
docs/plans/           — dev_plan.md 원본 + plan_*.md 분할본
mcp-servers/          — MCP 서버 전용 디렉토리
knowledge-base/       — 개발 과정에서 축적한 기술 문서
```

---

## LLM Provider 전략

```
일반 코딩/질의 (< 10KB)  → Groq (Llama 4 Scout 17B) — TPM 6K/min
대용량 문서 첨부 (> 10KB) → OpenRouter (Qwen3 235B / Coder 480B) — TPM 제한 없음
프로덕션 보고서 생성       → LiteLLM → Groq (LLM_PROVIDER 환경변수로 교체)
```

백엔드 provider 교체: `backend/.env`의 `LLM_PROVIDER` 값만 변경하면 됨.

---

## 개발 워크플로우

### 백엔드 서버 실행

```bash
cd backend && uvicorn app.main:app --reload --port 8000
```

### 계획 파일 동기화

`docs/plans/dev_plan.md` 수정 후:
```bash
# Claude Code 에이전트 모드에서
# mcp-servers/plan_sync_server.py → sync_plan 도구 호출
```

### 학습 내용 저장

```bash
# Claude Code 에이전트 모드에서
# mcp-servers/learning_mcp.py → save_learning 도구 호출
# 도메인: ai-agent | backend | frontend | devops
```

### git 커밋 규칙

```
feat: 새 기능 추가
fix: 버그 수정
refactor: 기능 변경 없는 코드 개선
docs: 문서/주석 수정
chore: 빌드·설정·도구 변경
```

---

## 참조 문서

| 문서 | 내용 |
|------|------|
| `docs/PROJECT_BRIEF.md` | 프로젝트 요약 (AI 컨텍스트용) |
| `docs/plans/dev_plan.md` | 전체 개발 계획 원본 |
| `docs/plans/plan_pipeline.md` | 시스템 파이프라인 상세 |
| `knowledge-base/devops/open-source-llm-serving.md` | LLM provider 비교 |
| `knowledge-base/devops/continue-context-management.md` | Continue IDE 설정 |
| `mcp-servers/README.md` | MCP 서버 목록 및 규칙 |
