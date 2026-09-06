# CLAUDE.md — 3분커리 개발 가이드

## 프로젝트 코어
- 3분커리: POSTECH 맞춤형 AI 진로 추천 플랫폼
- Stack: FastAPI(Py 3.14) + LiteLLM + Groq / React + Vite
- Env: GitHub Codespaces (CPU Only)

## 언어 및 보안 (최우선)
- 언어: 설명/주석/커밋은 한국어, 식별자는 영어. 제3국어(키릴/중국어) 절대 금지.
- 보안: API 키는 오직 `.env`에만 보관. `.env.example` 업데이트 필수.

## MCP 서버 규칙
- 위치: `mcp-servers/` (기타 위치 금지)
- 필수 구현: `ROOT = Path(__file__).parent.parent` (루트 참조용)
- 등록: 서버 추가 시 `.vscode/mcp.json`, `~/.continue/config.yaml`, `.devcontainer/continue-config.yaml` 3곳 동시 업데이트.

## 아키텍처 및 코드 규칙
- LLM 호출: `backend/app/core/llm.py`의 `get_llm_client()`만 사용 (직접 호출 금지).
- Router: `backend/app/routers/`에 기능별 분리.
- Context: `.continue/rules/`의 규칙은 자동 주입됨. `docs/PROJECT_BRIEF.md`가 단일 소스(SSOT).

## 워크플로우 전용 도구
- Plan Sync: `plan-sync` 서버의 `sync_plan` 사용 (dev_plan.md 수정 후).
- Learning: `learning-summarizer` 서버의 `save_learning`으로 기록.
- Git: `feat|fix|refactor|docs|chore` 접두어 사용.

## 주요 경로
- `backend/app/core/`: 핵심 로직 (FDV, 매칭)
- `data/processed/`: 데이터 원본
- `docs/plans/`: 단계별 개발 계획

## 신규 FDV 설계 문서 유지
- 신규 FDV 추출 과정의 단일 기준 문서는 `docs/research/fdv-setting-design.md`이다.
- FDV 설계·문항·구현에 관한 답변을 마치기 전에 이 문서의 관련 결정, 진행 현황, 다음 작업, 변경 기록을 함께 갱신한다.
- 기존 `docs/plans/plan_fdv.md`의 21차원 내용은 과거 프로토타입 기록이며 신규 설계의 기준으로 사용하지 않는다.
