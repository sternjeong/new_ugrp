# 레거시 문서

현재 개발의 기준이 아닌 지난 자료이다. 배경을 이해할 때만 참고한다. 현재 기준과 충돌하면 [제품 기준](../PRODUCT_PLAN.md)을 따른다.

## 이 폴더에 있는 것

| 파일 | 내용 | 보관 이유 |
|---|---|---|
| [PRODUCT_README_v1.md](PRODUCT_README_v1.md) | 초기 v1 기획(학술 로드맵, 벡터 DB, 시장 분석, 팀 구성) | 문제의식과 장기 방향의 출처 |

## 저장소에서 삭제된 이전 구조 (2026-04-26 ~ 05-24)

2026-09-17 방향 전환(`021ecaf`) 때 아래 구조를 삭제했다. 파일은 git 기록으로만 볼 수 있다. 삭제 직전 커밋은 `2f95926`이다.

| 이전 경로 | 내용 |
|---|---|
| `docs/daily-logs/` | 2026-05-01 ~ 05-05 일일 작업 로그 |
| `docs/plans/` (당시) | `UGRP_plan.md`, `dev_plan.md`, `plan_*.md` 기획 문서 |
| `docs/PROJECT_BRIEF.md`, `RUNNING.md` | 프로젝트 요약, 실행 안내 |
| `backend/`, `frontend/` | FastAPI + React 1차 MVP, 오픈소스 LLM 서빙 |
| `knowledge-base/`, `mcp-servers/` | 학습 정리, MCP 서버 실험 |

```bash
git show 2f95926:docs/daily-logs/index.md      # 파일 하나 보기
git ls-tree -r --name-only 2f95926             # 당시 전체 파일 목록
mkdir -p /tmp/curri-legacy && git archive 2f95926 docs | tar -x -C /tmp/curri-legacy   # 저장소 밖으로 꺼내 보기
```
