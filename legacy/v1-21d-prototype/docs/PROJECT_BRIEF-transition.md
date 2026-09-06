---
description: 3분커리 프로젝트 컨텍스트 — 모든 AI 어시스턴트 대화에 자동 포함 (Continue rules + CLAUDE.md 공통)
---

# 3분커리 — 프로젝트 요약 (AI 어시스턴트 컨텍스트)

> 단일 소스: `docs/PROJECT_BRIEF.md` → `.continue/rules/project-brief.md` (심링크)로 Continue에 자동 주입
> 상세 내용은 `docs/plans/plan_*.md` 분할 파일을 참고하세요.

## 프로젝트 정체성

**3분커리 (3-min Curri)** — POSTECH 학생 맞춤형 AI 진로·학술 추천 플랫폼  
목표: "개인이 진정으로 행복한 일을 찾도록 돕는 AI 진로 설계 파트너"  
상태: MVP 개발 중 (Phase A 진행, 2026 UGRP 프로젝트)

## 기술 스택

| 레이어 | 기술 |
|--------|------|
| Backend | Python 3.14 + FastAPI + LiteLLM |
| LLM | Groq API (Llama 4 Scout, 기본) / OpenRouter (대용량 context) |
| Frontend | React + Vite |
| 데이터 | POSTECH 과목 491개 + 연구실 JSONL DB |
| 배포 환경 | GitHub Codespaces |

## 핵심 개념 — FDV (Fundamental Desire Vector)

### 신규 측정 방향 (2026-09-06)

- 사용자 정보 → FDV 담당 범위에서 **Schwartz 19가치 측정 + 개인 경험·맥락**으로 재설계 중이다.
- 제공된 PVQ-RR Word 4개 형식의 문항 카탈로그와 57문항 raw/MRAT/중심화 채점 기반을 내부 검토용으로 추가했다.
- 한국어 Word는 프로젝트 제공자가 공식 번역본으로 확인했다. 서비스는 남녀형을 통합한 1인칭 개작본을 별도 버전으로 만들며, 응답 척도와 이용 조건은 미확정이다.
- 설문 UI·응답 저장·경험 대화·추천 연결은 아직 구현하지 않았다. 기존 21차원 FDV와 자동 변환하지 않는다.
- 설계: `docs/research/fdv-setting-design.md`, 원본/실행법: `docs/references/schwartz/README.md`.

### 기존 프로토타입

현재 웹/API의 기존 구현은 4개 심리학 프레임워크를 조합한 21차원 벡터를 사용한다. 아래 내용은 신규 측정 설계와 구분한다.
- **Maslow** 4차원: self_actualization, esteem, belonging, safety
- **RIASEC** 6차원: R, I, A, S, E, C
- **SDT** 3차원: autonomy, competence, relatedness
- **Career Anchors** 8차원: technical, managerial, autonomy, security, entrepreneurial, social, challenge, lifestyle
- Ikigai = 검증 레이어 (passion/profession/mission/vocation)

**UCP** (User Capability Profile) = 역량 벡터 (~30차원, L2 도메인 기반)  
계획된 매칭 공식: `score = α×FDV_sim + β×UCP_leverage + γ×SBERT_sim` (α=0.60, β=0.20, γ=0.20). 현재 매칭 구현은 FDV 코사인 유사도를 사용하며 이 통합 공식과 구분한다.

## 시스템 파이프라인

```
관심도메인 선택(L1→L2) → 인터뷰 10-15문항 → FDV 계산(베이지안)
  → FDV 시각화 + 유저 보정 → 21차원 벡터 매칭 → Explainability 보고서
```

## 주요 파일 구조

```
backend/
  app/core/llm.py        — LiteLLM provider 추상화 (LLM_PROVIDER 환경변수)
  app/core/fdv_model.py  — FDV 데이터 모델
  app/core/bayesian.py   — 베이지안 FDV 업데이트
  app/core/matching.py   — 코사인 유사도 매칭 엔진
  app/routers/           — interview / report / session 엔드포인트
data/processed/postech/  — courses.jsonl / labs.jsonl (FDV 프로파일 포함)
docs/plans/              — dev_plan.md (원본) + plan_*.md (분할본)
```

## LLM Provider 전략

| 용도 | Provider | 모델 | 한계 |
|------|----------|------|------|
| 일반 코딩/질의 | Groq | Llama 4 Scout 17B | TPM 6K/min |
| 대용량 문서 첨부 | OpenRouter | Qwen3 235B / Coder 480B | 요청수 200/day |
| 프로덕션 보고서 | LiteLLM → Groq/OpenRouter | env로 교체 | — |

> **주의**: `@file plan_pipeline.md` (50KB) 등 대용량 파일 첨부 시 반드시 OpenRouter 모델 선택

## 현재 개발 단계 (Phase A)

- 핵심 FDV 엔진 (베이지안 업데이트) — 구현 완료
- 인터뷰 API (5단계 Phase 0 + 10문항) — 구현 완료
- 보고서 생성 LLM API — 구현 완료 (LiteLLM fallback 포함)
- 데이터: courses.jsonl 491개, labs.jsonl 구축 완료
- **미완**: 관심 도메인 L2 트리 확정, 행복 질문 슬롯, 캐릭터 인터뷰 UI

## 코딩 컨벤션

- 한국어 주석/설명, 영어 코드 식별자
- LLM 레이어: `backend/app/core/llm.py` — `LLM_PROVIDER` 환경변수로 provider 교체
- 보안: API 키는 `.env`에만, 절대 코드에 하드코딩 금지
- 새 엔드포인트는 `backend/app/routers/` 아래 라우터 파일에 추가
