---
name: learning-summarizer
description: "개발 과정에서 마주친 실제 문제와 배운 내용을 체계적으로 정리합니다. 도메인별 분류로 검색과 재활용을 쉽게."
category: "Learning & Documentation"
---

# Learning Summarizer

개발 중 겪은 문제와 배운 내용을 도메인별로 정리하는 개인 지식 베이스.

대화 컨텍스트를 기반으로 자동 학습하고, 같은 문제 재경험 시 파일을 업데이트합니다.

## 사용법

자연스러운 대화 기반 호출:

```
/learning-summarizer [지금 대화 주제의 핵심을 정리해줄래]
```

예시:
```
/learning-summarizer 방금 우리가 나눈 Skill.md 사용법에 관련해서 핵심 부분을 요약해서 정리해줄래
```

Copilot이 자동으로:
- 현재 대화 컨텍스트 분석
- 핵심 개념 추출
- 적절한 도메인 분류
- knowledge-base에 저장 또는 기존 파일 업데이트

## 작동 원리

1. 현재 대화 컨텍스트 자동 분석
2. 핵심 개념과 문제점 추출
3. 적절한 도메인 분류 (ai-agent, backend, frontend, devops)
4. 간결한 형식으로 정리
5. knowledge-base/[도메인]/[주제].md 저장 또는 기존 파일 업데이트
6. 파일에 수정 이력 자동 기록 (작성일, 수정일, 버전)

## 저장 위치

```
knowledge-base/
├── ai-agent/         (Skill, Agent, 자동화 시스템)
├── backend/          (API, 데이터베이스, 서버)
├── frontend/         (UI, 상태관리)
├── devops/           (배포, 모니터링)
└── index.md
```

## 참고 자료

[기록 양식](./summarization-template.md) - 반복 학습을 위한 구조
[도메인 가이드](./key-concepts.md) - 카테고리 선택 기준
