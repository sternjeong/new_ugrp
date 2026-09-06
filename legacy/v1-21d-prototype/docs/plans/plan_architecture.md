<!-- plan_architecture.md — Explainability 원칙 · 기술 아키텍처 -->
<!-- 원본: docs/plans/dev_plan.md §5 §6 -->
<!-- plan_sync MCP 서버가 dev_plan.md 변경 시 자동 갱신합니다 -->

## 5. Explainability 설계 원칙

> "설명 가능한 추천이야말로 사용자에게 진정한 효용을 줄 수 있다"

Explainability는 기능이 아니라 **시스템 설계 원칙**이다. 아래 3개 레벨에서 일관되게 확보한다.

### Level 1: 욕망 분해의 투명성 (Phase 2)
유저가 자신의 FDV를 직접 보고 수정할 수 있다. "AI가 나를 이렇게 분석했다"가 블랙박스가 아닌 수정 가능한 데이터로 제시된다.

### Level 2: 매칭 근거의 투명성 (Phase 3)
추천 점수가 욕망 정렬(FDV) + 역량 leverage(UCP) + 시맨틱 유사도(Dense)의 세 항으로 분해되어 제시된다. 각 항이 최종 점수에 얼마나 기여했는지 수치로 확인 가능하다.

### Level 3: 결과 보고서의 투명성 (Phase 4)
**답변 역추적(Answer Traceability)**이 핵심이다. 모든 FDV 차원 점수는 어떤 질문의 어떤 답변이 기여했는지 인용문 형태로 제시된다. 유저는 수치의 근거를 자신의 실제 응답으로 역추적할 수 있다. 강한 매칭(✅)·약한 매칭(⚠️)·Gap 분석·반사실 설명(What-if)을 포함해, 유저가 추천을 능동적으로 검토하고 반박할 수 있는 수준을 목표로 한다.

### Level 4: 역량 leverage 투명성 (UCP)
욕망 정렬만이 아니라 "현재 자원을 얼마나 활용하는 경로인가"도 수치(leverage 준비도)로 명시된다. 욕망이 강해도 준비가 부족하면 보고서에 역량 개발 로드맵이 함께 제시된다.

---

### 벡터 임베딩의 Explainability 활용

벡터 임베딩이 Explainability에 **실제 효용**을 주는 방식만 기술한다.

#### ✅ Custom Tag Score Vector (핵심 수단)

각 자원(과목·연구실)의 텍스트를 21개 앵커 문장과의 SBERT 유사도로 점수화하면, Dense 벡터와 달리 **각 점수가 심리학적 의미를 가진다**. 이것이 추천 근거 제시의 직접적 기반이다.

```
앵커 문장 예시 (RIASEC-I 차원):
  "이 활동은 독립적 분석, 이론적 탐구, 아이디어 발전을 요구합니다"

연구실 A의 RIASEC-I 점수 = cosine_sim(연구실A 텍스트 임베딩, 앵커_RIASEC-I 임베딩)
  → 0.91 → "탐구형 성향과 강하게 일치" 로 해석 및 표시 가능
```

Dense SBERT 벡터는 시맨틱 보조 역할로만 사용하며, 직접적인 추천 근거로 사용하지 않는다 (해석 불가).

#### ✅ 차원별 기여 분해 (Dimension-wise Attribution)

총 매칭 점수를 21개 차원의 기여도로 분해하여, 추천 보고서의 "차원별 매칭 근거" 테이블을 자동 생성한다.

#### ✅ Gap Analysis (미충족 욕망 탐지)

`FDV - (추천 자원들의 가중 평균 벡터)` 를 계산하면 **어느 욕망 차원이 현재 추천에서 충족되지 않는지** 파악할 수 있다.
→ 보고서의 "보완 고려사항" 섹션에 활용 (예: "관계성 욕구를 보완할 학회/스터디 활동 추천")

#### ❌ UMAP/t-SNE 시각화

유저에게 2D 좌표계로 자신의 위치를 보여주는 방식. 시각적으로 흥미롭지만, 21차원을 2D로 압축하면서 의미가 왜곡되어 실질적 Explainability를 해칠 수 있다. 나중 단계에서 실험적으로만 고려.

---

## 6. 기술 아키텍처 요약

```
Frontend (React/Vite)
  ↕ REST API
Backend (FastAPI / Python)
  ├── Decomposition Service
  │     └── FDV Calculator (21차원 앙상블 벡터 생성)
  │     └── Bayesian Updater (답변 → FDV 업데이트)
  ├── Embedding Engine (Phase B 예정)
  │     └── SBERT (시맨틱 Dense 벡터)
  │     └── Custom Tag Scorer (21개 앵커 문장 기반 프레임워크 벡터)
  ├── Matching Engine
  │     └── 코사인 유사도 연산 (프레임워크 벡터, 현재 in-memory)
  │     └── Vector DB (Qdrant 또는 Chroma, Phase B 예정)
  ├── Report Generator
  │     └── LLM 서비스 — LiteLLM 추상화 레이어 (§6.1 참조)
  │     └── Ikigai 검증 모듈
  └── User Profile Store
        └── In-memory (MVP) → PostgreSQL (Phase D)
LLM 레이어 (backend/app/core/llm.py)
  └── LiteLLM → provider 라우팅
        ├── [개발] Groq API (llama-3.3-70b, 무료) ← 현재 기본값
        ├── [보조] Cerebras API (llama-3.3-70b, 초고속 무료)
        ├── [프로덕션] OpenRouter (비용 최적화, 다중 모델)
        └── [fallback] 템플릿 보고서 (LLM 없이 항상 동작 보장)
```

**비용 구조 (현행 — LiteLLM + Groq 무료 API)**:
- 개발 단계: Groq 무료 티어 (1,000 req/day, llama-3.3-70b) — **비용 $0**
- Phase 3 (매칭): LLM 호출 없음, 벡터 연산만 — 핵심 비용 절감 포인트 유지
- FDV 재사용: 재방문 시 인터뷰 재진행 없으면 LLM 호출 없음
- 프로덕션 전환 시: `LLM_PROVIDER=openrouter` 한 줄로 교체, 코드 수정 불필요
- 사용자 증가 → provider 교체 또는 병렬 사용으로 대응 (코드 변경 없음)

---

### 6.1 LLM 레이어 설계 — LiteLLM Provider 추상화

**핵심 원칙**: `backend/app/core/llm.py`는 LiteLLM을 통해 모든 provider를 동일 인터페이스로 추상화. `LLM_PROVIDER` 환경변수 하나로 코드 변경 없이 provider 전환.

#### 현행 Provider 구성

| `LLM_PROVIDER` 값 | 실제 모델 | 비용 | 용도 |
|-------------------|-----------|------|------|
| `groq` **(기본)** | groq/llama-3.3-70b-versatile | 무료 (1,000 RPD) | 개발 전반 |
| `groq_fast` | groq/llama-3.1-8b-instant | 무료 (14,400 RPD) | 빠른 테스트 |
| `cerebras` | cerebras/llama-3.3-70b | 무료 (1M tok/hr) | 속도 최우선 |
| `openrouter` | llama-3.3-70b-instruct:free | 무료 (rate limit) | 대안 fallback |
| `gemini` | gemini/gemini-2.0-flash-lite | 무료 (쿼타 한정) | 레거시 |

#### 모델 성능 비교 (한국어 기준)

| 모델 | 한국어 | 추론 품질 | 비고 |
|------|--------|-----------|------|
| **Llama 3.3 70B** (Groq) | ★★★★★ | ★★★★★ | **현재 기본값** |
| **Qwen 2.5 72B** (OpenRouter) | ★★★★★ | ★★★★☆ | 한국어 최강 |
| **DeepSeek R1** (Groq) | ★★★★☆ | ★★★★★ | 추론 특화 |
| **EXAONE 3.5 7.8B** (자체 서빙) | ★★★★★ | ★★★★☆ | 프로덕션 후보 |

#### Provider 전환 방법

```bash
# backend/.env 에서 한 줄만 변경
LLM_PROVIDER=groq        # 개발 (기본)
LLM_PROVIDER=groq_fast   # 빠른 테스트
LLM_PROVIDER=cerebras    # 속도 최우선
LLM_PROVIDER=openrouter  # 프로덕션 전환 시
```

#### 프로덕션 로드맵

- **개발 단계 (현재)**: Groq 무료 API → 비용 $0
- **베타 단계**: OpenRouter (pay-per-use, 비용 최소화)
- **프로덕션**: vLLM 자체 서빙 검토 (EXAONE 3.5 또는 Qwen 2.5, GPU 서버 필요)

> 자체 서빙 전환 시에도 `LLM_PROVIDER=custom_vllm` 한 줄 추가로 대응 가능. 코드 수정 불필요.

---

### 데이터 폴더 구조

```
data/
  raw/                          # 수집 원본 (크롤링 결과 등)
    postech/
      curriculum/               # 강의계획서 원본 HTML/PDF
      labs/                     # 연구실 홈페이지 원본
  processed/                    # 정제된 구조화 데이터 (jsonl/json)
    postech/
      curriculum/
        postech_curriculum_data.jsonl   ← ✅ 491과목 수집 완료
      labs/                     # 연구실 데이터 (크롤링 후 추가)
      research_topics/          # 연구 주제 후보 목록
  embeddings/                   # 사전 계산된 벡터 캐시 (재계산 방지)
    postech/
      curriculum/               # 과목 임베딩 (.npy 또는 .pkl)
      labs/                     # 연구실 임베딩
```

임베딩은 DB 구축 후 캐시로 저장하여 매 요청마다 재계산하지 않는다. 앵커 문장이 변경될 때만 재임베딩 실행.

---

