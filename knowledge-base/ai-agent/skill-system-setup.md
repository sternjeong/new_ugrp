# Skill System 구축 가이드

**도메인**: ai-agent  
**작성일**: 2026-05-01 (오늘 처음 작성)  
**최근 수정**: 2026-05-01  
**버전**: v1

---

## 문제 상황

개발 과정에서 습득한 지식과 일일 작업 내용을 체계적으로 관리할 필요가 있었음. 

Copilot의 Skill 시스템을 활용하여 개인화된 지식 베이스 자동화 워크플로우를 구축했고, 이를 통해 반복 학습과 작업 추적을 효율화함.

---

## 배운 내용

Copilot Skill 시스템의 두 가지 핵심 도구를 구현:

| 도구 | 목적 | 작동 방식 |
|------|------|----------|
| **Learning Summarizer** | 배운 내용 자동 분류 | 대화 컨텍스트 → 핵심 개념 추출 → 도메인 분류 → knowledge-base 저장 |
| **Daily Work Summary** | 하루 작업 정리 | knowledge-base 메타데이터 수집 → 학습 내용 자동 요약 → 일일 로그 생성 |

---

## 상세 설명

### 1. Learning Summarizer

**목적**: 개발하면서 마주친 문제와 해결 방법, 새로운 개념을 자동으로 정리

**작동 원리**:
1. 사용자의 호출 시 현재 대화 컨텍스트 분석
2. 핵심 개념과 문제점 자동 추출
3. 4가지 도메인 중 적절한 분류 선택
4. knowledge-base/[도메인]/[주제].md에 저장 또는 기존 파일 업데이트
5. 메타데이터 자동 기록 (작성일, 수정일, 버전)

**도메인 분류**:
- **ai-agent**: Skill, Agent, 자동화 시스템
- **backend**: API, 데이터베이스, 서버
- **frontend**: UI, 상태관리, 컴포넌트
- **devops**: 배포, CI/CD, 인프라

### 2. Daily Work Summary

**목적**: 하루 단위로 작업 실적과 학습 내용을 자동 집계

**작동 원리**:
1. knowledge-base에서 오늘 작성/수정된 모든 파일 검색
2. 각 파일의 메타데이터 파싱 (YAML frontmatter)
3. 오늘의 학습 내용 자동 요약
4. docs/daily-logs/[YYYY-MM-DD].md 생성 또는 업데이트

**저장 구조**:
```
docs/
└── daily-logs/
    ├── index.md (전체 로그 인덱스)
    ├── 2026-05-01.md
    ├── 2026-05-02.md
    └── ...
```

---

## 핵심 설계 원칙

### 1. 메타데이터 기반 추적

각 학습 파일에 YAML frontmatter 기록:
```yaml
도메인: ai-agent | backend | frontend | devops
작성일: YYYY-MM-DD HH:MM
최근 수정: YYYY-MM-DD HH:MM
버전: v1, v2, v3 (반복 학습 횟수)
```

Daily Work Summary는 이 메타데이터를 파싱하여 오늘 작업을 자동 수집.

### 2. 도메인 기반 분류

모든 학습 내용을 4가지 도메인으로 체계화:
- 검색 효율 향상
- 도메인별 지식 재사용
- 프로젝트 진행 상황 분석 용이

### 3. 반복 학습 지원

같은 주제를 다시 학습할 때:
- 기존 파일의 버전 증가 (v1 → v2)
- 최근 수정 날짜 갱신
- 누적된 경험 기록

---

## 폴더 구조

```
.github/skills/
├── learning-summarizer/
│   ├── SKILL.md                    (메인 설명서)
│   ├── summarization-template.md   (기록 양식)
│   └── key-concepts.md             (도메인 가이드)
│
└── daily-work-summary/
    ├── SKILL.md                    (메인 설명서)
    └── work-summary-template.md    (일일 보고서 양식)

knowledge-base/
├── ai-agent/                       (Skill, Agent, 자동화)
├── backend/                        (API, DB, 서버)
├── frontend/                       (UI, 상태관리)
├── devops/                         (배포, 모니터링)
└── index.md                        (전체 목록)

docs/
└── daily-logs/
    └── [YYYY-MM-DD].md            (일일 작업 로그)
```

---

## 사용 예시

### Learning Summarizer 호출

```
/learning-summarizer 방금 배운 REST API 설계 패턴을 backend 도메인에 정리해줄래
```

→ 자동으로 knowledge-base/backend/rest-api-design.md 생성/업데이트

### Daily Work Summary 호출

```
/daily-work-summary 오늘 새롭게 배운 내용을 바탕으로 일일 로그를 작성해줄래
```

→ 자동으로 docs/daily-logs/2026-05-01.md 생성/업데이트

---

## 배운 교훈

1. **메타데이터 중요성**: 자동화 시스템은 메타데이터 기반으로 작동해야 함
2. **도메인 분류의 가치**: 체계적 분류가 나중의 검색과 재사용을 크게 향상시킴
3. **버전 관리**: 반복 학습을 지원하려면 버전 메타데이터가 필수
4. **자동화 가능성**: 대화 컨텍스트 분석으로 수동 작업 최소화 가능

