---
name: daily-work-summary
description: "하루 동안 한 개발 작업을 명확하게 정리합니다. 진행 상황, 배운 내용, 이슈를 간결하게 기록."
category: "Project Management"
---

# Daily Work Summary

프로젝트 진행 상황을 하루 단위로 정리하는 도구.

knowledge-base의 당일 학습 내용을 자동으로 수집하여 일일 보고서를 작성합니다.

## 사용법

### 1. 자동 요약 (권장)

```
/daily-work-summary 오늘 새롭게 배운 내용을 바탕으로 지금까지의 log를 작성해줄래
```

작동 방식:
- knowledge-base에서 오늘 작성/수정된 모든 파일 검색
- 각 파일의 메타데이터에서 작성/수정 시간 확인
- 오늘의 학습 내용 자동 수집
- 프로젝트 진행도 분석
- docs/daily-logs/[오늘날짜].md 생성 또는 업데이트

### 2. 수동 작성 (선택사항)

```
/daily-work-summary [작업 실적] [배운 내용] [내일 계획]
```

예시:
```
/daily-work-summary "REST API 3개 엔드포인트 구현" "HTTP 상태 코드 설계 기준" "프론트엔드 통합 테스트"
```

## 작동 원리

1. knowledge-base의 오늘 날짜 수정 파일 감지
2. 각 파일의 메타데이터 파싱 (작성일, 수정일, 버전)
3. 오늘의 학습 내용 자동 요약
4. 프로젝트 진행도 계산
5. docs/daily-logs/[YYYY-MM-DD].md 생성

## 저장 위치

```
docs/
└── daily-logs/
    ├── 2026-05-01.md
    ├── 2026-05-02.md
    └── index.md
```

## 연동

- [기록 양식](./work-summary-template.md): 일일 작업 구조
- [Learning Summarizer](../learning-summarizer/): knowledge-base 학습 내용 수집
