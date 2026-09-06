# 3분커리 - 개발 설계 계획서

> 작성일: 2026-05-03  
> 최종 수정: 2026-05-05  
> 작성자: 최선우 (w/ Claude Code)  
> 상태: Draft v7 — 데이터 정제 + POSTECH 학과 기반 Phase 0 재설계

### 변경 이력 (v7, 2026-05-05)

| 항목 | 변경 내용 |
|------|---------|
| **curriculum 데이터 정제** | `postech_curriculum_data.jsonl` 전면 재정비: prerequisites 제거, `department` 필드 추가, 멀티과목 분리(7개 → 개별 항목), 연구/캡스톤 과목 18개 학과별 설명 보완 |
| **courses.jsonl 재정비** | `type`·`prerequisites` 필드 제거, `department` 추가(curriculum과 100% 매칭), 멀티과목 7개 분리로 491 → 499개 |
| **labs.jsonl 재정비** | `type` 필드 제거, 대학원·특수전공 7개를 학부 학과로 매핑(반도체대학원→반도체공학과, 인공지능대학원→컴퓨터공학과 등), courses와 department 통일 |
| **백엔드 /interview/courses** | 그룹화 기준을 L2 도메인 → POSTECH 학과(`department` 필드)로 전환. 응답 키 `courses_by_domain` → `courses_by_department` |
| **Phase 0 수강 과목 UI 전면 재설계** | 6개 임의 그룹 → 12개 POSTECH 학과 아코디언. 학과 선택 UI도 POSTECH 실제 학과명 기반 3열 그리드로 개편. 전체 검색 시 학과 뱃지 표시 |
| **api.ts 업데이트** | `getCoursesByDomain` → `getCoursesByDepartment`로 함수명·응답타입 변경 |

### 변경 이력 (v6, 2026-05-05)

| 항목 | 변경 내용 |
|------|---------|
| **LLM 레이어 전면 교체** | Gemini SDK 직접 호출 → LiteLLM 기반 provider-agnostic 구조로 전환. `LLM_PROVIDER` 환경변수 하나로 provider 교체 가능 |
| **Groq API 개발 환경 구축** | Groq 무료 API (llama-3.3-70b-versatile) 를 기본 provider로 채택. Gemini 쿼타 소진 문제 해결 |
| **500 에러 완전 수정** | Gemini `ClientError`(429)가 `RuntimeError` catch에서 누락돼 500 반환되던 버그 수정. 모든 예외를 잡아 template fallback으로 처리 |
| **보고서 생성 fallback 강화** | LLM 호출 실패 시 FDV 데이터 기반 템플릿 보고서 자동 반환 — 500 에러 원천 차단 |

### 변경 이력 (v5, 2026-05-04)

| 항목 | 변경 내용 |
|------|---------|
| **버그픽스** | 보고서 생성 버튼 무반응 해결 — `try/catch` + 로딩 상태 + 에러 메시지 추가, `require_session` 404 HTTP 에러로 변환 |
| **Phase 0 재설계** | 입력 단계를 5단계로 재편: 기본정보 → 수강과목 → 관심분야 L1 → L2 → 경험 프로파일 |
| **수강 과목 선택 UI** | 학과별 토글(아코디언) + 과목 검색 기능 — 499개 POSTECH 과목을 12개 학과로 분류 (v7에서 POSTECH 실제 학과 기준으로 재편) |
| **경험 프로파일 개편 (Q3)** | 카테고리별 구체적 활동명 자유 입력 + 만족도 슬라이더(1~10) 도입. 만족도 × 카테고리 기본값으로 FDV를 직접 boost |
| **행복 질문 개인화** | Q10을 정적 목록에서 제거. 9문항 완료 후 세션 FDV의 지배적 차원(challenge/social/technical/autonomy/relatedness/self_actualization)을 분석해 맞춤 질문 동적 생성 |
| **백엔드 신규 엔드포인트** | `GET /api/interview/courses` — 학과별 과목 목록, `GET /api/interview/happiness-question/{session_id}` — 개인화 행복 질문 |

---

## 1. 제품 비전 및 핵심 전제

### 비전
**"개인이 진정으로 행복한 일을 찾도록 돕는 AI 진로 설계 파트너"**

대학이라는 시작점에서, 유저의 관심사·성향·커리큘럼 데이터를 바탕으로 개개인에 최적화된 진로 Path 및 연구실/연구 주제를 추천한다.

### 핵심 철학적 전제

| # | 전제 | 의미 |
|---|------|------|
| 1 | 사람들은 자신이 행복을 느끼는 일을 해야 한다 | 추천의 기준은 "사회적 인기"가 아닌 "개인의 행복 극대화" |
| 2 | 니즈와 바람은 파고들면 본질적인 욕망으로 분해된다 | 표면적 관심사 뒤에는 구조화 가능한 fundamental 욕망이 있다 |
| 3 | 그 욕망들의 교집합을 재구성하면 최적 진로 방향이 나온다 | 분해된 욕망들의 조합 → 진로 방향 → 구체적 자원 매칭 |

이 전제는 시스템 전체 파이프라인의 설계 원칙이다.

---

## 2. 욕망 분해(Desire Decomposition) 프레임워크

### 왜 욕망 분해가 필요한가?

유저가 "AI가 좋아요"라고 말할 때, 그 이면에는 매우 다른 욕망이 존재할 수 있다:

- "복잡한 문제를 수학적으로 풀고 싶다" → 탐구적 성향, 이론 지향
- "사람들의 삶을 바꾸는 기술을 만들고 싶다" → 사회적 영향력, 응용 지향  
- "AI가 취업에 유리하기 때문이다" → 안정/보상 지향
- "팀을 리드해서 뭔가를 만들어내는 게 좋다" → 리더십, 창업 지향

동일한 관심사 키워드도 fundamental 욕망에 따라 전혀 다른 최적 진로로 연결된다. 따라서 표면적 관심사가 아닌 **욕망의 본질**을 먼저 파악해야 한다.

### 이론적 근거

욕망 분해에는 아래 **4개 프레임워크를 모두 앙상블(Ensemble)**하여 활용한다. 각 프레임워크는 욕망의 서로 다른 측면을 포착하므로, 개별 사용보다 조합이 더 풍부한 Fundamental Desire Vector (FDV)를 만들어낸다. Ikigai는 별도 축으로 사용하는 대신, **최종 결과의 검증 레이어**로 사용한다.

---

#### ✅ [앙상블 축 1] Maslow의 욕구 위계 — "무엇이 나를 움직이는가?"

진로 만족도와 가장 직접 연결되는 층위. 생리적 욕구는 진로 설계에서 간접 요소이므로 4단계만 사용.

```
자아실현 (Self-Actualization) — 잠재력 실현, 창조, 성장, 의미 추구
존중 (Esteem)                — 성취감, 인정, 사회적 지위, 전문성
소속/관계 (Love/Belonging)   — 협업, 커뮤니티, 인간적 연결
안전 (Safety)                — 안정적 직업, 예측 가능성, 경제적 보장
```

---

#### ✅ [앙상블 축 2] Holland RIASEC — "어떻게 일할 때 몰입하는가?"

직업 적성 분야에서 가장 많이 검증된 모델. 6가지 성향 유형의 조합으로 작업 환경 선호도를 설명한다.

```
R — Realistic:     실용적·물리적 작업, 도구/기계/자연 지향
I — Investigative: 탐구·분석·연구, 이론 및 아이디어 지향
A — Artistic:      창의적·표현적, 비구조적 환경 선호
S — Social:        사람과의 상호작용, 가르치고 돕는 것 선호
E — Enterprising:  리더십·설득·비즈니스, 결과와 영향력 지향
C — Conventional:  구조적·체계적, 데이터·규칙·정확성 지향
```

---

#### ✅ [앙상블 축 3] Self-Determination Theory (SDT) — "언제 내적 동기가 생기는가?"

Deci & Ryan(1985)의 심리학 이론. 인간의 내적 동기를 3가지 기본 심리 욕구로 설명한다. 외적 보상 없이도 지속하게 만드는 힘의 원천을 파악하는 데 유리하다.

```
자율성 (Autonomy)    — 내가 주도적으로 결정하고 행동할 수 있는가
유능감 (Competence)  — 내 능력을 발휘하고 성장하는 느낌이 있는가
관계성 (Relatedness) — 의미 있는 사람들과 연결되어 있다는 느낌이 있는가
```

> 이 세 가지가 충족될 때 번아웃 없이 지속 가능한 동기가 생긴다는 점에서 "행복한 진로"의 기준으로 직접 활용 가능.

---

#### ✅ [앙상블 축 4] Career Anchors (Schein, 1978) — "절대 포기 못 하는 것은?"

Edgar Schein이 개발한 8가지 커리어 앵커. 개인이 경력 선택 시 절충하지 않는 핵심 가치를 나타낸다.

```
기술/기능적 역량   — 특정 분야에서 전문가가 되는 것
총괄 관리 역량     — 조직을 이끌고 성과를 내는 것
자율/독립성        — 자신만의 방식과 속도로 일하는 것
안전/안정성        — 예측 가능하고 안정적인 환경
창업가적 창의성    — 새로운 것을 만들어내고 리스크를 감수
사회적 기여        — 세상을 더 나은 곳으로 만드는 것
순수한 도전        — 어렵고 복잡한 문제를 해결하는 것 자체
생활 방식 통합     — 일과 삶의 균형 유지
```

> 직업 유형보다 **"나는 어떤 조건에서 일할 때 의미를 느끼는가"**에 초점을 맞추기 때문에 Maslow와 보완적으로 사용하기 좋다.

---

#### ✅ [검증 레이어] Ikigai 4원소 — "앙상블 결과가 균형 잡혔는가?"

```
좋아하는 것 (Passion)           × 잘하는 것 (Profession)
세상이 필요로 하는 것 (Mission)  × 돈이 되는 것 (Vocation)
```

4가지 원의 교집합이 "이상적 진로"라는 개념. 앙상블 FDV와 최종 추천 결과를 이 4원소에 매핑하여, 특정 영역(예: Mission 또는 Vocation)이 과도하게 무시되지 않았는지 **검증하는 레이어**로 활용한다. 불균형이 감지되면 추천 보고서에 "보완 고려사항"으로 제시.

---

### 앙상블 프레임워크 구조

4개 프레임워크는 각각 욕망의 **다른 층위**를 담당한다:

| 프레임워크 | 질문 | 담당 층위 |
|-----------|------|---------|
| Maslow | "무엇이 나를 움직이는가?" | 동기의 근원 (욕구의 계층) |
| RIASEC | "어떻게 일할 때 몰입하는가?" | 작업 방식 선호 (환경·행동 유형) |
| SDT | "언제 내적 동기가 유지되는가?" | 지속 가능성 (번아웃 방지) |
| Career Anchors | "절대 포기 못 하는 것은?" | 가치 우선순위 (비절충 조건) |

이 4축을 합산하면 총 **21개의 해석 가능한 차원**이 생성된다:
- Maslow 4차원 + RIASEC 6차원 + SDT 3차원 + Career Anchors 8차원

각 프레임워크의 기여 가중치는 초기에는 동등하게 설정하고, 이후 사용자 검증 데이터를 통해 조정한다 (A/B 테스트 대상은 프레임워크 선택이 아니라 **각 축의 가중치 조합**).

가중치는 **두 가지 레벨**에서 관리된다:

| 레벨 | 의미 | 현재 상태 | 발전 방향 |
|------|------|---------|---------|
| **축 내부 가중치 (Intra-framework)** | 각 프레임워크 내 차원 간 상대적 중요도 (예: RIASEC-I vs RIASEC-A의 변별력 차이) | 균등 | 유저별 응답 패턴으로 학습 |
| **축 간 가중치 (Inter-framework)** | 4개 프레임워크 블록 자체의 상대적 기여 비율 (예: 특정 진로 방향에서 Career Anchors가 Maslow보다 더 예측력이 높을 수 있음) | 균등 | 진로 방향 유형별 최적 조합 학습 |

초기에는 두 레벨 모두 균등 설정. 추후 누적 사용자 데이터를 통해 **진로 방향 유형별 최적 가중치 조합**을 학습하는 방향으로 발전시킨다. 이는 장기 로드맵에서 FDV 자체의 개인화 정밀도를 높이는 핵심 요소다 (Phase E 이후 연구 과제).

검증 지표: 유저 "이게 맞다" 확인율, 추천 만족도, FDV 수정 빈도

---

### Fundamental Desire Vector (FDV) 정의

욕망 분해의 결과물. **4개 앙상블 프레임워크 전체 차원(총 21차원)**으로 구성된 완전 해석 가능한(fully interpretable) 벡터다.

```json
{
  "maslow": {
    "self_actualization": 0.8,
    "esteem": 0.6,
    "belonging": 0.3,
    "safety": 0.2
  },
  "riasec": {
    "R": 0.1, "I": 0.9, "A": 0.5,
    "S": 0.3, "E": 0.6, "C": 0.7
  },
  "sdt": {
    "autonomy": 0.9,
    "competence": 0.85,
    "relatedness": 0.35
  },
  "career_anchors": {
    "technical_functional": 0.85,
    "managerial": 0.2,
    "autonomy_independence": 0.9,
    "security_stability": 0.15,
    "entrepreneurial_creativity": 0.5,
    "social_contribution": 0.55,
    "pure_challenge": 0.88,
    "lifestyle_integration": 0.4
  },
  "ikigai_validation": {
    "passion": 0.88,
    "profession": 0.75,
    "mission": 0.6,
    "vocation": 0.4
  },
  "happiness_anchors": ["알고리즘 최적화할 때", "혼자 집중해서 구현할 때"]
}
```

- **21개 프레임워크 차원**: 각 수치는 0-1 범위의 해석 가능한 점수
- **ikigai_validation**: 앙상블 FDV를 Ikigai 4원소로 변환한 검증용 파생값
- **happiness_anchors**: 유저가 직접 서술한 행복 기억 키워드 — 자연어 추천 생성 시 공명 포인트로 활용

이 FDV가 커스텀 프레임워크 기반 벡터 공간에 임베딩되어, 과목·연구실·연구 주제 DB와의 유사도 연산 입력으로 사용된다.

---

### User Capability Profile (UCP) — 역량 레버리지 레이어

FDV는 순수하게 **욕망/동기** 벡터다. 최적 진로 추천을 위해서는 유저가 **현재 어떤 자원을 가졌는가**도 고려해야 한다. 이를 위해 FDV와 별도로 UCP(User Capability Profile)를 수집한다.

**FDV와 UCP의 역할 구분**

| | FDV (욕망 벡터) | UCP (역량 벡터) |
|---|---|---|
| 핵심 질문 | "나는 무엇을 원하는가?" | "나는 지금 무엇을 가졌는가?" |
| 수집 경로 | 욕망 분해 인터뷰 (Phase 1) | Phase 0 말미 3문항 (30-60초) |
| 역할 | 진로 방향 결정의 핵심 입력 | Leverage 가능성 계산의 보조 입력 |
| 가변성 | 느리게 변함 (근본 욕망) | 빠르게 변함 (경험 누적에 따라) |

**기존 프레임워크와의 관계 정리**

FDV의 SDT-Competence("유능감 욕구")와 CA-Technical("전문성 욕구")는 각각 "성장하고 싶다", "전문가가 되고 싶다"는 **욕망의 측면**을 담는다. **현재 실제로 무엇을 얼마나 잘하는가**는 이 두 차원에 포함되지 않는다. 따라서 UCP는 FDV를 수정하는 것이 아니라 **별도 레이어**로 추가한다.

**UCP 수집 방법 (Phase 0, 5단계 개편 — v5)**

> **학과와 UCP의 관계**: 학과 소속은 **진로 방향 추천(FDV 기반)에는 전혀 영향을 주지 않는다**. 단, 수강 과목 목록 초기 탐색의 기준점으로 약하게 사용된다. 핵심 신호는 유저가 직접 입력하는 과목·경험 데이터다.

```
[Step 1] 기본 정보 — 1개 화면
  Q0: 현재 소속 전공/학과
      CS/SW / 전자전기 / 수학·물리 / 생명·바이오 / 화학·신소재 / 인문·사회 / 없음
  Q1: 현재 학년 (1학년 ~ 대학원)

[Step 2] 수강 과목 선택 — 1개 화면 (토글 UI)
  POSTECH 전체 과목(491개)을 6개 학과 그룹으로 분류 → 학과 버튼 클릭 시 과목 목록 펼침(토글)
  - 과목명 검색 기능 제공
  - 선택한 과목 → 세션에 completed_courses로 저장
  - 향후 UCP 역량 계산 및 추천 보고서에서 활용

[Step 3~4] 관심 도메인 선택 — L1 → L2 (기존 유지)

[Step 5] 경험 프로파일 — 1개 화면 (개편된 Q3)
  5개 카테고리로 분류, 각 카테고리에서 활동을 직접 입력 + 만족도 슬라이더(1~10)
  
  📚 수업 프로젝트 / 과제        → 활동명 입력 + 만족도
  💡 개인 사이드 프로젝트        → 활동명 입력 + 만족도
  🔬 학부 연구 / 연구실 참여     → 활동명 입력 + 만족도
  🏢 외부 인턴십 / 대외 활동     → 활동명 입력 + 만족도
  🚀 창업 / 팀 프로젝트 리드    → 활동명 입력 + 만족도
  
  각 카테고리당 최대 4개 활동 입력 가능.
  비워두면 해당 카테고리 미경험으로 처리.
```

**만족도 가중치 반영 방식 (v5)**

단순한 경험 유무 체크가 아닌, **만족도 × 카테고리 기본 기여값**으로 FDV를 직접 boost:

```python
EXP_BASE = {
    "coursework":          0.08,   # 수업 프로젝트
    "personal_project":    0.14,   # 개인 프로젝트
    "research_internship": 0.22,   # 연구 참여
    "external_internship": 0.18,   # 외부 인턴십
    "startup_lead":        0.20,   # 창업/팀 리드
}

for activity in activities:
    sat_weight = activity.satisfaction / 10.0  # 1~10 → 0.1~1.0
    bonus = EXP_BASE[activity.category] * sat_weight
    # → career_anchors, sdt 관련 FDV 차원에 직접 누적 boost
```

예시: 연구 참여 + 만족도 9 → `bonus = 0.22 × 0.9 = 0.198`, career_anchors.technical 에 누적

**UCP 역량 벡터 차원 설계 — L2 도메인 트리 기반**

UCP는 Phase 0에서 이미 수집한 L2 도메인 목록을 차원으로 그대로 사용한다. 별도의 임베딩 없이 규칙 기반으로 수치화하기 때문에, 일관성과 해석 가능성이 모두 보장된다.

```
UCP 차원 (= Phase 0 L2 목록 전체, 약 30차원)

[소프트웨어/AI/데이터]          [전자/하드웨어/임베디드]
  dim 0 : ML/딥러닝/AI           dim 5 : 반도체/칩 설계
  dim 1 : 시스템/인프라/보안      dim 6 : 임베디드/로보틱스
  dim 2 : 데이터 분석/통계        dim 7 : 신호처리/통신
  dim 3 : SW 공학/HCI/UX         dim 8 : 전력/에너지 시스템
  dim 4 : 이론 CS/알고리즘
                                 [수학/이론물리/기초과학]
[생명과학/바이오/의료]             dim 9 : 순수수학/위상
  dim 13: 분자/세포생물학         dim 10: 이론물리/양자
  dim 14: 시스템 생물학           dim 11: 계산과학/수치해석
  dim 15: 의공학/의료기기          dim 12: 통계/확률론
  dim 16: 신경과학
  dim 17: 컴퓨테이셔널 바이오     [화학/신소재/에너지]
                                  dim 18: 유기/무기화학
[사회/정책/인문 융합]              dim 19: 신소재/나노
  dim 24: 과학기술정책             dim 20: 에너지/환경 소재
  dim 25: 경제/데이터 경제학       dim 21: 고분자/바이오소재
  dim 26: 교육/EdTech
  dim 27: 심리/행동과학           (총 28~32차원 — L2 트리 확정 후 고정)
  dim 28: 윤리/STS
```

**UCP 벡터 계산 — 규칙 기반, SBERT 불필요**

```python
# 기반 점수: 자신있는 L2 도메인 선택 → 해당 차원 0.50
# 경험 유형: 선택된 모든 도메인에 동일하게 가산

EXP_DELTA = {
    "coursework":          0.10,   # 수업 프로젝트
    "personal_project":    0.15,   # 개인 사이드 프로젝트
    "research_internship": 0.25,   # 학부 연구 참여
    "external_internship": 0.20,   # 외부 인턴십
    "startup_lead":        0.20,   # 창업/팀 리드 경험
}

def compute_ucp_vector(ucp_raw: dict, n_dims: int) -> np.ndarray:
    vec = np.zeros(n_dims)
    exp_bonus = sum(EXP_DELTA[e] for e in ucp_raw["experience_types"])

    for domain_key in ucp_raw["confident_domains"]:
        idx = L2_TO_IDX[domain_key]        # Phase 0 L2 → 인덱스 매핑
        vec[idx] = min(0.50 + exp_bonus, 1.0)

    return vec
```

예시: ML/AI 자신있음 + 학부 연구 참여 → `vec[0] = min(0.50 + 0.25, 1.0) = 0.75`

**자원 Skill_Vec 생성 — LLM 일회성 라벨링 (DB 구축 시 1회)**

자원 텍스트를 읽고 "이 자원이 각 L2 도메인을 얼마나 요구하는가"를 LLM이 점수화. 결과는 캐시 저장 후 재사용.

```python
# 자원 라벨링 프롬프트 (오프라인, 1회 실행)
prompt = f"""
다음 과목/연구실 설명을 보고, 아래 도메인별 필요 역량 수준을 0-1로 평가하세요.
(0: 전혀 필요 없음 / 0.5: 보통 / 1: 핵심적으로 필요)

[설명 텍스트]
{resource_text}

출력 형식 (JSON):
{{"ML_AI": 0.8, "Systems_Infra": 0.2, "Theory_CS": 0.7, ...}}
"""
# 생성된 JSON → Skill_Vec으로 변환 후 Vector DB에 저장
```

**UCP JSON 구조 (저장 형태)**

```json
{
  "year": 2,
  "confident_domains": ["ML_AI", "Theory_CS"],
  "experience_types": ["coursework", "research_internship"],
  "ucp_vector": [0.75, 0.0, 0.0, 0.0, 0.75, 0.0, ...],
  "leverage_readiness": 0.72
}
```

`leverage_readiness`는 Phase 3에서 선택된 진로 방향과 UCP 간 준비도를 계산한 결과값으로, 보고서의 "현재 역량 활용도" 지표로 표시된다.

**UCP 기반 추천 신호 해석**

| FDV 정렬 | UCP 정렬 | 해석 | 보고서 메시지 |
|----------|----------|------|------------|
| 높음 | 높음 | 욕망 + 역량 모두 일치 | "지금 바로 시작할 수 있는 가장 자연스러운 경로" |
| 높음 | 낮음 | 욕망은 강하지만 준비 필요 | "원하는 방향이지만 역량 개발 로드맵 제시" |
| 낮음 | 높음 | 역량은 있지만 동기가 약함 | "현재 잘하지만 장기 동기 유지에 주의 필요" |
| 낮음 | 낮음 | 비추천 | 상위 목록에서 제외 |

---

## 3. 시스템 전체 파이프라인

```
[유저 입력]
  Branch 구조 도메인 선택 (1-2분) — L1 대분류 → L2 세부 영역 → L3 관심 태그
        ↓
[Phase 0: 관심 도메인 탐색 결과]
  선택된 도메인 → FDV RIASEC 초기값 설정 + 이후 인터뷰 맥락 결정
        ↓
[유저 입력]
  개인화된 객관식+기타 인터뷰 (10-15문항, 5분 내외) — 행복 질문 선택지 도메인 맞춤 생성
        ↓
[Phase 1: 욕망 분해 (Desire Decomposition)]
  LLM (앙상블: Maslow + RIASEC + SDT + Career Anchors)
  → 인터뷰 응답 → Fundamental Desire (raw) 추출
  → 출력: Fundamental Desire Vector (FDV, 21차원) + happiness_anchors
        ↓
[Phase 2: FDV 확인 및 보정 — ✅ 확정된 핵심 기능]
  유저에게 21차원 FDV를 프레임워크별 시각화로 제시
  → 유저가 직접 수정/가중치 조정 가능
  → Ikigai 검증 레이어: 4원소 균형 확인, 불균형 시 경고
        ↓
[Phase 3: 커스텀 벡터 공간에서의 매칭]
  FDV (21차원 프레임워크 공간)  ←──────────────────────────────┐
  ↕ 코사인 유사도 계산                                          │
  자원 벡터 DB (과목·연구실·연구 주제 — 동일한 21차원 공간에 임베딩)  ┘
  → 각 자원에 대해 프레임워크 차원별 매칭 점수 산출 (설명 가능)
  → (보조) SBERT 시맨틱 벡터로 Dense 유사도 추가
  → 총점 = α × 프레임워크 유사도 + β × SBERT 유사도
        ↓
[Phase 4: 보고서 생성 (Explainability Report)]
  LLM이 매칭 결과 + FDV + 차원별 점수를 종합
  → 1차 목표: 상세한 보고서 형태 출력 (§5 참조)
        ↓
[Dynamic Dashboard 출력]
  - 나의 욕망 프로파일 (레이더 차트, 프레임워크별 시각화)
  - 진로 방향 분석 (상위 3가지 + 이유)
  - 추천 연구실 / 과목 / 연구 주제 (근거 포함)
  - 커리어 방향성 로드맵
  - Ikigai 균형 검증 다이어그램
  - 관심사 변화 시 자동 업데이트
```

---

## 4. 각 Phase 상세 설계

### Phase 1: 욕망 분해 엔진

**역할**: LLM이 심리학적 프레임워크를 기반으로, 유저의 표면적 관심사를 fundamental 요소로 쪼개는 구조화된 인터뷰를 수행한다.

#### 인터뷰 UX 설계 원칙

**기본 방식: 객관식 선택지 + 필수 "기타" 옵션**

모든 질문은 4-5개의 객관식 선택지를 제공하되, 마지막 항목은 반드시 직접 입력 가능한 `(e) 직접 입력하기` 옵션을 포함한다. 사용자가 선택지에 없는 자신만의 답이 명확할 때 억지로 제한하지 않기 위함이다.

```
질문: "AI의 어떤 부분이 가장 설레나요?"

  (a) 수학적/이론적 아름다움을 탐구하는 것
  (b) 실제 세상 문제를 해결하는 데 적용하는 것
  (c) 팀과 함께 제품을 만들어가는 과정
  (d) 많은 사람들에게 영향을 미치고 가르치는 것
  (e) 직접 입력하기: _______________
```

**LLM의 역할**: 유저의 응답을 보고 다음 질문의 선택지를 동적으로 생성한다 (고정 설문이 아닌 분기형 인터뷰). 각 선택지는 특정 Maslow/SDT 차원의 점수에 가중치를 갖도록 사전 설계된다.

**캐릭터 기반 인터뷰 진행 (설계 예정)**

모든 질문은 우리 서비스를 대표하는 캐릭터가 전달한다. 캐릭터가 직접 말을 걸어오는 방식은 심리검사·설문지 느낌을 줄이고 사용자의 심리적 장벽을 낮춘다. 캐릭터의 외형·말투·세계관 설계는 별도로 진행 예정 → 로드맵 Phase A 참조.

---

#### Phase 0: 관심 도메인 탐색 (Interest Domain Discovery)

본격적인 인터뷰 시작 전, 유저가 자신의 관심 분야를 **branch 구조의 객관식 흐름**으로 선택하도록 한다. 이 단계는 이후 인터뷰 질문의 맥락(context)을 설정하고, 개인화된 선택지 생성의 input이 된다.

**도메인 트리 구조 — 학과 비종속(Department-Agnostic) 지식 도메인 분류**

> **설계 원칙**: 이 트리는 "어느 학과 소속인가"가 아니라 **"어떤 지식 공간에 끌리는가"** 를 탐색하기 위한 것이다. 학과는 대학 행정의 편의 구조이지, 개인의 욕망과 역량을 담는 단위가 아니다. CS 전공자가 바이오인포마틱스를 선택하거나, 수학 전공자가 HCI를 탐색하는 것은 이 시스템에서 완전히 자연스러운 경로다. 자원 DB(과목·연구실)도 학과 소속이 아닌 **지식 도메인 태그**로 분류된다.

| Level | 역할 | 화면 수 | 제한 |
|-------|------|---------|------|
| Level 1 | 대분류 선택 | 1개 화면 | 최대 2개 선택 |
| Level 2 | 세부 영역 선택 | L1 선택당 1개 화면 | 최대 3개 선택 |
| Level 3 | 구체적 관심 태그 (선택, skip 가능) | L2 선택당 1개 화면 | 자유 선택 |

**Level 1 대분류**

```
(a) 소프트웨어 / AI / 데이터
(b) 전자 / 하드웨어 / 임베디드
(c) 수학 / 이론물리 / 기초과학
(d) 생명과학 / 바이오 / 의료
(e) 화학 / 신소재 / 에너지
(f) 사회 / 정책 / 인문 융합
(g) 아직 잘 모르겠어요 → 전체 도메인 한눈에 펼쳐보기 (모든 L2 태그 표시)
```

**Level 2 예시 (a) 소프트웨어/AI/데이터 선택 시**

```
(a-1) 머신러닝 / 딥러닝 / AI
(a-2) 시스템 프로그래밍 / 인프라 / 보안
(a-3) 데이터 분석 / 통계 / BI
(a-4) 소프트웨어 공학 / HCI / UX
(a-5) 이론 컴퓨터과학 / 알고리즘
```

**Level 3 예시 (a-1) 머신러닝/AI 선택 시**

```
#컴퓨터비전  #자연어처리  #강화학습  #AI이론/해석  #AI응용/제품  #생성형AI
```

---

**검증된 UX 패턴 제안**

| 패턴 | 적합 단계 | 근거 / 검증 사례 |
|------|---------|----------------|
| **Bubble/Chip UI** — 크고 작은 원형 버블, 탭하면 선택 | L1, L3 태그 | Spotify 장르 선택, Pinterest 관심사 온보딩. 탐색 마인드셋 유도, 선택 부담 ↓ |
| **Card Grid UI** — 아이콘 + 짧은 제목 카드를 그리드 배치 | L1, L2 | Duolingo, Typeform 온보딩. 각 옵션이 시각적으로 동등한 비중 → 앵커링 편향 ↓ |
| **최대 N개 제한 선택** — "최대 2개 선택" 강제 | L1(최대 2개), L2(최대 3개) | 강제 우선순위화 → 진짜 관심사 변별력 ↑. Choice paralysis 방지 |
| **Breadcrumb 진행 표시** — 현재 단계를 상단에 항상 노출 | 전 단계 | 사용자가 흐름 전체에서 자신의 위치를 인식 → 불안감 ↓, 완료율 ↑ |
| **"전체 보기" escape hatch** — 모르겠으면 모든 L2 태그 펼쳐보기 | L1 | 모르는 사람을 위한 열린 경로. 억지 선택 방지 |
| **즉각적 시각 피드백** — 선택 즉시 카드 색상·테두리 변경 | 전 단계 | Micro-interaction. 선택 확신감 ↑, 게임화 효과 |
| **역방향 탐색 (Back 항상 노출)** — 이전 단계로 자유롭게 복귀 | 전 단계 | 불안 없이 탐색 가능 → 완료율 ↑. "되돌릴 수 없다"는 압박 제거 |

**설계 원칙 요약:**
1. L1 화면은 스크롤 없이 한 화면에 모두 표시
2. 각 선택지에 아이콘 또는 색상 코드 부여 (텍스트만 있으면 인식 속도 저하)
3. "아직 모르겠어요" 옵션 항상 제공 — 막힘 없이 다음 단계 진행 가능
4. 선택 완료 즉시 다음 화면 자동 전환 (CTA 버튼 최소화)
5. 전체 소요 시간 목표: **1-2분 이내**

**FDV 연동:**
- L1/L2 선택 결과 → FDV의 RIASEC 차원 초기값으로 활용 (예: 소프트웨어/AI 선택 → RIASEC-I 초기 boost)
- L3 태그 → `happiness_anchors` 후보 및 이후 인터뷰 맥락 설정에 활용
- 이후 인터뷰 응답으로 초기값을 보정 (베이지안 업데이트)

---

#### 핵심 질문: "무엇을 할 때 행복을 느끼나요?"

이 질문이 인터뷰의 중심축이다. 하지만 직접 던지면 인지 부하가 크고, 많은 사람들이 즉각적인 답을 모른다. 아래는 이 질문을 부담 없이 전달하기 위한 UX 전략이다.

**왜 어려운 질문인가:**
- "행복"이라는 개념 자체가 추상적
- 막연한 감각을 언어화하는 과정이 낯설다
- "정답이 있을 것 같은" 압박감

**UX 해결 전략: 3단계 점진적 구체화 (Laddering)**

유저를 추상적 질문으로 바로 데려가지 않고, 구체적 기억 → 패턴 발견 → 언어화 순서로 유도한다.

```
[Step 1] 기억 소환 (Memory Anchoring) — 복수 선택 허용
"최근 몇 달 안에, 하다 보니 시간이 훌쩍 지나 있었던 순간이 있었나요?
 해당하는 것을 모두 골라보세요."

  (a) 코드를 짜거나 수식·알고리즘을 직접 풀어낼 때     ← RIASEC-I + R
  (b) 실험하거나 도구·장치를 손으로 다룰 때            ← RIASEC-R
  (c) 개념·데이터·논문을 파고들며 분석하고 이해할 때    ← RIASEC-I
  (d) 아이디어를 새로운 형태로 만들거나 표현할 때       ← RIASEC-A
  (e) 누군가를 가르치거나 함께 문제를 풀어나갈 때       ← RIASEC-S
  (f) 팀을 이끌거나 프로젝트를 기획하고 실행할 때       ← RIASEC-E
  (g) 복잡한 정보를 정리하고 체계적으로 구조화할 때     ← RIASEC-C
  (h) 직접 입력하기: _______________

→ 복수 선택 → FDV의 RIASEC 차원에 가중치 누적
→ "잘 모르겠어요" 선택 가능, 다음 질문으로 넘어감

[Step 2] 패턴 발견 (Why 질문) — 복수 선택 허용
"그 순간, 어떤 느낌이 들었나요?
 가장 가까운 것을 모두 골라보세요."

  (a) 내가 잘하고 있거나 점점 나아지고 있다는 느낌     ← SDT-Competence / Maslow-Esteem
  (b) 스스로 결정하고 내 방식대로 나아간다는 느낌       ← SDT-Autonomy / CA-Autonomy
  (c) 어려운 것을 정복하거나 한계를 넘어서는 느낌       ← Maslow-Self-actualization / CA-Challenge
  (d) 누군가와 진짜 연결되거나 함께라는 느낌            ← SDT-Relatedness / Maslow-Belonging
  (e) 내가 세상에 의미 있는 영향을 주고 있다는 느낌     ← CA-Social / Ikigai-Mission
  (f) 새로운 무언가를 만들어낸다는 느낌                 ← RIASEC-A / CA-Entrepreneurial
  (g) 직접 입력하기: _______________

→ 복수 선택 → FDV의 Maslow·SDT·Career Anchors 차원에 가중치 누적
→ (a)~(f) 6개 선택지는 4개 프레임워크 21차원의 MECE 커버 (상호 배타적·전체 포괄)

[Step 3] 언어화 (오픈 질문, 선택)
"위 대화를 통해 당신이 행복한 순간에 대해 한 문장으로 적어볼 수 있다면?"
→ 텍스트 입력창 (선택, skip 가능)
→ 이 응답이 FDV의 "happiness_anchors" 필드에 저장됨
```

#### 행복 질문 개인화 설계 (v5 개편)

**핵심 변경사항**: 행복 질문은 인터뷰의 **마지막 질문(Q10)** 으로 이동. 이전 9문항의 응답을 통해 누적된 세션 FDV를 분석하여, 지배적 차원에 맞는 맞춤 질문을 동적으로 생성한다.

**개인화 로직:**
1. Q1~Q9 응답 완료 → 세션 FDV 실시간 업데이트 (Bayesian)
2. FDV의 6개 핵심 차원 중 최대값 추출: `challenge / social / technical / autonomy / relatedness / self_actualization`
3. 지배적 차원에 매핑된 질문 텍스트 + 선택지 반환
4. 프론트엔드에서 "이전 답변을 바탕으로 만들어진 질문"임을 시각적으로 명시

**원칙:**
- **선택지 내용(framing)은 개인화** — 지배적 FDV 차원 맥락에 맞는 구체적 상황으로 표현
- **FDV 차원 매핑(slot)은 고정** — 어떤 유형의 유저에게도 의미 있는 정보를 수집

**슬롯 기반 커버리지 보장 구조**

각 선택지는 미리 정의된 "커버리지 슬롯"에 대응한다. LLM은 슬롯의 FDV 매핑을 바꾸지 않고, 도메인 맥락에 맞는 구체적 문장만 생성한다.

| 슬롯 | 커버하는 FDV 차원 | 필수 여부 |
|------|----------------|---------|
| Slot A | RIASEC-I + SDT-Autonomy | ✅ 필수 |
| Slot B | RIASEC-S + SDT-Relatedness + Maslow-Belonging | ✅ 필수 |
| Slot C | CA-Pure Challenge + Maslow-Self-actualization | ✅ 필수 |
| Slot D | CA-Social + Ikigai-Mission | ✅ 필수 |
| Slot E | CA-Autonomy + SDT-Autonomy | ✅ 필수 |
| Slot F | RIASEC-E + Maslow-Esteem + CA-Entrepreneurial | 🔲 L3 창업/비즈니스 태그 선택 시 추가 표시 |
| 기타 직접입력 | 미커버 차원 포착 | ✅ 항상 제공 |

**도메인별 구체화 예시**

같은 슬롯 구조에서, 도메인이 다르면 문장만 달라진다:

```
[소프트웨어/AI 도메인 유저]
(a) 모델 구조를 직접 설계하고 성능이 올라가는 순간을 볼 때       [Slot A]
(b) 팀원과 함께 디버깅하며 "아, 이거다!" 하는 순간              [Slot B]
(c) 아무도 못 풀어낸 문제의 해결 방향을 처음 잡아낼 때           [Slot C]
(d) 내가 만든 모델이 실제로 사람들에게 쓰이는 장면을 상상할 때    [Slot D]
(e) 혼자 자유롭게 실험하고 탐구하는 시간이 주어질 때              [Slot E]
(f) 직접 입력하기: _______________

[생명과학/바이오 도메인 유저]
(a) 실험 설계부터 결과 분석까지 혼자 완성해낼 때                 [Slot A]
(b) 연구팀과 함께 데이터 해석하며 인사이트가 나올 때             [Slot B]
(c) 아무도 관찰 못 한 생물학적 현상을 처음 포착할 때             [Slot C]
(d) 내 연구 결과가 질병 치료나 신약 개발로 이어질 가능성을 볼 때  [Slot D]
(e) 가설을 자유롭게 세우고 검증하는 탐구 자체를 즐길 때           [Slot E]
(f) 직접 입력하기: _______________
```

**구현 방식: LLM 기반 동적 생성 + 템플릿 fallback**

```
1. 입력: 유저의 선택 도메인 (L1+L2) + 부분 FDV
2. 시스템 프롬프트에 Slot 매핑 테이블 명시 (슬롯 구조는 변경 불가 제약)
3. LLM이 각 슬롯에 맞는 도메인-맥락 문장 생성
4. 자동 검증:
   - 필수 슬롯(A~E)이 모두 채워졌는가?
   - 특정 FDV 차원이 복수 슬롯에 중복 매핑되지 않았는가?
5. Fallback: 생성 실패 시 미리 준비된 도메인별 정적 템플릿 사용
6. 도메인 선택이 없는 경우(모르겠어요 선택) → 기존 범용 3단계 Laddering 그대로 사용
```

**커버리지 자동 검증 (MECE 체크)**

```python
SLOT_FDV_COVERAGE = {
    "A": ["RIASEC_I", "SDT_Autonomy"],
    "B": ["RIASEC_S", "SDT_Relatedness", "Maslow_Belonging"],
    "C": ["CA_Pure_Challenge", "Maslow_Self_Actualization"],
    "D": ["CA_Social", "Ikigai_Mission"],
    "E": ["CA_Autonomy"],
}

def validate_coverage(generated_options: list[dict]) -> bool:
    covered_dims = set()
    for opt in generated_options:
        covered_dims.update(opt["fdv_dims"])
    return all(
        dim in covered_dims
        for slot_dims in SLOT_FDV_COVERAGE.values()
        for dim in slot_dims
    )
```

---

**선택지 설계 원칙 — MECE 검증**

| 커버 대상 | Step 1 (활동 유형) | Step 2 (느낌/욕망) |
|----------|-------------------|------------------|
| RIASEC-R | (a) 코딩·수식, (b) 실험·도구 | — |
| RIASEC-I | (a) 코딩·수식, (c) 분석·이해 | — |
| RIASEC-A | (d) 창작·표현 | (f) 새로운 것 창조 |
| RIASEC-S | (e) 가르치기·협업 | (d) 관계 연결 |
| RIASEC-E | (f) 기획·리드 | (e) 사회적 영향 |
| RIASEC-C | (g) 정리·체계화 | — |
| SDT-Autonomy | — | (b) 자기 결정 |
| SDT-Competence | — | (a) 성장·역량 |
| SDT-Relatedness | — | (d) 관계 연결 |
| Maslow-Self-actualization | — | (c) 한계 돌파 |
| Maslow-Belonging | — | (d) 관계 연결 |
| CA-Challenge | — | (c) 한계 돌파 |
| CA-Entrepreneurial | — | (f) 새로운 것 창조 |
| CA-Social | — | (e) 사회적 영향 |

> 복수 선택 허용 + "직접 입력하기" 옵션으로 위 표에 없는 경우까지 포착.

**UI 설계 고려사항:**

| 고민 | 방향 |
|------|------|
| 질문이 너무 진지하게 느껴질 수 있다 | 따뜻하고 캐주얼한 톤앤매너 유지, 의료/심리검사 분위기 지양 |
| 답을 모르면 막힐 수 있다 | "잘 모르겠어요" 선택지 항상 제공, 건너뛸 수 있음 명시 |
| 첫 질문의 진입장벽 | Step 1은 가장 쉬운 질문부터 → 관성(momentum) 형성 |
| 몰입 유도 | 질문 1개씩 풀스크린 제시 (설문지 전체가 한눈에 보이면 압도됨) |
| 이미 답이 명확한 유저 | 초반에 "바로 입력할게요" 옵션으로 Phase 1 전체를 자유 서술로 대체 가능 |

---

**LLM 프롬프트 설계 원칙**:
- 시스템 프롬프트에 선택된 프레임워크(Maslow + 보조 축)를 인코딩
- 각 선택지는 내부적으로 특정 FDV 차원 가중치와 매핑
- 유저 응답 누적에 따라 FDV 신뢰도가 올라가는 베이지안 업데이트 구조
- "기타" 응답은 LLM이 자연어 분석 후 가장 가까운 차원으로 매핑 + 새 키워드로 추가

**기술 스펙**:
- 모델: 오픈소스 LLM 자체 서빙 (§6 참조) — per-call API 비용 없음, 서버 비용으로 전환
- 대화 히스토리: 세션 내 유지, 사용자 프로파일에 요약본 저장
- FDV 갱신: 각 답변마다 백그라운드 업데이트 (유저에게는 부드럽게 진행 중으로 표시)
- 최대 질문 수: 10-15문항 (5분 내외 완료 목표 — OQ-7 확정)

### Phase 2: FDV 확인 및 보정 — ✅ 확정 핵심 기능

유저가 분해 결과를 직접 확인하고 수정할 수 있는 투명성 레이어. **Explainability의 첫 번째 관문.**

**프레임워크별 시각화**:
- Maslow: 4단계 막대 차트 (높이 = 점수)
- RIASEC: Holland 육각형 레이더 차트
- SDT: 3축 막대 차트 (자율성·유능감·관계성)
- Career Anchors: 8항목 수평 바 차트 (상위 3개 강조)
- Ikigai 검증: 4원소 원 다이어그램, 교집합 크기로 균형 시각화

**유저 수정 기능**:
- 각 차원 점수를 슬라이더로 직접 조정
- 특정 키워드 태그 추가/삭제
- "이 부분은 잘 모르겠어요" 표시 → 해당 차원의 가중치를 낮춤
- 수정 후 즉시 Phase 3 결과 preview 업데이트

### Phase 2.5: 진로 방향 유형 (Career Direction Types) — OQ-6

> "아키타입(Archetype)"이라는 표현 대신, 더 직관적인 **"진로 방향 유형"**을 사용한다.

#### 개념 설명

유저의 FDV(21차원 욕망 벡터)를 과목·연구실에 직접 매칭하기 전에, **먼저 어떤 방향의 진로가 맞는지** 중간 레이블을 생성한다. 이것이 "진로 방향 유형"이다.

쉽게 말하면: 유저의 욕망 프로파일이 → "이 사람은 기초 연구자 성향이네" 또는 "기술 창업 성향이네"라고 먼저 분류되고 → 그 방향에 맞는 과목·연구실이 우선적으로 추천된다.

각 진로 방향 유형은 **FDV 프로파일**로 사전 정의된다 (어떤 차원이 높을 때 해당 유형으로 분류되는지). 유저 FDV와 각 유형의 FDV 프로파일 간 코사인 유사도로 상위 2-3개 방향을 도출한다.

#### 목록 (2026 시장 검증 기반, 12개)

현 시대에서 STEM/이공계 배경 인재들이 가장 많이, 또 의미 있게 진입하고 있는 경로를 기반으로 설계한다. **실제 커리어 시장 데이터와 채용 트렌드**를 FDV 프로파일 정의의 기준으로 삼는다. 진로 방향 추천은 FDV 기반이므로 학과 소속에 종속되지 않는다 — 단, 학과 소속은 UCP(현재 역량)의 참고 신호로 활용될 수 있다.

| # | 진로 방향 유형 | 핵심 경로 예시 | 주요 FDV 차원 | 시장 검증도 |
|---|--------------|-------------|-------------|-----------|
| 1 | **기초 이론 연구자** | 교수, 국책연구소 선임, 해외 PostDoc | RIASEC-I↑, Maslow-Self↑, CA-Challenge↑ | ★★★★☆ 좁은 문이지만 만족도 최상위 |
| 2 | **산업 R&D 연구자** | 삼성/LG/SK AI Lab, 글로벌 빅테크 Research Scientist | RIASEC-I↑, CA-Technical↑, SDT-Competence↑ | ★★★★★ AI 붐으로 채용 폭증 |
| 3 | **AI/ML 엔지니어** | AI 스타트업, 빅테크 ML팀, MLOps·Fine-tuning | RIASEC-I+C↑, CA-Technical↑, SDT-Competence↑ | ★★★★★ 2024-26 최고 수요 직군 |
| 4 | **반도체/하드웨어 엔지니어** | 삼성·SK하이닉스 반도체, AI 칩 설계, 임베디드 시스템 | RIASEC-R+I↑, CA-Technical↑, Maslow-Safety↑ | ★★★★★ AI 칩 시대로 수요 최고조 |
| 5 | **시스템/백엔드 SW 엔지니어** | 플랫폼 회사, 클라우드 인프라, 분산 시스템, 보안 | RIASEC-I+C↑, CA-Technical↑, SDT-Competence↑ | ★★★★★ 상시 수요·안정적 |
| 6 | **기술 창업가 (Deep Tech)** | AI·바이오·반도체 기반 스타트업 직접 창업 | RIASEC-E↑, CA-Entrepreneurial↑, Maslow-Esteem↑ | ★★★★☆ 고위험·고보상, POSTECH 동문 네트워크 강점 |
| 7 | **기술 PM / 프로덕트 리더** | 테크 기업 PM, 스타트업 초기 멤버, 사업기획 | RIASEC-E+I↑, CA-Managerial↑, Maslow-Esteem↑ | ★★★★☆ 기술 이해 있는 PM 수요 성장 중 |
| 8 | **데이터 과학자 / 퀀트** | 금융 Quant, 경영 분석, 컨설팅 데이터 팀 | RIASEC-I+C↑, Maslow-Safety+Esteem↑, CA-Technical↑ | ★★★★☆ 안정적·고연봉, 전통적 STEM 경로 |
| 9 | **바이오/헬스케어 테크 연구자** | 신약 개발, 의료 AI, 디지털 헬스, 바이오인포마틱스 | RIASEC-I+R↑, CA-Social+Technical↑, Ikigai-Mission↑ | ★★★★☆ AI×바이오 융합으로 빠르게 성장 중인 분야 |
| 10 | **사회 기술 혁신가** | GovTech, 기후테크, 사회적 기업, 국제기구 기술직 | CA-Social↑, Ikigai-Mission↑, SDT-Relatedness↑ | ★★★☆☆ 의미 높음·경제적 보상 낮음 |
| 11 | **기술 교육자 / 지식 확산형** | 교수, 기술 유튜버·콘텐츠 크리에이터, 부트캠프 강사 | RIASEC-S+I↑, CA-Social↑, Maslow-Esteem↑ | ★★★★☆ AI 시대 새롭게 부상 (Andrej Karpathy 유형) |
| 12 | **융합·다학제 탐구자** | 컴퓨테이셔널 바이오, AI+X, 기후 모델링, 복수전공 | RIASEC 넓게 분산↑, CA-Autonomy↑, SDT-Autonomy↑ | ★★★☆☆ 장기 가치 높음·단기 취업 경로 불명확 |

**각 유형의 FDV 프로파일 정의 원칙**

유저 FDV와 각 유형의 FDV 프로파일 간 코사인 유사도로 상위 2-3개 방향을 도출한다. 유형 분류는 FDV 단독이 아니라 **FDV + UCP leverage readiness** 조합으로 수행한다:

```
type_score(유형 k) = 0.75 × cosine_sim(FDV, FDV_profile_k)
                  + 0.25 × cosine_sim(UCP_vec, required_skill_profile_k)
```

UCP가 낮아도 FDV가 강하게 일치하면 해당 유형을 추천하되, 보고서에 "역량 개발 로드맵 필요" 안내를 병행한다.

> 이 목록은 출발점이다. 데이터가 쌓이면 실제 유저 FDV를 클러스터링하여 자연스럽게 보완한다.

---

### 벡터 공간 전체 구조 — 5가지 벡터, 3가지 목적

Phase 3로 진입하기 전, 시스템에서 사용하는 벡터가 무엇인지, 어떻게 만들어지고 어떻게 쓰이는지 전체 구조를 먼저 파악한다.

#### 5가지 벡터 한눈에 보기

| 벡터 | 풀네임 | 차원 | 누가 갖는가 | 어떻게 만드는가 | 언제 만드는가 | 역할 |
|------|--------|------|-----------|--------------|------------|------|
| **FDV** | Fundamental Desire Vector | 21 | 유저 | 인터뷰 응답 베이지안 업데이트 | 인터뷰 완료 후 (유저별) | "무엇을 원하는가" — 욕망 프로파일 |
| **UCP** | User Capability Profile | ~30 | 유저 | L2 도메인 선택 + 경험 가중치 규칙 | Phase 0 완료 후 (유저별) | "무엇을 가졌는가" — 역량 프로파일 |
| **FW_Vec** | Framework Vector | 21 | 자원 | SBERT + 앵커문장 코사인 유사도 | DB 구축 시 1회 (자원별) | "이 자원이 어떤 욕망을 충족하는가" |
| **Skill_Vec** | Skill Requirement Vector | ~30 | 자원 | LLM 일회성 도메인 라벨링 | DB 구축 시 1회 (자원별) | "이 자원이 어떤 역량을 필요로 하는가" |
| **Dense_Vec** | Dense Semantic Vector | 768 | 자원 | SBERT 텍스트 전체 임베딩 | DB 구축 시 1회 (자원별) | 앵커가 포착 못 하는 시맨틱 뉘앙스 보완 |

> **매칭 페어링 원칙**: FDV ↔ FW_Vec (동일한 21차원 공간), UCP ↔ Skill_Vec (동일한 ~30차원 공간). 매칭은 항상 같은 차원의 유저 벡터 ↔ 자원 벡터 사이에서만 이루어진다. 두 공간은 서로 섞이지 않는다.

---

#### 각 벡터 상세 설명

**① FDV — Fundamental Desire Vector (21차원, 유저)**

인터뷰 응답으로 구성되는 유저의 욕망 프로파일이다. 4개 심리학 프레임워크의 전체 차원(Maslow 4 + RIASEC 6 + SDT 3 + Career Anchors 8)으로 이루어진다. 각 차원의 수치는 0-1 범위이며, 인터뷰 응답이 쌓일수록 베이지안 방식으로 업데이트된다. 시스템 전체에서 추천의 핵심 입력으로 사용된다.

```
FDV 예시 (일부)
  RIASEC-I (탐구형)     : 0.88   ← "분석·이해할 때 시간이 갔다" 응답으로 높아짐
  SDT-Autonomy (자율성) : 0.90   ← "스스로 결정하고 싶다"는 응답으로 높아짐
  CA-Pure_Challenge     : 0.88   ← "어려운 문제 정복" 응답으로 높아짐
  Maslow-Safety (안전)  : 0.20   ← 해당 응답 없음 → 낮게 유지
```

---

**② UCP — User Capability Profile (~30차원, 유저)**

Phase 0에서 수집한 구조적 정보를 벡터화한 역량 프로파일이다. FDV가 "원하는 것"이라면, UCP는 "지금 가진 것"이다. 차원은 Phase 0 L2 도메인 목록과 1:1로 매핑된다. SBERT를 사용하지 않고 규칙 기반으로 계산하므로 투명하고 일관성이 보장된다. 역량이 변하면(경험 추가 등) 재계산하여 갱신 가능하다.

```
UCP 예시
  ML_AI (머신러닝/AI)  : 0.75   ← 자신있는 도메인 선택(+0.5) + 학부 연구 참여(+0.25)
  Theory_CS (이론 CS)  : 0.75   ← 동일
  Systems_Infra        : 0.00   ← 선택하지 않음
  Bio_Health           : 0.00   ← 선택하지 않음
```

---

**③ FW_Vec — Framework Vector (21차원, 자원)**

자원(과목·연구실·연구 주제)이 FDV의 21개 욕망 차원 각각과 얼마나 잘 맞는지를 나타내는 점수 벡터다. "Framework"는 Maslow·RIASEC·SDT·Career Anchors 4개 심리학 프레임워크를 가리킨다. 자원 텍스트와 각 차원의 앵커 문장 사이의 SBERT 코사인 유사도로 계산한다.

FDV와 동일한 21차원 공간에 놓이기 때문에 `cos(FDV, FW_Vec)`으로 유저의 욕망과 자원의 특성이 얼마나 정렬되는지 바로 계산할 수 있다. 이것이 매칭 점수의 핵심 항(α = 0.60)이다.

```
FW_Vec 예시 (기계학습 과목 CSED321)
  RIASEC-I (탐구형)     : 0.91   ← 강의계획서가 "분석·탐구" 앵커와 강하게 일치
  SDT-Autonomy (자율성) : 0.55   ← 과제 자율도 관련 텍스트가 부분 일치
  RIASEC-S (사회형)     : 0.15   ← 협업 관련 텍스트 없음 → 낮게 계산
  Maslow-Safety (안전)  : 0.10   ← 안정성 관련 내용 없음
```

---

**④ Skill_Vec — Skill Requirement Vector (~30차원, 자원)**

UCP와 동일한 L2 도메인 분류 체계를 사용하여, 자원이 각 도메인 역량을 얼마나 필요로 하는지를 나타내는 벡터다. LLM이 자원 텍스트를 읽고 도메인별 필요 수준을 0-1로 라벨링하여 생성한다. DB 구축 시 단 한 번만 계산하고 캐시해두기 때문에 쿼리 비용이 없다.

`cos(UCP, Skill_Vec)`으로 "유저가 보유한 역량"과 "자원이 요구하는 역량" 사이의 leverage 가능성을 계산한다.

```
Skill_Vec 예시 (기계학습 과목 CSED321)
  ML_AI (머신러닝/AI)  : 0.80   ← 수강에 ML 기초 역량 필요
  Math_Theory (수학)   : 0.70   ← 확률론·선형대수 필요
  Theory_CS (이론 CS)  : 0.50   ← 알고리즘 배경 유용
  Bio_Health           : 0.00   ← 관련 없음
```

---

**⑤ Dense_Vec — Dense Semantic Vector (768차원, 자원)**

자원 텍스트 전체를 SBERT로 임베딩한 768차원 벡터다. 앵커 문장 방식(FW_Vec)으로는 포착하기 어려운 미묘한 시맨틱 뉘앙스를 보완하는 역할을 한다. FDV 요약 텍스트를 동일한 SBERT 모델로 임베딩한 FDV_dense와 비교한다.

매칭 가중치가 γ = 0.20으로 가장 낮은 이유는, 이 벡터 자체가 해석 불가능하기 때문이다(어느 차원이 무슨 의미인지 알 수 없음). 보고서에서 근거로 제시할 수 없으므로, 순위 보완 역할에 한정한다.

```
Dense_Vec
  [ 0.12, -0.34, 0.56, 0.03, -0.18, ... ]  ← 768개 숫자, 각 숫자의 의미 불명
  → Explainability에 직접 사용 불가
  → FW_Vec / Skill_Vec이 놓친 관련성을 보완하는 용도로만 사용
```

---

#### 전체 흐름 다이어그램

```
  유저 SIDE (온라인, 유저마다 생성)        자원 DB SIDE (오프라인, DB 구축 시 1회)
  ─────────────────────────────────        ────────────────────────────────────────

  [Phase 0]          [Phase 1]             자원 텍스트
  L2 도메인 선택      인터뷰 응답            (과목/연구실/연구주제 설명)
  + 경험 유형 선택    (객관식+자유서술)             │
        │                  │               ┌────────┼────────────────────┐
        ▼                  ▼               │        │                    │
  ┌──────────┐      ┌────────────┐         ▼        ▼                    ▼
  │ UCP 계산  │      │ FDV 계산   │   [SBERT+앵커] [LLM 라벨링]   [SBERT 임베딩]
  │ 규칙 기반 │      │ 베이지안   │         │        │                    │
  └──────────┘      └────────────┘         ▼        ▼                    ▼
        │                  │          FW_Vec     Skill_Vec          Dense_Vec
  UCP (~30차원)       FDV (21차원)    (21차원)    (~30차원)           (768차원)
        │                  │               │        │                    │
        │                  │               └────────┴────────────────────┘
        │                  │                        Vector DB에 저장
        │                  │
        └──────────────────┴──────────────────────────────────────────────────┐
                                      매칭 공식                               │
                                                                              │
         α × cos( FDV[21],   FW_Vec[21]   )  ← 욕망 정렬           ◄────────┘
       + β × cos( UCP[30],   Skill_Vec[30])  ← 역량 leverage
       + γ × cos( FDV[21]→dense, Dense_Vec[768])  ← 시맨틱 보완
                                      │
                                      ▼
                                 Total Score
                              + 차원별 분해 근거
                              → Explainability 보고서
```

> FDV는 Dense_Vec과 비교할 때 768차원 SBERT 공간으로 변환 후 비교한다. 이를 "FDV_dense"라 표기한다. FDV 요약 텍스트를 SBERT로 임베딩하여 생성한다.

---

#### Vector DB 저장 구조 (Qdrant — named vectors)

각 자원 하나가 하나의 Point로 저장되며, 3개의 named vector를 함께 갖는다.

```
Collection: "courses"  (과목 491개)
┌─────────────────────────────────────────────────────┐
│  Point: "CSED321"                                   │
│  metadata: { type: "course", name: "기계학습", ... } │
│  vectors:  {                                        │
│    "fw":    [ 0.91, 0.45, 0.23, ... ]  ← 21차원    │
│    "skill": [ 0.80, 0.00, 0.70, ... ]  ← ~30차원   │
│    "dense": [ 0.12, -0.34, 0.56, ... ] ← 768차원   │
│  }                                                  │
└─────────────────────────────────────────────────────┘
  × 491과목 (curriculum) / × N개 연구실 (labs)

Collection: "labs"  (연구실)
  → 동일 구조
```

쿼리 시에는 유저의 FDV, UCP를 가져와 각각 "fw", "skill" 벡터와 비교하고, 두 점수와 Dense 점수를 α·β·γ로 가중 합산하여 순위를 매긴다.

---

### Phase 3: 커스텀 프레임워크 벡터 공간에서의 매칭

이 단계가 기술적 핵심이다. 위 5가지 벡터를 사용해 유저와 자원 사이의 최적 매칭을 도출한다.

#### 자원 임베딩 기술 기반: Custom Tag Score Vector

**1단계: 임베딩 모델 선택**

SBERT(Sentence-BERT) 계열 모델이 기반이다. 문장 단위 의미를 고정 크기 Dense 벡터로 변환한다.

```python
# 권장 모델 (언어별)
영어 데이터: "sentence-transformers/all-mpnet-base-v2"  (768차원, 고성능)
한글 데이터: "jhgan/ko-sroberta-multitask"              (768차원, 한국어 최적화)
다국어:      "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

# 포스텍 curriculum DB는 현재 영어 — 영어 모델 우선 적용
# 추후 한글 연구실 데이터 추가 시 다국어 모델 또는 ko 모델 병행
```

**2단계: 앵커 문장 임베딩**

각 차원마다 사전 정의된 앵커 문장을 SBERT로 변환한다.

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("sentence-transformers/all-mpnet-base-v2")

anchor_sentences = {
    "RIASEC_I": ["This work requires independent analysis and theoretical reasoning.",
                 "The task involves exploring abstract ideas and solving intellectual problems.",
                 "Success depends on curiosity-driven investigation and logical deduction."],
    "SDT_Autonomy": ["Researchers define their own problems and make independent decisions.",
                     "The work allows self-directed exploration without external constraints.",
                     "You have freedom to choose your methods and set your own direction."],
    # ... 21개 차원 × 3-5개 앵커
}
anchor_embeddings = {dim: model.encode(sentences)
                     for dim, sentences in anchor_sentences.items()}
```

**3단계: 자원 텍스트 → 21차원 프레임워크 벡터**

```python
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

def embed_resource(text: str, anchor_embeddings: dict, model) -> np.ndarray:
    """텍스트 → 21차원 프레임워크 벡터"""
    text_emb = model.encode([text])  # (1, 768)
    framework_vector = []
    for dim, anchors in anchor_embeddings.items():
        # 앵커 3-5개와의 유사도 계산 후 max 또는 mean 집계
        sims = cosine_similarity(text_emb, anchors)[0]
        framework_vector.append(float(np.mean(sims)))  # 또는 np.max(sims)
    return np.array(framework_vector)  # (21,)
```

**4단계: 총 매칭 점수 (UCP leverage 포함)**

```python
def match_score(
    fdv: np.ndarray,          # 21차원 욕망 벡터
    resource_fw_vec: np.ndarray,  # 자원의 21차원 프레임워크 벡터
    ucp_vec: np.ndarray,      # UCP 역량 벡터 (도메인 선택 → 원-핫 인코딩)
    resource_skill_vec: np.ndarray,  # 자원의 요구 역량 벡터 (자원 DB에 사전 정의)
    fdv_dense: np.ndarray,    # FDV 기반 Dense 임베딩
    resource_dense: np.ndarray,   # 자원 텍스트 Dense 임베딩
    alpha=0.60, beta=0.20, gamma=0.20,
) -> dict:
    fw_score       = cosine_similarity([fdv], [resource_fw_vec])[0][0]
    leverage_score = cosine_similarity([ucp_vec], [resource_skill_vec])[0][0]
    dense_score    = cosine_similarity([fdv_dense], [resource_dense])[0][0]
    total = alpha * fw_score + beta * leverage_score + gamma * dense_score
    return {
        "total": total,
        "desire_match": fw_score,      # 보고서에서 "욕망 정렬도"로 표시
        "leverage": leverage_score,    # 보고서에서 "현재 역량 활용도"로 표시
        "semantic": dense_score,
    }
```

| 항 | 가중치 | 의미 |
|----|--------|------|
| `α` (FDV-프레임워크) | 0.60 | 욕망 정렬이 추천의 핵심 축 |
| `β` (UCP-역량 leverage) | 0.20 | 현재 자원 활용 가능성 반영 |
| `γ` (Dense 시맨틱) | 0.20 | 앵커가 포착 못 하는 뉘앙스 보완 |

α·β·γ는 A/B 테스트 대상이다. 욕망이 역량보다 우선해야 한다는 철학 전제 위에서, β를 높이면 현실적 leverage가 강조되고 낮추면 순수 욕망 지향 추천이 된다.

---

#### 앵커 문장 Robustness 설계 방법론

앵커 문장 품질이 21차원 전체의 신뢰도를 결정한다. 아래 4단계 설계 프로세스를 따른다.

**Step 1: 차원별 다중 앵커 작성 (Multi-Anchor)**

단일 문장은 표현 방식에 따라 임베딩이 크게 달라진다. 차원당 3-5개 앵커를 작성하고 집계한다.

| 집계 방식 | 특성 | 권장 상황 |
|----------|------|---------|
| `mean` | 평균 — 안정적, 극단값 완화 | 기본값 |
| `max` | 최대 유사도 — 부분 매칭에 너그러움 | 광범위한 차원 (RIASEC-I 등) |
| `soft-max weighted mean` | 높은 유사도에 가중치 집중 | 정밀한 구분이 필요한 차원 |

**Step 2: 차원 간 독립성 검증 (Cross-Dimension Orthogonality)**

각 차원의 앵커 임베딩이 실제로 서로 다른 의미를 담는지 확인한다.

```python
# 모든 차원의 대표 앵커 임베딩으로 유사도 행렬 계산
anchor_matrix = np.array([np.mean(embs, axis=0) for embs in anchor_embeddings.values()])
sim_matrix = cosine_similarity(anchor_matrix)

# 진단 기준
# 대각선(자기 유사도) = 1.0  → 정상
# 비대각선 평균 < 0.4        → 차원 간 구분 양호
# 비대각선 값 > 0.7 인 쌍   → 해당 두 차원 앵커 재작성 필요
```

인접한 개념쌍 (SDT-Autonomy ↔ CA-Autonomy, RIASEC-I ↔ CA-Challenge 등)은 의도적으로 겹치는 부분이 있으므로, 각 앵커가 "핵심 차이"를 명시적으로 포함하도록 설계해야 한다.

**Step 3: 구성 타당도 검증 (Construct Validation)**

각 차원의 앵커가 실제로 그 심리학적 구인(construct)을 반영하는지 검증한다.

```
방법: 알려진 고득점/저득점 사례로 앵커 감도 테스트

예시 (RIASEC-I 앵커 검증):
  expected HIGH: "Advanced Algorithms", "Quantum Computing Theory", "Mathematical Logic"
  expected LOW:  "Engineering Internship", "Team Leadership", "Sports Science"

anchor_score(expected_HIGH) ≥ 0.65
anchor_score(expected_LOW)  ≤ 0.35
→ 위 조건 미충족 시 앵커 문장 재작성
```

**Step 4: 대안 접근 — NLI 기반 스코어링**

SBERT cosine 대신 **Zero-shot NLI(Natural Language Inference)** 모델을 사용하면 paraphrase 변형에 더 robust한 점수를 얻을 수 있다.

```python
from transformers import pipeline
classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")

# 각 자원 텍스트에 대해 각 차원을 hypothesis로 테스트
result = classifier(
    "This course covers algorithms and computational theory.",
    candidate_labels=["requires investigative thinking",
                      "requires social interaction",
                      "requires creative expression"],
)
# → "requires investigative thinking": 0.87 (entailment probability)
```

NLI 방식은 더 정확하지만 inference 비용이 높다. **권장 전략**: 앵커 임베딩 방식으로 먼저 필터링 (상위 20개) → NLI로 최종 순위 재정렬.

---

#### 매칭 대상 DB

| 데이터 | 경로 | 상태 |
|--------|------|------|
| 포스텍 강의계획서 (491과목) | `data/processed/postech/curriculum/postech_curriculum_data.jsonl` | ✅ 수집 완료 |
| 연구실 소개 데이터 | `data/processed/postech/labs/` | ⏳ 크롤링 예정 |
| 연구 주제 후보 목록 | `data/processed/postech/research_topics/` | ⏳ 수집 예정 |
| 진로 방향 유형 (10-15개) | 별도 정의 파일 | ⏳ 팀 작업 예정 — OQ-6 |
| 임베딩 캐시 | `data/embeddings/postech/` | ⏳ DB 구축 시 생성 |

### Phase 4: Explainability 보고서 생성 — 1차 목표

LLM이 매칭 결과 + 차원별 점수를 종합하여 **상세 보고서**를 생성한다. "왜 이 추천이 나왔는가"를 유저가 납득할 수 있도록 만드는 것이 최우선 목표.

**보고서 설계 원칙**

모든 수치는 유저의 **실제 답변**으로 역추적 가능해야 한다. 차원 점수가 어떤 응답 때문에 높아졌는지, 추천이 어떤 근거로 나왔는지 유저가 직접 확인하고 반박할 수 있어야 한다. 이것이 "블랙박스가 아닌 추천"의 실질 요건이다.

---

**보고서 구조 (목표 출력 형태)**:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
섹션 1. 나의 욕망 프로파일 — 답변 근거 포함
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[핵심 동기 프로파일 (상위 4개 차원)]

탐구형 (RIASEC-I)    0.88  ████████░░
자율성 (SDT)         0.90  █████████░
자아실현 (Maslow)    0.80  ████████░░
순수한 도전 (CA)     0.88  ████████░░

[차원 점수 산출 근거 — 답변 역추적]

  RIASEC-I (탐구형): 0.88
  ├─ Q1 도메인 선택: "머신러닝/AI" 선택                         → +0.30
  ├─ Q2 기억소환: "(c) 개념·데이터·논문을 파고들며 분석할 때" 선택  → +0.35
  └─ Q3 느낌 질문: "(c) 어려운 것을 정복하거나 한계를 넘어서는 느낌"  → +0.23

  SDT-Autonomy (자율성): 0.90
  ├─ Q3 느낌 질문: "(b) 스스로 결정하고 내 방식대로 나아간다는 느낌"  → +0.40
  └─ Q5 행복 질문: "(e) 혼자 자유롭게 실험하고 탐구하는 시간"        → +0.50

  Maslow-Self-actualization (자아실현): 0.80
  ├─ Q3 느낌 질문: "(c) 한계를 넘어서는 느낌"                       → +0.30
  └─ Q5 행복 질문: "(a) 모델 구조를 직접 설계하고 성능이 올라갈 때"   → +0.50

  CA-Pure Challenge (순수한 도전): 0.88
  ├─ Q2 기억소환: "(c) 분석·이해" + Q3 "(c) 한계 정복" 복합 신호      → +0.55
  └─ Q5 행복 질문: "(a) 아무도 못 풀어낸 문제의 방향을 잡아낼 때"     → +0.33

[행복한 순간] "알고리즘 최적화할 때, 혼자 집중해서 구현할 때"
  → Q6 자유 서술 응답에서 직접 추출

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
섹션 2. 나의 역량 현황 (UCP)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

학년: 2학년
자신있는 도메인: 머신러닝/AI, 수학/이론과학
경험 유형: 수업 프로젝트, 개인 사이드 프로젝트
전반적 leverage 준비도: 0.72 / 1.00

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
섹션 3. 진로 방향 유형 분석
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[유형별 정렬 점수 (FDV 정렬 × 0.75 + UCP leverage × 0.25)]

  산업 R&D 연구자        0.87  ████████▓░  욕망 0.91 / leverage 0.72
  기초 이론 연구자       0.84  ████████░░  욕망 0.88 / leverage 0.68
  AI/ML 엔지니어         0.81  ████████░░  욕망 0.82 / leverage 0.78
  융합·다학제 탐구자     0.63  ██████░░░░  욕망 0.70 / leverage 0.35
  기술 창업가            0.57  █████▓░░░░  욕망 0.55 / leverage 0.62

[해석]
"산업 R&D 연구자"가 욕망·역량 모두에서 가장 높게 정렬됩니다.
"기초 이론 연구자"는 욕망 정렬이 강하지만 현재 연구 경험(leverage 0.68)이
상대적으로 낮아, 석박사 준비 과정에서 역량 보완이 필요합니다.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
섹션 4. 추천 연구실 — 답변 연결 근거 포함
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1순위: 기계학습 및 데이터마이닝 연구실
  종합 점수: 0.89  (욕망 정렬 0.91 × 0.60 + leverage 0.78 × 0.20 + 시맨틱 0.85 × 0.20)

  [강점 매칭 — 유저 답변 직접 연결]
  ✅ RIASEC-I (탐구형) 0.88 ↔ 연구실 0.91
     근거: Q2 "(c) 분석·이해할 때 시간이 훌쩍 지나 있었다"는 답변.
     연구실: "논문 재현 및 이론 기반 실험 설계 중심, 독립 탐구 비중 70%"
  ✅ SDT-Autonomy (자율성) 0.90 ↔ 연구실 0.84
     근거: Q3 "(b) 스스로 결정하고 내 방식대로" + Q5 "(e) 혼자 탐구하는 시간"
     연구실: "학생 주도 연구 주제 설정 비율 80% 이상"
  ✅ CA-Pure Challenge (도전) 0.88 ↔ 연구실 0.85
     근거: Q2+Q3 복합 신호. 연구실: "미해결 문제 중심 연구 문화"

  [주의 차원]
  ⚠️ SDT-Relatedness (관계성) 0.35 ↔ 연구실 0.30
     독립 연구 비중이 높아 팀 협업 기회 적음. 단, Q3 "(d) 관계 연결 느낌"을
     선택하지 않았으므로 현재 욕망과는 일치하는 상태.
     → 장기적 관계성 욕구 보완을 위해 학회·스터디 활동 병행 권장.

  [역량 leverage 분석]
  현재 준비도: 78% (ML/AI 도메인 자신감 + 개인 프로젝트 경험)
  진입 권장 과목: CSED321(기계학습), MATH301(확률론) [우선]
               CSED538(딥러닝), CSED423(알고리즘) [심화]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
섹션 5. Ikigai 균형 검증 + Gap Analysis
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Passion(0.88) / Profession(0.75) / Mission(0.60) / Vocation(0.40)

Gap Analysis 결과 — 현재 추천군에서 미충족 욕망 차원:
  ⚠️ Ikigai-Vocation 0.40: 경제적 가치 차원이 상대적으로 낮음
     → 보완 제안: 기술 이전·특허 기회가 있는 연구실 선택,
       또는 기술 창업 동아리 병행 (Vocation 차원 보완)
  ⚠️ SDT-Relatedness 0.35: 관계성 욕구 잠재적 미충족
     → 보완 제안: 학회 참석, 협업 스터디, 오픈소스 컨트리뷰션

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
섹션 6. 반사실 설명 (What-if)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"만약 관계성(SDT-Relatedness)이 0.35 → 0.70으로 높아진다면?"
  → 현재 1순위 연구실 대신 '인공지능 응용 연구실(협업 프로젝트 60%)'이
    0.86점으로 1순위로 올라섭니다.

"만약 안정성(Maslow-Safety)이 현재보다 높다면?"
  → 진로 방향 유형 상위권에 '반도체/하드웨어 엔지니어'가 진입합니다.
```

---

**답변 역추적 아키텍처 (Answer Traceability)**

각 FDV 차원 점수는 인터뷰 응답마다 베이지안 업데이트로 누적된다. 보고서 생성 시 LLM은 이 업데이트 로그를 입력받아 **각 점수에 기여한 응답 TOP 2-3개**를 자연어로 서술한다.

```python
# FDV 업데이트 로그 구조 (Phase 1에서 응답마다 기록)
update_log = {
    "RIASEC_I": [
        {"question_id": "Q1_domain", "answer": "ML/AI 선택",     "delta": +0.30},
        {"question_id": "Q2_memory", "answer": "(c) 분석·이해", "delta": +0.35},
        {"question_id": "Q3_feeling", "answer": "(c) 한계 정복", "delta": +0.23},
    ],
    "SDT_Autonomy": [
        {"question_id": "Q3_feeling", "answer": "(b) 스스로 결정", "delta": +0.40},
        {"question_id": "Q5_happiness", "answer": "(e) 혼자 탐구", "delta": +0.50},
    ],
    # ... 21개 차원 전체
}
```

LLM 보고서 생성 프롬프트는 이 로그를 받아 각 차원 설명에 인용문 형태로 삽입한다. 유저는 "내가 실제로 한 말"이 어떻게 수치로 바뀌었는지 확인할 수 있다.

---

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

## 7. 결정 필요 사항 (Open Questions)

| # | 질문 | 상태 | 결정 내용 / 남은 옵션 |
|---|------|------|----------------------|
| **OQ-1** | Fundamental 요소의 taxonomy | ✅ 확정 | Maslow + RIASEC + SDT + Career Anchors 전체 앙상블. Ikigai는 검증 레이어. 가중치 조합을 A/B 테스트로 최적화 |
| **OQ-2** | 욕망 분해 UX 형태 | ✅ 확정 | 객관식 + 필수 "기타 직접입력" 옵션. 핵심 질문은 3단계 점진적 구체화 방식 |
| **OQ-3** | FDV 투명성 + Explainability | ✅ 확정 | 투명성 레이어 + 상세 보고서 형태가 1차 목표. 차원별 매칭 근거 + Gap Analysis 포함 |
| **OQ-4** | 전체 파이프라인 구조 | ✅ 확정 | 인터뷰 → FDV → 커스텀 21차원 벡터 공간 매칭 → 자원 DB(과목·연구실·연구 주제) → 보고서 |
| **OQ-5** | LLM 모델 선택 | ✅ 확정 | **개발 단계**: Groq 무료 API (llama-3.3-70b-versatile) + LiteLLM 추상화. **프로덕션**: OpenRouter 또는 자체 서빙(vLLM)으로 전환. `LLM_PROVIDER` 환경변수 하나로 교체 — 코드 수정 불필요. 템플릿 fallback으로 LLM 장애 시에도 서비스 유지 |
| **OQ-6** | 진로 방향 유형 정의 주체 | ✅ 부분 확정 | 10개 초안 확보. 팀 자체 정의 후 진로 전문가·선배 검증으로 보완. 이후 클러스터링으로 데이터 기반 보완 |
| **OQ-7** | 인터뷰 시간 제한 | ✅ 확정 | 5분 내외, 10-15문항으로 유연하게 운영 |
| **OQ-8** | 관심 도메인 트리 확정 | ⏳ 미확정 | L1 6개 초안 확보. L2 세부 영역 목록 및 L3 태그셋은 팀 작업 필요. 학과 구조가 아닌 지식 도메인 분류 체계로 구체화 (학과 비종속 원칙) |
| **OQ-9** | 행복 질문 슬롯 템플릿 작성 주체 | ⏳ 미확정 | LLM 동적 생성 방식 채택 시 슬롯별 프롬프트 설계 필요. 도메인별 정적 fallback 템플릿도 사전 작성 권장 |
| **OQ-10** | UCP 역량 벡터 인코딩 방식 | ✅ 확정 | Phase 0 L2 도메인 트리를 그대로 차원으로 사용 (~30차원). 규칙 기반 점수화 (도메인 선택 0.5 + 경험 유형 가산). SBERT 불필요. 자원 Skill_Vec은 LLM 일회성 라벨링 후 캐시 |
| **OQ-11** | 매칭 가중치 (α·β·γ) 초기값 검증 | ⏳ 미확정 | α=0.60·β=0.20·γ=0.20 초기값. Phase D 클로즈베타 데이터로 A/B 테스트 필요. β 조정이 "현실적 추천 vs 욕망 지향 추천"의 핵심 파라미터 |

---

## 7. 개발 로드맵

### Phase A: 욕망 분해 엔진 프로토타입 (1-2개월)
- [ ] 관심 도메인 트리 확정 (L1 6개 → L2 세부 영역 → L3 태그셋, 학과 비종속 지식 도메인 분류 체계)
- [ ] 도메인 선택 UI 컴포넌트 설계 (Bubble/Card Grid + Breadcrumb + escape hatch)
- [ ] UCP 수집 3문항 설계 + 역량 벡터 인코딩 방식 확정 (OQ-10)
- [ ] 행복 질문 슬롯 정의 및 도메인별 fallback 템플릿 작성 (Slot A~F)
- [ ] LLM 기반 슬롯 채우기 프롬프트 설계 + 커버리지 자동 검증 로직 구현
- [ ] 답변 역추적 로그 스키마 설계 (update_log, delta 기록 구조)
- [ ] 4개 프레임워크 앙상블 FDV 스키마 확정 (21차원)
- [ ] 앵커 문장 다중 작성 (차원별 3-5개) + Cross-dimension 유사도 검증
- [ ] 앵커 문장 구성 타당도 테스트 (known-high/low 사례로 감도 검증)
- [ ] "행복 질문" 3단계 Laddering 인터뷰 흐름 설계 (RIASEC 전 유형 커버 선택지)
- [ ] 객관식 복수 선택 + "기타 입력" 방식 LLM 프롬프트 설계
- [ ] 캐릭터 기반 인터뷰 UI 개발 항목 추가 (캐릭터 설계는 별도 진행)
- [ ] FDV 계산 로직 구현 (베이지안 업데이트 방식)
- [ ] 소규모 사용자 테스트 (5-10명) → FDV 정확도 + 인터뷰 완료율 피드백
- [ ] 프레임워크 가중치 A/B 테스트 설계 (조합별 효용 비교)

### Phase B: 자원 DB 구축 + 커스텀 임베딩 (1-2개월)
- [ ] 자원 DB에 "요구 역량 벡터(resource_skill_vec)" 필드 추가 (UCP leverage 계산용)
- [ ] 12개 진로 방향 유형별 FDV 프로파일 + 요구 역량 프로파일 수치화
- [ ] POSTECH 연구실 데이터 크롤링 (`data/raw/postech/labs/`)
- [ ] 과목 데이터 SBERT 임베딩 — `postech_curriculum_data.jsonl` 활용
- [ ] Custom Tag Scorer 구현 (앵커 임베딩 → 21차원 프레임워크 벡터, multi-anchor mean)
- [ ] 임베딩 캐시 저장 (`data/embeddings/postech/`)
- [ ] Vector DB 구축 (Qdrant 또는 Chroma)
- [ ] NLI 기반 재정렬 파이프라인 프로토타입 (상위 20개 → 재순위)
- [ ] 진로 방향 유형 10개 초안 FDV 프로파일 수치화 및 벡터화
- [ ] FDV 시각화 컴포넌트 (프레임워크별 차트, 슬라이더)

### Phase C: 매칭 엔진 + Explainability 보고서 (1-2개월)
- [ ] 3항 매칭 공식 구현 (FDV·UCP·Dense, α/β/γ 파라미터화)
- [ ] FDV ↔ 자원 DB 코사인 유사도 파이프라인 연결
- [ ] Gap Analysis 모듈 구현
- [ ] 답변 역추적 로그 → LLM 인용문 생성 파이프라인 구현
- [ ] 반사실 설명(What-if) 생성 모듈 구현
- [ ] LLM 보고서 생성 프롬프트 설계 (6섹션 구조, 프롬프트 캐싱 활용)
- [ ] Ikigai 검증 레이어 구현

### Phase D: MVP 통합 및 사용자 테스트 (1개월)
- [ ] 전체 파이프라인 E2E 통합 테스트
- [ ] 교내 클로즈베타 (50-100명)
- [ ] 추천 품질 지표 수집 및 반영

### Phase E: Dashboard 고도화 (지속)
- [ ] Dynamic Dashboard UI 구현
- [ ] 관심사 변화 추적 및 자동 업데이트
- [ ] 커리큘럼 로드맵 시각화
- [ ] UCP 수동 수정 UI 구현 (학년·자신있는 도메인·경험 유형 재설정) — UCP 편집 자체는 무료
- [ ] UCP 변경 후 보고서 재생성은 과금 기능으로 구현 — 결제 완료 시에만 재계산 트리거, "이전 추천과 달라진 점" diff 함께 제공
- [ ] UCP 이력(버전) 저장 — 역량 성장 추이를 타임라인으로 시각화

---

## 8. 성공 지표 (KPIs)

| 지표 | 측정 방법 | 목표값 |
|------|---------|-------|
| 욕망 분해 정확도 | 유저 "이게 맞다" 확인율 | ≥ 75% |
| 추천 만족도 | 5점 척도 설문 | ≥ 4.0 |
| 5분 이내 완료율 | 세션 소요 시간 | ≥ 70% |
| 재방문율 | 30일 내 재접속 | ≥ 40% |
| LLM 서버 비용 (사용자당) | 월 서버비 / 월 활성 유저 수 | ≤ $0.10 |

---

## 9. 차별화 포인트 요약

기존 UGRP 계획서 대비 추가되는 핵심 차별화:

| 기존 | 신규 (본 계획) |
|------|--------------|
| 관심사 키워드 직접 입력 | 4개 심리학 프레임워크 앙상블 기반 욕망 분해 인터뷰 |
| Dense 벡터 유사도만으로 추천 | 21차원 해석 가능한 커스텀 프레임워크 벡터 + SBERT 혼합 |
| 추천 근거가 기술적 유사도 | 프레임워크 차원별 매칭 점수 + 심리학적 근거 |
| 블랙박스 추천 | 4레벨 Explainability (FDV 투명성 + 매칭 근거 + 답변 역추적 보고서 + 역량 leverage) |
| 정보 큐레이션 서비스 | 자기 이해 → 진로 설계의 성장형 서비스 |
| Gap 없음 | Gap Analysis + 반사실 설명(What-if)으로 유저가 능동적으로 추천 검토 가능 |
| 욕망만 고려 | FDV(욕망) + UCP(역량) 이중 레이어로 "지금 당장 leverage 가능한 진로"와 "준비 필요한 진로" 구분 |

---

*이 문서는 살아있는 계획서입니다. OQ-1~7 전체 확정 완료. 이후 변경 사항은 해당 섹션을 직접 업데이트하세요.*
