# 구·신 FDV 프로토타입 저장소 분리 설계

**상태:** 완료  
**작성일:** 2026-09-06  
**목적:** 기존 21차원 프로토타입을 참고용 아카이브로 격리하고, 저장소 루트에는 Schwartz 기반 현재 프로토타입과 현재 개발 인프라만 남긴다.

## 1. 배경

현재 저장소에는 두 FDV 체계가 혼재한다.

- 이전 버전: Maslow, RIASEC, SDT, Career Anchors를 조합한 21차원 FDV와 인터뷰·추천 웹 프로토타입.
- 현재 버전: Schwartz PVQ-RR 19가치 측정, 개인 맥락, 관심 프로필, 경험 선호 프로필을 분리하는 설계.

혼재 상태에서는 이전 백엔드와 화면을 현재 구현으로 오해하거나, 21차원 자원 점수를 Schwartz 점수와 연결할 위험이 있다. 이전 버전은 향후 참고 가능성을 위해 보존하되 실행 가능성은 유지하지 않는다.

## 2. 선택한 접근

`legacy/v1-21d-prototype/` 하나를 루트에 만들고 이전 버전 파일만 선택적으로 이동한다. 저장소 전체 복제는 하지 않는다. 현재와 이전 파일이 같은 폴더에 있는 경우 현재 파일을 남기고 이전 파일만 이동한다.

### 선택하지 않은 접근

- 전체 저장소 스냅샷 복제: 중복, 비밀정보, 대용량 로컬 의존성, 이후 동기화 혼란이 커서 사용하지 않는다.
- `current/`와 `old/`를 나란히 배치: 활성 코드가 한 단계 더 깊어지고 루트의 기준이 불명확해져 사용하지 않는다.
- 파일명에 `old` 접미사만 추가: 코드·문서·설정 참조가 계속 섞여 사용하지 않는다.

## 3. 목표 구조

```text
/
├── legacy/
│   └── v1-21d-prototype/
│       ├── README.md
│       ├── backend/
│       ├── frontend/
│       ├── data/
│       ├── scripts/
│       ├── docs/
│       ├── knowledge-base/
│       ├── mcp-servers/
│       └── config/
├── backend/
│   └── app/
│       ├── core/pvq.py
│       └── data/pvq_forms.py
├── data/
│   ├── raw/postech/
│   └── processed/assessments/pvq_rr.json
├── docs/
│   ├── PROJECT_BRIEF.md
│   ├── plans/2026-09-06-fdv-measurement.md
│   ├── references/schwartz/
│   ├── research/
│   └── superpowers/specs/
├── scripts/import_pvq.py
├── tests/
├── README.md
└── CLAUDE.md
```

현재 프론트엔드는 아직 없으므로 루트에 빈 `frontend/`를 만들지 않는다. 현재 HTTP API도 없으므로 존재하지 않는 실행 명령을 문서화하지 않는다.

## 4. 이동 경계

### 4.1 이전 애플리케이션

다음은 `legacy/v1-21d-prototype/` 아래 원래의 상대 구조를 최대한 유지해 이동한다.

| 현재 경로 | 아카이브 경로 | 이유 |
|---|---|---|
| `frontend/` | `legacy/v1-21d-prototype/frontend/` | 전체 화면이 기존 Phase 0~4와 21차원 FDV를 사용함 |
| `backend/app/main.py` | `legacy/v1-21d-prototype/backend/app/main.py` | 기존 인터뷰·리포트 API 진입점 |
| `backend/app/routers/` | `legacy/v1-21d-prototype/backend/app/routers/` | 기존 세션·인터뷰·보고서 흐름 |
| `backend/app/core/bayesian.py` | 같은 상대 경로 | 기존 21차원 업데이트 |
| `backend/app/core/data_loader.py` | 같은 상대 경로 | 기존 자원 매칭 데이터 로더 |
| `backend/app/core/fdv_model.py` | 같은 상대 경로 | 기존 21차원 모델 |
| `backend/app/core/llm.py` | 같은 상대 경로 | 기존 인터뷰·보고서 LLM 계층 |
| `backend/app/core/matching.py` | 같은 상대 경로 | 기존 21차원 코사인 매칭 |
| `backend/app/data/career_types.py` | 같은 상대 경로 | 기존 진로 유형 데이터 |
| `backend/app/data/domain_tree.py` | 같은 상대 경로 | 기존 Phase 0 도메인 선택 데이터 |
| `backend/.env.example` | 같은 상대 경로 | 기존 API 실행 환경 예시 |
| `backend/requirements.txt` | 같은 상대 경로 | 기존 FastAPI·LLM 의존성 |

현재 파일 `backend/app/core/pvq.py`, `backend/app/data/pvq_forms.py`와 세 패키지의 `__init__.py`는 루트에 남긴다. 로컬 `backend/.env`는 읽거나 이동하지 않는다.

### 4.2 데이터와 스크립트

| 현재 경로 | 처리 | 이유 |
|---|---|---|
| `data/processed/postech/courses.jsonl` | legacy 이동 | 기존 21차원 `fdv_profile` 파생값 포함 |
| `data/processed/postech/labs.jsonl` | legacy 이동 | 기존 21차원 `fdv_profile` 파생값 포함 |
| `data/embeddings/postech/` | legacy 이동 | 이전 파이프라인의 산출 위치 |
| `scripts/enrich_postech_data.py` | legacy 이동 | 기존 L2·21차원 프로필 생성기 |
| `data/processed/postech/curriculum/postech_curriculum_data.jsonl` | `data/raw/postech/curriculum/`로 재분류 | FDV 파생값 없는 과목 원문성 데이터 |
| `data/raw/postech/labs/` | 현재 유지 | 향후 자원 스키마에 재사용 가능한 원본성 데이터 |
| `data/processed/assessments/pvq_rr.json` | 현재 유지 | 현재 Schwartz 문항 카탈로그 |
| `scripts/import_pvq.py` | 현재 유지 | 현재 카탈로그 생성기 |

재사용 가능한 원본성 POSTECH 데이터는 현재 추천 자원 입력 후보일 뿐, 현 FDV 측정기의 런타임 의존성으로 간주하지 않는다.

### 4.3 문서와 개발 도구

다음은 이전 개발 기록으로 아카이브한다.

- 기존 루트 `README.md`는 `legacy/v1-21d-prototype/PRODUCT_README.md`로 이동한다. 아카이브의 새 `README.md`와 이름을 구분한다.
- `RUNNING.md`는 `legacy/v1-21d-prototype/RUNNING.md`로 이동한다.
- `CLAUDE_full.md`는 `legacy/v1-21d-prototype/config/CLAUDE_full.md`로 이동한다.
- `docs/plans/UGRP_plan.md`, `dev_plan.md`, `plan_architecture.md`, `plan_fdv.md`, `plan_overview.md`, `plan_pipeline.md`, `plan_roadmap.md`.
- `docs/daily-logs/` 전체.
- `knowledge-base/` 전체.
- `mcp-servers/`와 기존 루트 `requirements.txt`.
- `.vscode/mcp.json`은 `legacy/v1-21d-prototype/config/vscode-mcp.json`으로 이동한다.
- 기존 `.devcontainer/continue-config.yaml`과 `devcontainer.json`은 각각 `legacy/v1-21d-prototype/config/continue-config.yaml`, `devcontainer.json`으로 이동한 뒤 현재 설정을 새로 만든다.
- 현재 `CLAUDE.md`는 이전 규칙이 섞여 있으므로 `legacy/v1-21d-prototype/config/CLAUDE.md`로 이동한 뒤 현재 규칙만 담아 새로 만든다.

다음은 현재 문서로 유지·재작성한다.

- 루트 `README.md`: 현재 FDV 정의, 현재 구현 범위, 디렉터리, 검증 명령만 설명한다.
- `docs/PROJECT_BRIEF.md`: 기존 21차원 파이프라인 설명을 제거하고 현재 설계 및 미구현 경계를 기록한다.
- `CLAUDE.md`: 현재 SSOT, 언어·보안 규칙, 현재 모듈만 설명한다.
- `.devcontainer/continue-config.yaml`: 이전 모델·MCP·21차원 설명을 제거하고 현재 프로젝트 컨텍스트만 남긴다.
- `.devcontainer/devcontainer.json`: 아카이브될 의존성 파일과 MCP 설정을 호출하지 않도록 수정한다.
- `docs/research/`, `docs/references/`, `docs/plans/2026-09-06-fdv-measurement.md`는 현재 위치에 둔다.
- `.continue/rules/project-brief.md` 심링크는 현재 `docs/PROJECT_BRIEF.md`를 계속 가리킨다.

## 5. 아카이브 정책

- `legacy/v1-21d-prototype/README.md`에 동결일, 이전 FDV 정의, 포함 항목, 비유지 상태, 현재 문서 링크를 기록한다.
- 아카이브 내부의 옛 문서와 코드는 내용·링크·실행 경로를 고치지 않는다.
- 현재 코드에서 legacy 모듈을 import하지 않는다.
- 신규 기능이나 버그 수정은 legacy에 적용하지 않는다.
- 기존 프론트엔드의 로컬 `node_modules`와 `dist`는 삭제하지 않고 프론트엔드와 함께 이동하지만 Git 추적 대상으로 추가하지 않는다.
- `.venv`는 현재 로컬 개발환경으로 루트에 유지한다.
- `.env`는 비밀정보일 수 있으므로 읽거나 아카이브하지 않는다.

## 6. 현재 코드의 최소 계약

리팩토링 직후 현재 루트가 제공하는 실행 가능한 기능은 다음뿐이다.

- 공식 DOCX 4개 형식에서 총 228문항을 재현하는 카탈로그 생성.
- 등록된 형식의 57개 응답에 대한 Schwartz 19가치 raw·MRAT·centered 채점.
- 입력 검증, 원본 해시 검증, 카탈로그 재현성 테스트.

웹 UI, HTTP API, 사용자 세션, 경험 대화, 추천 기능은 현재 구현된 것으로 문서화하지 않는다.

## 7. 안전한 이동 순서

1. 이동 대상과 현재 유지 대상의 존재 및 Git 상태를 기록한다.
2. `legacy/v1-21d-prototype/` 구조와 아카이브 README를 만든다.
3. 비밀정보를 제외한 이전 파일을 이동한다.
4. 원본성 과목 데이터를 `raw`로 재분류한다.
5. 현재 루트 README, 프로젝트 요약, 개발 지침, 컨테이너 설정을 재작성한다.
6. 현재 코드의 import 및 데이터 경로를 점검한다.
7. 현재 테스트와 카탈로그 재생성을 실행한다.
8. legacy를 제외한 루트에서 이전 21차원 용어와 경로 참조를 검색한다.
9. Git 상태에서 예상된 이동·신규·수정만 있는지 확인한다.

이동 중 대상 경로가 이미 존재하거나 예상하지 않은 사용자 변경이 발견되면 덮어쓰지 않고 중단한다.

## 8. 검증 기준

- `python3 -m scripts.import_pvq`가 같은 카탈로그를 재생성한다.
- `.venv/bin/python -m unittest discover -s tests -v`의 현재 테스트가 모두 통과한다.
- `backend.app.core.pvq`와 `backend.app.data.pvq_forms`가 import된다.
- `git diff --check`가 오류 없이 끝난다.
- legacy를 제외한 현재 코드가 `fdv_model`, `bayesian`, 이전 router, 이전 `fdv_profile`을 참조하지 않는다.
- 루트 README와 프로젝트 요약이 구현되지 않은 웹·추천 기능을 완료된 기능으로 설명하지 않는다.
- `.continue/rules/project-brief.md` 심링크가 유효하다.
- 아카이브에 이전 프론트엔드, 백엔드, 계획, 데이터, 도구의 인덱스가 있다.
- 이동 전부터 존재한 로컬 `.env`와 `.venv`는 변경되지 않는다.

## 9. 비목표

- 이전 프로토타입의 실행 가능성 복구 또는 테스트.
- 이전 21차원 데이터를 Schwartz 19가치로 변환.
- 현재 웹 UI나 HTTP API 생성.
- POSTECH 자원 데이터의 새 경험 선호 스키마 생성.
- Git 커밋, 원격 푸시, 브랜치 병합.
