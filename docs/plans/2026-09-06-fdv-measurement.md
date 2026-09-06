# Schwartz FDV 측정 기반 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 제공된 자료를 보존하고, 재현 가능한 PVQ-RR 문항 카탈로그와 19가치 채점 기반을 만든다.

**Architecture:** 원본, 추출 데이터, 응답, 채점 결과를 구분한다. 현재 PVQ 측정 기반은 참고용 legacy 프로토타입 및 추천 시스템과 연결하지 않는다.

**Tech Stack:** Python 표준 라이브러리, unittest, DOCX XML, JSON.

**Spec:** `docs/research/fdv-setting-design.md`

## Global Constraints

- 원문 표현과 오탈자를 수정하지 않는다. 문서 배치에 따른 공백만 정규화한다.
- 공식 한국어 Word 원본과 향후 서비스용 1인칭 개작본을 별도 버전으로 관리한다.
- 57개 정수 응답(1~6)이 모두 있어야 채점한다. 누락값 대체는 하지 않는다.
- 중심화 점수를 확률이나 백분위로 표시하지 않는다.
- 이전 21차원 코드, 추천 API와 화면은 `legacy/v1-21d-prototype/`에 참고용으로 격리하며 현재 코드에서 연결하지 않는다.
- 사용자 동의에 따라 현재 작업 폴더에서 실행한다. 커밋과 배포는 하지 않는다.

## Task 1: 자료 보존 및 측정 설계

**Files:** `docs/references/schwartz/*`, `docs/research/fdv_sunwoo.md`, `docs/research/fdv-setting-design.md`

- [x] 당시 제공된 원본 5개 SHA-256을 확인한 뒤 목적별 폴더로 이동한다. 이후 국내 대학생 논문 1개는 사용자 판단으로 제거했다.
- [x] 출처, 문항 버전 차이, 이용 조건 미확인 사항, FDV 설정 흐름을 문서화한다.
- [x] 이동 후 SHA-256이 이동 전과 같은지 검증한다.

## Task 2: 문항 카탈로그

**Files:** `scripts/import_pvq.py`, `data/processed/assessments/pvq_rr.json`, `tests/test_pvq_import.py`

**Interfaces:** `build_catalog(*, root: Path = ROOT) -> dict`; `python3 -m scripts.import_pvq`로 고정 출처의 카탈로그를 재생성한다.

- [x] 실제 DOCX에서 4개 형식 각각 57문항을 읽는 실패 테스트를 먼저 실행한다.
- [x] English Q28의 떠 있는 반복 머리글 제외, 한국어 Q4의 원문 중복 마침표 보존을 검증한다.
- [x] ZIP/XML 구조를 파싱한다. 고정 원본 해시, 표 2개, 문항 57개를 검사한다.
- [x] 원본 경로·해시·형식·문항 순서·응답 선택지를 포함한 JSON을 생성하고 재생성 일치를 검사한다.

## Task 3: 채점 엔진

**Files:** `backend/app/core/pvq.py`, `tests/test_pvq_scoring.py`

**Interfaces:** `score_pvq(responses: list, *, form_id: str) -> dict`. 응답 배열의 위치가 문항 번호다. 각 원소는 정수 1~6 또는 `None`이다. 정확히 57칸을 요구한다.

- [x] 아래 수작업 기준값으로 실패 테스트를 작성·실행한다.

```python
responses = [1] * 57
for item_id in (1, 23, 39):
    responses[item_id - 1] = 6
# MRAT=24/19, 자기주도-사고 raw=6, centered=90/19.
# 다른 18가치 raw=1, centered=-5/19.
```

- [x] 19가치별 3문항 평균, 전체 평균 MRAT, raw-MRAT를 구현한다.
- [x] 전부 동일한 응답은 계산하되 `uniform_responses` 점검 표식을 남긴다. 진단이나 자동 무효화는 하지 않는다.
- [x] 누락·길이 오류·범위 오류·bool·실수·문자열·알 수 없는 형식 거부/미완료 처리를 검사한다.
- [x] `python3 -m unittest discover -s tests -v` 실행 후 결과를 기록한다.

## 완료 검증

- [x] 원본 해시 보존, 카탈로그 재생성 일치, 테스트 성공, `git diff --check` 확인.
- [x] SSOT에 신규 측정 기반과 기존 추천 경계 표시.
- [x] 설문 UI와 대화 기반 개인화는 미구현임을 명시한다.

2026-09-06 검증: unittest 10개 통과. 최초 모듈 미구현 실패와 원본 변경 검사 추가 시 실패를 확인한 뒤 각각 구현했다. 외부 API·LLM 호출이나 웹 UI에 대한 통합 테스트는 이번 범위에 포함하지 않았다. 같은 날 이전 프로토타입을 legacy로 격리한 뒤에도 카탈로그 재생성과 10개 테스트 통과를 다시 확인했다.
