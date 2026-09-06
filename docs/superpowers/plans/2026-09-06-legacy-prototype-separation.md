# Legacy Prototype Separation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 이전 21차원 FDV 프로토타입을 `legacy/v1-21d-prototype/`로 격리하고 저장소 루트를 Schwartz 기반 현재 프로토타입의 단일 작업 공간으로 만든다.

**Architecture:** 이전 소스·문서·파생 데이터는 파일별로 선택 이동하고 실행 가능성은 유지하지 않는다. 현재 PVQ 측정 코드, 공식 참고자료, 원본성 POSTECH 데이터와 테스트는 루트에 남기며 현재 문서·개발 설정은 실제 구현 상태에 맞게 재작성한다.

**Tech Stack:** Bash 파일 이동, Markdown, JSON/YAML 설정, Python 표준 라이브러리 unittest.

**Spec:** `docs/superpowers/specs/2026-09-06-legacy-prototype-separation-design.md`

## Global Constraints

- 사용자가 현재 작업 폴더에서의 실행을 승인했다. 별도 worktree를 만들지 않는다.
- 이전 버전은 참고용 아카이브이며 이동 후 실행 가능성을 고치거나 검증하지 않는다.
- 파일을 덮어쓰거나 소스·데이터·빌드 산출물을 삭제하지 않는다.
- 로컬 `backend/.env`와 `.venv`는 읽거나 이동하거나 수정하지 않는다.
- 현재 코드에서 legacy를 import하지 않는다.
- 현재 웹 UI, HTTP API, 경험 대화, 추천 기능을 새로 구현하지 않는다.
- Git 커밋·푸시·병합을 하지 않는다.

---

### Task 1: 이동 전 기준선과 대상 확인

**Files:**
- Read: 승인된 spec의 모든 이동 대상
- Create: 없음

**Interfaces:**
- Consumes: 현재 Git worktree와 10개 PVQ 테스트.
- Produces: 대상 충돌이 없고 현재 기능이 정상인 이동 기준선.

- [x] **Step 1: 대상 경로 충돌 확인**

Run:

```bash
test ! -e legacy/v1-21d-prototype
test -f backend/app/core/pvq.py
test -f backend/app/data/pvq_forms.py
test -f data/processed/assessments/pvq_rr.json
test -f docs/research/fdv-setting-design.md
```

Expected: 모두 exit 0.

- [x] **Step 2: 현재 테스트 실행**

Run: `.venv/bin/python -m unittest discover -s tests -v`

Expected: 10 tests, `OK`.

- [x] **Step 3: 보호 대상 상태 기록**

Run:

```bash
stat -c '%n %s %Y' backend/.env .venv/pyvenv.cfg
git status --short
```

Expected: 두 로컬 경로가 존재하며 Git 상태를 이동 후 대조할 수 있다. 명령 출력에 파일 내용은 포함하지 않는다.

### Task 2: 이전 애플리케이션과 파생 데이터 이동

**Files:**
- Move: `frontend/`, 기존 backend 파일, 기존 processed POSTECH 파일, `scripts/enrich_postech_data.py`
- Keep: `backend/app/core/pvq.py`, `backend/app/data/pvq_forms.py`, `data/processed/assessments/pvq_rr.json`, `scripts/import_pvq.py`
- Reclassify: 과목 원문성 JSONL을 `data/raw/postech/curriculum/`로 이동

**Interfaces:**
- Consumes: Task 1의 충돌 없는 기준선.
- Produces: 현재 측정 코드와 legacy 애플리케이션의 물리적 분리.

- [x] **Step 1: 아카이브 디렉터리 생성**

Run:

```bash
mkdir -p legacy/v1-21d-prototype/backend/app/core
mkdir -p legacy/v1-21d-prototype/backend/app/data
mkdir -p legacy/v1-21d-prototype/data/processed/postech
mkdir -p legacy/v1-21d-prototype/scripts
mkdir -p legacy/v1-21d-prototype/docs/plans
mkdir -p legacy/v1-21d-prototype/config
```

- [x] **Step 2: 이전 프론트엔드와 백엔드 이동**

Run `mv -n`으로 다음을 정확히 이동한다.

```text
frontend/                              -> legacy/v1-21d-prototype/frontend/
backend/app/main.py                    -> legacy/v1-21d-prototype/backend/app/main.py
backend/app/routers/                    -> legacy/v1-21d-prototype/backend/app/routers/
backend/app/core/bayesian.py           -> legacy/v1-21d-prototype/backend/app/core/
backend/app/core/data_loader.py        -> legacy/v1-21d-prototype/backend/app/core/
backend/app/core/fdv_model.py          -> legacy/v1-21d-prototype/backend/app/core/
backend/app/core/llm.py                -> legacy/v1-21d-prototype/backend/app/core/
backend/app/core/matching.py           -> legacy/v1-21d-prototype/backend/app/core/
backend/app/data/career_types.py       -> legacy/v1-21d-prototype/backend/app/data/
backend/app/data/domain_tree.py        -> legacy/v1-21d-prototype/backend/app/data/
backend/.env.example                   -> legacy/v1-21d-prototype/backend/.env.example
backend/requirements.txt               -> legacy/v1-21d-prototype/backend/requirements.txt
```

패키지 구조 보존을 위해 현재의 빈 `__init__.py` 세 개를 같은 legacy 상대 경로에 복사한다. 기존 `__pycache__`는 legacy의 같은 backend 하위 경로로 이동하며, 현재 테스트가 필요한 캐시는 자동 재생성하게 둔다.

- [x] **Step 3: 데이터와 이전 생성기 이동**

Run:

```text
data/processed/postech/courses.jsonl   -> legacy/v1-21d-prototype/data/processed/postech/
data/processed/postech/labs.jsonl      -> legacy/v1-21d-prototype/data/processed/postech/
data/embeddings/                       -> legacy/v1-21d-prototype/data/embeddings/
scripts/enrich_postech_data.py         -> legacy/v1-21d-prototype/scripts/
```

과목 원문성 데이터는 다음처럼 현재 raw 데이터로 재분류한다.

```text
data/processed/postech/curriculum/postech_curriculum_data.jsonl
  -> data/raw/postech/curriculum/postech_curriculum_data.jsonl
```

- [x] **Step 4: 현재 모듈 경계 확인**

Run:

```bash
.venv/bin/python -c 'from backend.app.core.pvq import score_pvq; from backend.app.data.pvq_forms import FORMS; print(len(FORMS))'
find backend -type f -not -path '*/__pycache__/*' | sort
```

Expected: `4` 출력. 현재 backend에는 PVQ 코드, 패키지 초기화 파일, 로컬 `.env`만 남는다.

### Task 3: 이전 문서와 개발 도구 이동

**Files:**
- Move: 과거 루트 문서, 과거 계획·일지, knowledge-base, MCP 서버와 이전 설정
- Keep: 현재 연구·참고·측정 계획·분리 명세 문서

**Interfaces:**
- Consumes: 생성된 legacy 루트.
- Produces: 이전 설명을 한 폴더에서 찾을 수 있는 참고 아카이브.

- [x] **Step 1: 과거 계획과 일지 이동**

Move exact files:

```text
docs/plans/UGRP_plan.md
docs/plans/dev_plan.md
docs/plans/plan_architecture.md
docs/plans/plan_fdv.md
docs/plans/plan_overview.md
docs/plans/plan_pipeline.md
docs/plans/plan_roadmap.md
  -> legacy/v1-21d-prototype/docs/plans/

docs/daily-logs/ -> legacy/v1-21d-prototype/docs/daily-logs/
```

- [x] **Step 2: 과거 도구와 기술 기록 이동**

Move exact paths:

```text
knowledge-base/      -> legacy/v1-21d-prototype/knowledge-base/
mcp-servers/         -> legacy/v1-21d-prototype/mcp-servers/
requirements.txt     -> legacy/v1-21d-prototype/requirements.txt
.vscode/mcp.json     -> legacy/v1-21d-prototype/config/vscode-mcp.json
```

- [x] **Step 3: 재작성 전 기존 문서·설정 보존**

Move exact paths:

```text
README.md                             -> legacy/v1-21d-prototype/PRODUCT_README.md
RUNNING.md                            -> legacy/v1-21d-prototype/RUNNING.md
CLAUDE_full.md                        -> legacy/v1-21d-prototype/config/CLAUDE_full.md
CLAUDE.md                             -> legacy/v1-21d-prototype/config/CLAUDE.md
.devcontainer/continue-config.yaml    -> legacy/v1-21d-prototype/config/continue-config.yaml
.devcontainer/devcontainer.json       -> legacy/v1-21d-prototype/config/devcontainer.json
docs/PROJECT_BRIEF.md                 -> legacy/v1-21d-prototype/docs/PROJECT_BRIEF-transition.md
```

Expected: `.continue/rules/project-brief.md`는 잠시 dangling symlink가 되며 Task 4에서 같은 현재 경로를 복구한다.

### Task 4: 현재 문서와 개발 설정 재작성

**Files:**
- Create: `legacy/v1-21d-prototype/README.md`
- Create: `README.md`, `CLAUDE.md`, `docs/PROJECT_BRIEF.md`, `backend/README.md`
- Create: `.devcontainer/devcontainer.json`, `.devcontainer/continue-config.yaml`

**Interfaces:**
- Consumes: 분리된 현재 파일 구조와 보존된 과거 문서.
- Produces: 현재 구현 상태만 설명하는 진입 문서와 설정.

- [x] **Step 1: 아카이브 README 작성**

다음 사실을 명시한다.

- 동결일 2026-09-06, 상태 `reference-only`, 유지·실행·의존성 복구를 보장하지 않음.
- 이전 체계는 Maslow 4 + RIASEC 6 + SDT 3 + Career Anchors 8의 21차원.
- 포함된 frontend, backend, data, docs, tools의 인덱스.
- 현재 작업은 저장소 루트와 `docs/research/fdv-setting-design.md`를 보라는 링크.
- `.env`는 보존하지 않았다는 보안 메모.

- [x] **Step 2: 현재 루트 README와 프로젝트 요약 작성**

두 문서에 아래 현재 사실만 기록한다.

- 대상: POSTECH 1~3학년의 연구·수업·활동 선택.
- 현재 FDV: Schwartz 19가치 + `interest_profile` + `contextual_value_profile` + `experience_preferences` + evidence/context.
- 현재 구현: 공식 DOCX 카탈로그 추출과 19가치 채점만 완료.
- 미구현: 현재 UI, HTTP API, 경험 대화, 저장, 추천 연결.
- 실행 명령: `python3 -m scripts.import_pvq`, `.venv/bin/python -m unittest discover -s tests -v`.
- 현재 디렉터리와 legacy 링크.

- [x] **Step 3: 현재 CLAUDE.md 작성**

아래 규칙을 포함한다.

- 설명·문서는 한국어, 코드 식별자는 영어, 비밀정보는 `.env`에만 보관.
- FDV SSOT는 `docs/research/fdv-setting-design.md`이고 관련 답변마다 갱신.
- 현재 PVQ 점수는 LLM으로 변경하지 않으며 맥락 프로필과 분리.
- `legacy/`를 import·수정·활성 문서 근거로 사용하지 않음.
- 현재 핵심 경로와 검증 명령.

- [x] **Step 4: 현재 backend README 작성**

`pvq.py`, `pvq_forms.py`, 입력·출력 계약, 현재 HTTP API가 없다는 사실을 설명한다.

- [x] **Step 5: 현재 devcontainer 설정 작성**

`devcontainer.json`은 Continue 확장 설치, `.venv` 생성, 현재 continue config 복사만 수행한다. 아카이브된 requirements 또는 MCP를 호출하지 않는다.

`continue-config.yaml`은 현재 Schwartz 기반 FDV 정의와 한국어 규칙을 system message에 기록하고 기존 모델 설정은 유지하되 `mcpServers`에서 legacy 도구를 제거한다.

### Task 5: 현재 문서·코드의 이전 참조 정리

**Files:**
- Modify: `backend/app/core/pvq.py`
- Modify: `docs/research/fdv-setting-design.md`
- Modify: `docs/plans/2026-09-06-fdv-measurement.md`
- Modify: spec과 이 plan의 상태·변경 기록

**Interfaces:**
- Consumes: 이동 완료된 경로.
- Produces: 현재 위치와 완료 상태가 맞는 문서 링크 및 설명.

- [x] **Step 1: 현재 코드 설명 정리**

`backend/app/core/pvq.py`의 모듈 설명에서 현재 위치에 없는 기존 21차원 구현과의 직접 비교를 제거하고 PVQ-RR 채점 책임만 설명한다.

- [x] **Step 2: FDV SSOT 갱신**

문서 버전을 `1.0`으로 올리고 다음을 반영한다.

- legacy 분리 완료와 아카이브 링크.
- 이전 processed 자원 데이터 경로를 legacy 경로로 변경.
- 관심 프로필 분리 결정 유지.
- 저장소 분리 작업 상태를 완료로 변경.
- 다음 작업을 1인칭 문항 변환 규격으로 복귀.

- [x] **Step 3: 측정 계획과 분리 명세 상태 갱신**

측정 계획에서 기존 코드를 변경하지 않는다는 과거 표현을 legacy로 격리했다는 사실로 고친다. 분리 spec의 상태를 `완료`, 이 plan의 모든 수행 항목을 `[x]`로 변경하고 실제 검증 결과를 기록한다.

### Task 6: 전체 검증

**Files:**
- Read: 현재 루트와 legacy 인덱스
- Modify: 실패가 발견된 현재 파일만 spec 범위 안에서 수정

**Interfaces:**
- Consumes: Task 2~5 결과.
- Produces: 현재 프로토타입 기준의 일관된 루트.

- [x] **Step 1: 카탈로그 재생성 및 테스트**

Run:

```bash
python3 -m scripts.import_pvq
.venv/bin/python -m unittest discover -s tests -v
```

Expected: 4개 형식·228문항 재생성, 10 tests `OK`.

- [x] **Step 2: 현재 import와 링크 확인**

Run:

```bash
.venv/bin/python -c 'from backend.app.core.pvq import score_pvq; print(score_pvq([3] * 57, form_id="pvq-rr-ko-male-2014")["status"])'
test -e .continue/rules/project-brief.md
test -f docs/PROJECT_BRIEF.md
```

Expected: `complete`, 모든 test exit 0.

- [x] **Step 3: legacy 누출 검사**

다음 현재 경로에서 `fdv_model`, `bayesian`, `backend.app.main`, Maslow, RIASEC, Career Anchors의 활성 참조가 없는지 검사한다.

```text
backend/
scripts/
tests/
README.md
CLAUDE.md
docs/PROJECT_BRIEF.md
.devcontainer/
.continue/
```

아카이브 안내를 위한 `legacy/` 문자열은 허용한다.

- [x] **Step 4: 파일 구조와 보호 대상 확인**

Run:

```bash
find legacy/v1-21d-prototype -maxdepth 3 -type f | sort
find backend data docs scripts tests -maxdepth 4 -type f -not -path '*/__pycache__/*' | sort
stat -c '%n %s %Y' backend/.env .venv/pyvenv.cfg
git status --short
git diff --check
```

Expected: 현재/legacy 파일이 설계 경계에 맞고 보호 대상의 크기·mtime이 Task 1과 같으며 diff whitespace 오류가 없다.

## Execution Note

사용자가 현재 작업 폴더에서 진행하고 명세대로 실행하라고 승인했다. 하위 에이전트 사용은 허용되지 않았으므로 `superpowers:executing-plans`를 사용해 이 세션에서 인라인 실행한다. Git 커밋은 승인된 spec의 비목표이므로 생략한다.

## Execution Result

2026-09-06에 계획의 모든 이동과 재작성을 완료했다.

- 카탈로그 재생성: 4개 형식, 총 228문항.
- 단위 테스트: 10개 모두 통과.
- 현재 scorer import 및 57개 동일 응답 채점: `complete`.
- 현재 경로의 이전 모듈 식별자 누출 검사: 결과 없음.
- `.continue/rules/project-brief.md` 링크: 유효.
- `backend/.env`: 이동 전후 `384 1777965223`으로 동일.
- `.venv/pyvenv.cfg`: 이동 전후 `240 1778066699`로 동일.
- `git diff --check`: 통과.
