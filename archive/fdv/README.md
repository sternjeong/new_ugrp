# FDV 설계 보관본

> 보관 자료입니다(2026-11-30 정리). 현재 서비스인 3분커리는 FDV를 쓰지 않습니다. 현재 서비스는 [저장소 README](../../README.md)를 보세요.

FDV는 학생이 연구참여·수업·활동을 고를 때 쓰려던 **개인 성향 프로필**입니다. 2026년 5월과 9월에 두 가지 방식으로 설계했고, 2026-09-17 커밋(`021ecaf`, "Direction shifted")에서 프로젝트 방향을 "관심 → 연구실 추천"(3분커리)으로 바꾸면서 FDV 파일을 뺐습니다.

이 폴더에는 다시 볼 가치가 있는 설계 문서만 추려 두었습니다. 문서 내용은 원본 그대로이며, 문서 안의 경로와 링크는 옛 `main` 브랜치의 구조를 가리키므로 이 브랜치에서는 열리지 않습니다.

## 두 가지 방식

| | 1차 (2026-05) | 2차 (2026-09) |
|---|---|---|
| 뜻 | Fundamental Desire Vector, 욕망 벡터 | 개인 선택 지향 프로필 |
| 구성 | Maslow 4 + RIASEC 6 + SDT 3 + Career Anchors 8 = 숫자 21개 | Schwartz 19가치 설문 점수 + 관심·맥락·경험 선호를 따로 적는 프로필 |
| 만드는 법 | 욕망 분해 인터뷰로 21개 숫자를 추정 | PVQ-RR 57문항을 규칙대로 채점하고, 질문 4개로 개인 맥락을 확인. 설문 점수는 대화로 고치지 않음 |
| 쓰는 법 | 과목·연구실에도 같은 21개 숫자를 붙여 코사인 유사도로 순위 | 추천팀에 넘길 형식은 '협의 필요' 상태로 남음 |
| 그 뒤 | 2026-09-06에 2차로 대체하고 `legacy/`로 격리 | 2026-09-17 방향 전환 뒤 중단 |

2차는 1차의 21개 숫자를 19가치로 자동 변환하지 않는다고 정했습니다.

## 들어 있는 파일

### `v2_schwartz/` — 2차 설계 (마지막 상태)

| 파일 | 내용 | 출처 |
|---|---|---|
| `PROJECT_BRIEF.md` | 한 장 요약: FDV 정의, 사용자 흐름, 구현 범위 | 9/15 임시 보관(stash)의 수정본 |
| `fdv-setting-design.md` | 설계 기준 문서 v1.13: 정의, 채점, 질문 규칙, 스키마, 결정 표, 변경 기록 | 같은 임시 보관의 수정본 |
| `local-fdv-prototype-design.md` | 로컬 시제품 명세: 화면 6단계, API 4개, 데이터 모델 | 같은 임시 보관의 수정본 |
| `fdv-measurement-plan.md` | PVQ-RR 문항 카탈로그와 채점 엔진 구현 계획·검증 기록 | `main` (`6ff9dc7`) |

위 세 문서는 `main`에 커밋된 판보다 새 판입니다. 커밋되지 않은 채 임시 보관에만 있던 수정을 여기로 옮겼습니다.

### `v1_21d/` — 1차 설계

| 파일 | 내용 | 출처 (`main`의 `legacy/v1-21d-prototype/`) |
|---|---|---|
| `plan_fdv.md` | 욕망 분해 이론: 네 가지 심리 이론과 Ikigai 검증 | `docs/plans/plan_fdv.md` |
| `fdv-career-matching-system.md` | 21차원 벡터와 코사인 유사도 매칭 요약 | `knowledge-base/backend/fdv-career-matching-system.md` |
| `fdv_model.py` | 21개 숫자의 순서와 벡터 변환 코드 | `backend/app/core/fdv_model.py` |

## 여기에 넣지 않은 것과 찾는 곳

| 자료 | 있는 곳 |
|---|---|
| PVQ-RR 채점 코드와 테스트 (`backend/app/core/pvq.py`, `scripts/import_pvq.py`, `tests/test_pvq_*.py`) | `main` |
| PVQ-RR 문항 카탈로그와 Schwartz 원본 문서(DOCX·PDF) | `main`의 `data/processed/assessments/`, `docs/references/schwartz/`. 이용 조건을 확인하지 못해 복사하지 않음 |
| 개인 사례 원문 `fdv_sunwoo.md` | `main`의 `docs/research/`. 개인 기록이라 복사하지 않음 |
| 1차 시제품 전체 코드(백엔드·화면 약 38개 파일) | `main`의 `legacy/v1-21d-prototype/`, 그리고 `seojin`·`woochul`·`hesse` 브랜치 |
| 구·신 시제품 분리 작업 문서 | `main`의 `docs/superpowers/` |

꺼내 보는 법: `git show main:docs/research/fdv_sunwoo.md`

## 찾지 못한 것

2차 문서에는 설문 화면, 질문 4개, FDV 결과 화면, API 4개를 갖춘 로컬 시제품을 2026-09-07에 완성했다고 적혀 있습니다. 그 코드와 구현 기록(`2026-09-07-local-fdv-prototype.md`)은 어느 브랜치, 임시 보관, 끊어진 Git 객체에서도 찾지 못했습니다(2026-11-30 확인). 커밋되지 않은 채 사라진 것으로 보입니다. 남은 것은 `main`의 채점 코드와 이 폴더의 명세뿐이며, 명세가 자세해서 다시 만들 수는 있습니다.
