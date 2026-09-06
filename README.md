# 2026 UGRP FDV 프로토타입

POSTECH 1~3학년 학생이 연구참여, 수업, 교내 활동을 선택할 때 사용할 개인 선택 지향 프로필(FDV)을 구성하는 프로젝트다. 이 저장소의 현재 범위는 사용자 입력에서 FDV를 만드는 과정이며, 학교 자원 데이터와 비교해 추천하는 단계는 별도 작업 범위다.

## 현재 FDV 구조

FDV를 하나의 혼합 점수로 만들지 않고 성격이 다른 정보를 구분한다.

- `value_profile`: Schwartz PVQ-RR로 측정한 19개 가치의 raw·개인 내 중심화 점수
- `interest_profile`: 관심 대상과 분야
- `contextual_value_profile`: 현재 선택에서 활성화되거나 충돌하는 가치
- `experience_preferences`: 선호 과업, 작업 방식, 환경, 관계, 보상과 회피 조건
- `personal_context`, `decision_context`, `evidence`, `unresolved`: 개인 서사, 현재 고민, 근거와 미해결 해석

현재 흐름은 `PVQ-RR 설문 -> 현재 상황·고민 입력 -> 맥락에 맞춘 경험 질문 -> 사용자 확인 -> FDV 확정`으로 설계하고 있다. 대화 결과는 Schwartz 설문 점수를 수정하지 않으며 별도 맥락·경험 프로필을 구체화한다.

## 구현 상태

현재 구현된 기능은 공식 제공 DOCX 4개 형식에서 228문항 카탈로그를 재현하는 importer와, 한 형식의 57개 응답을 Schwartz 19가치로 채점하는 Python 모듈이다.

현재 프로토타입의 웹 UI, HTTP API, 사용자 세션·저장, 경험 대화, 질문 생성, 추천 연결은 아직 구현되지 않았다.

## 구조

| 경로 | 역할 |
|---|---|
| `backend/app/core/pvq.py` | PVQ-RR 입력 검증과 19가치 채점 |
| `backend/app/data/pvq_forms.py` | 허용 설문 형식과 원본 해시 레지스트리 |
| `data/processed/assessments/` | 재현 가능한 문항 카탈로그 |
| `data/raw/postech/` | 향후 자원 스키마에 사용할 원본성 자료 |
| `docs/references/schwartz/` | 제공된 원본과 출처·이용 조건 메모 |
| `docs/research/fdv-setting-design.md` | 현재 FDV 설계의 단일 기준 문서 |
| `docs/plans/` | 현재 구현 계획과 검증 기록 |
| `scripts/import_pvq.py` | DOCX 카탈로그 생성기 |
| `tests/` | importer와 채점기 단위 테스트 |
| `legacy/v1-21d-prototype/` | 이전 21차원 프로토타입 참고 아카이브 |

## 검증

```bash
python3 -m scripts.import_pvq
.venv/bin/python -m unittest discover -s tests -v
```

상세한 정의와 결정 상태는 [FDV 설계 SSOT](docs/research/fdv-setting-design.md)를 따른다. 이전 프로토타입은 [legacy 안내](legacy/v1-21d-prototype/README.md)를 참고한다.
