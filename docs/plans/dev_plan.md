# 3분커리 - 개발 설계 계획서

> 작성일: 2026-05-03  
> 작성자: 최선우 (w/ Claude Code)  
> 상태: Draft v4 — OQ-1~7 전체 확정 완료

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

## 3. 시스템 전체 파이프라인

```
[유저 입력]
  객관식+기타 인터뷰 (10-15문항, 5분 내외) — 관심사, 수강 이력, 행복 기억 포함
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

#### 초안 목록 (POSTECH 이공계 맥락, 10개)

| # | 진로 방향 유형 | 핵심 특징 | 높은 FDV 차원 |
|---|--------------|---------|-------------|
| 1 | **기초 이론 연구형** | 논문·학술 중심, 석박사 진학 | RIASEC-I↑, Maslow-Self-actualization↑, CA-Challenge↑ |
| 2 | **응용 기술 개발형** | 산업 R&D, 국책연구소, 대기업 기술직 | RIASEC-I+R↑, CA-Technical↑, SDT-Competence↑ |
| 3 | **AI·SW 제품 개발형** | 스타트업·대기업 프로덕트 엔지니어 | RIASEC-I+E↑, CA-Technical+Entrepreneurial↑ |
| 4 | **기술 창업형** | 직접 회사 창업, 기술 기반 사업 | RIASEC-E↑, CA-Entrepreneurial↑, Maslow-Esteem↑ |
| 5 | **사회 문제 해결형** | NGO, 공공 기술, 사회 혁신 | CA-Social↑, Ikigai-Mission↑, SDT-Relatedness↑ |
| 6 | **교육·강의·확산형** | 교수, 강사, 기술 교육 | RIASEC-S+I↑, CA-Social↑, SDT-Relatedness↑ |
| 7 | **데이터·분석 전략형** | 데이터 분석가, 컨설팅, 전략기획 | RIASEC-I+C↑, Maslow-Esteem↑, SDT-Competence↑ |
| 8 | **하드웨어·시스템형** | 반도체, 임베디드, 로보틱스 | RIASEC-R+I↑, CA-Technical↑, SDT-Competence↑ |
| 9 | **컨설팅·기획·PM형** | 프로젝트 매니저, 비즈니스 분석 | RIASEC-E+C↑, Maslow-Esteem↑, CA-Managerial↑ |
| 10 | **융합·다학제 탐구형** | 복수전공, 이공+인문 융합 관심 | RIASEC 넓게 분산↑, CA-Autonomy↑, SDT-Autonomy↑ |

> 이 초안은 출발점일 뿐이다. OQ-6의 실질 결정 사항은 **이 목록을 팀 자체적으로 확정할 것인지, 진로 전문가·교수·선배 인터뷰를 거쳐 검증할 것인지**이다. 데이터가 쌓이면 실제 유저 FDV를 클러스터링하여 자연스럽게 목록을 보완할 수 있다.

---

### Phase 3: 커스텀 프레임워크 벡터 공간에서의 매칭

이 단계가 기술적 핵심이다. FDV와 자원(과목·연구실·연구 주제)을 **동일한 21차원 프레임워크 벡터 공간**에 임베딩하고, 벡터 연산으로 최적 매칭을 도출한다.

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

**4단계: 총 매칭 점수**

```python
def match_score(fdv: np.ndarray, resource_fw_vec: np.ndarray,
                fdv_dense: np.ndarray, resource_dense: np.ndarray,
                alpha=0.7, beta=0.3) -> float:
    fw_score    = cosine_similarity([fdv], [resource_fw_vec])[0][0]
    dense_score = cosine_similarity([fdv_dense], [resource_dense])[0][0]
    return alpha * fw_score + beta * dense_score
```

α=0.7, β=0.3을 권장 초기값으로 설정. 프레임워크 점수가 주축이고, SBERT Dense는 앵커가 포착 못 하는 시맨틱 뉘앙스를 보완한다.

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

**보고서 구조 (목표 출력 형태)**:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
나의 본질적 욕망 분석 결과
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[핵심 동기 프로파일]
- 자아실현(Maslow) 0.80  ████████░░
- 자율성(SDT)      0.90  █████████░
- 탐구형(RIASEC-I) 0.88  ████████░░
- 순수한 도전(CA)  0.88  ████████░░

[행복한 순간] "알고리즘 최적화할 때, 혼자 집중해서 구현할 때"

[Ikigai 균형 검증]
Passion(0.88) / Profession(0.75) / Mission(0.60) / Vocation(0.40)
⚠️ Vocation(경제적 가치) 상대적으로 낮음 — 장기 커리어 설계 시 고려 권장

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
추천 연구실
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1순위: 기계학습 및 데이터마이닝 연구실
  매칭 점수: 0.89
  
  [차원별 매칭 근거]
  ✅ RIASEC-I (탐구형)    : 유저 0.88 ↔ 연구실 0.91  — 강한 매칭
  ✅ SDT-Autonomy (자율성): 유저 0.90 ↔ 연구실 0.84  — 강한 매칭
  ✅ CA-Pure Challenge    : 유저 0.88 ↔ 연구실 0.85  — 강한 매칭
  ⚠️ SDT-Relatedness (관계성): 유저 0.35 ↔ 연구실 0.30 — 낮음 (독립 작업 비중 큼)
  
  [한 줄 요약]
  "이론과 실제를 모두 다루며, 자율적으로 깊은 문제를 탐구하는 환경입니다."
  
  [선이수 추천 과목]
  우선: CSED321(기계학습), MATH301(확률론)
  심화: CSED538(딥러닝), CSED423(알고리즘)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
추천 커리어 방향
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1순위: AI/ML 기초 연구자
2순위: 알고리즘 엔지니어
3순위: 기술 창업 (AI 제품)
```

---

## 5. Explainability 설계 원칙

> "설명 가능한 추천이야말로 사용자에게 진정한 효용을 줄 수 있다"

Explainability는 기능이 아니라 **시스템 설계 원칙**이다. 아래 3개 레벨에서 일관되게 확보한다.

### Level 1: 욕망 분해의 투명성 (Phase 2)
유저가 자신의 FDV를 직접 보고 수정할 수 있다. "AI가 나를 이렇게 분석했다"가 블랙박스가 아닌 수정 가능한 데이터로 제시된다.

### Level 2: 매칭 근거의 투명성 (Phase 3)
추천 점수가 21개 프레임워크 차원별로 분해되어 제시된다. 유저는 "왜 이 연구실이 추천됐는가"를 각 심리학적 차원의 점수로 이해할 수 있다.

### Level 3: 결과 보고서의 투명성 (Phase 4)
단순 목록이 아닌 상세 보고서 형태. 강한 매칭 차원(✅)과 약한 매칭 차원(⚠️)을 모두 제시하여, 유저가 추천을 비판적으로 검토할 수 있도록 한다.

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
Frontend (React/Next.js)
  ↕ REST API / WebSocket (스트리밍 인터뷰 진행)
Backend (FastAPI / Python)
  ├── Decomposition Service
  │     └── LLM 서비스 (오픈소스 자체 서빙 — 인터뷰 진행 + FDV 추출)
  │     └── FDV Calculator (21차원 앙상블 벡터 생성)
  ├── Embedding Engine
  │     └── SBERT (시맨틱 Dense 벡터)
  │     └── Custom Tag Scorer (21개 앵커 문장 기반 프레임워크 벡터)
  ├── Matching Engine
  │     └── Vector DB (Qdrant 또는 Chroma) — 자원 DB 저장
  │     └── 코사인 유사도 연산 (프레임워크 벡터 + SBERT 혼합)
  ├── Report Generator
  │     └── LLM 서비스 (차원별 점수 → 자연어 보고서 생성)
  │     └── Ikigai 검증 모듈
  └── User Profile Store
        └── PostgreSQL (유저 데이터, FDV 히스토리, 수정 이력)
        └── Vector DB (유저 FDV 임베딩)
LLM 서버 (별도)
  └── 오픈소스 모델 서빙 (vLLM 또는 Ollama) — §6.1 참조
```

**비용 구조 (오픈소스 LLM 전환 후)**:
- LLM 사용량: per-call API 비용 없음 → GPU 서버 고정 비용으로 전환 (Scalable)
- Phase 3 (매칭): LLM 호출 없음, 벡터 연산만 — 핵심 비용 절감 포인트 유지
- FDV 재사용: 재방문 시 인터뷰 재진행 없으면 LLM 호출 없음
- 사용자 증가 → LLM 서버 수평 확장으로 대응 (API 종속 없음)

---

### 6.1 오픈소스 LLM 선택 가이드

**선택 기준**: 한국어 성능, 추론 품질, 서빙 효율성, 라이선스

| 모델 | 기관 | 한국어 | 강점 | 비고 |
|------|------|-------|------|------|
| **EXAONE 3.5** | LG AI Research | ★★★★★ | 국내 최고 수준 한국어 특화 | 오픈소스, 상업 가능 |
| **Qwen 2.5** | Alibaba | ★★★★☆ | 강력한 다국어, 코드 능력 | Apache 2.0 |
| **Llama 3.3 70B** | Meta | ★★★☆☆ | 범용 고성능 | 영어 중심, 한국어 보통 |
| **Kimi k1.5** | Moonshot AI | ★★★★☆ | 롱 컨텍스트, 다국어 | 접근성 확인 필요 |
| **Gemma 2 9B** | Google | ★★★☆☆ | 경량, 빠른 서빙 | 한국어 제한적 |

**권장 전략**:
- 인터뷰 진행 (Phase 1): **EXAONE 3.5 7.8B** — 한국어 대화 품질이 핵심
- 보고서 생성 (Phase 4): **Qwen 2.5 14B** 또는 **Llama 3.3 70B** — 자연어 생성 품질 우선
- 서빙 프레임워크: **vLLM** (배치 추론, GPU 효율) 또는 **Ollama** (개발 환경)

> 초기 개발 단계에서는 Ollama로 로컬 테스트 → 프로덕션에서 vLLM으로 전환하는 단계적 접근 권장.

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
| **OQ-5** | LLM 모델 선택 | ✅ 확정 | 오픈소스 LLM 자체 서빙 (EXAONE 3.5 / Qwen 2.5 / Llama 3.3). per-call API 비용 제거로 Scalability 확보 |
| **OQ-6** | 진로 방향 유형 정의 주체 | ✅ 부분 확정 | 10개 초안 확보. 팀 자체 정의 후 진로 전문가·선배 검증으로 보완. 이후 클러스터링으로 데이터 기반 보완 |
| **OQ-7** | 인터뷰 시간 제한 | ✅ 확정 | 5분 내외, 10-15문항으로 유연하게 운영 |

---

## 7. 개발 로드맵

### Phase A: 욕망 분해 엔진 프로토타입 (1-2개월)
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
- [ ] POSTECH 연구실 데이터 크롤링 (`data/raw/postech/labs/`)
- [ ] 과목 데이터 SBERT 임베딩 — `postech_curriculum_data.jsonl` 활용
- [ ] Custom Tag Scorer 구현 (앵커 임베딩 → 21차원 프레임워크 벡터, multi-anchor mean)
- [ ] 임베딩 캐시 저장 (`data/embeddings/postech/`)
- [ ] Vector DB 구축 (Qdrant 또는 Chroma)
- [ ] NLI 기반 재정렬 파이프라인 프로토타입 (상위 20개 → 재순위)
- [ ] 진로 방향 유형 10개 초안 FDV 프로파일 수치화 및 벡터화
- [ ] FDV 시각화 컴포넌트 (프레임워크별 차트, 슬라이더)

### Phase C: 매칭 엔진 + Explainability 보고서 (1-2개월)
- [ ] FDV ↔ 자원 DB 코사인 유사도 파이프라인 연결
- [ ] Gap Analysis 모듈 구현
- [ ] LLM 보고서 생성 프롬프트 설계 (차원별 점수 → 자연어, 프롬프트 캐싱 활용)
- [ ] Ikigai 검증 레이어 구현

### Phase D: MVP 통합 및 사용자 테스트 (1개월)
- [ ] 전체 파이프라인 E2E 통합 테스트
- [ ] 교내 클로즈베타 (50-100명)
- [ ] 추천 품질 지표 수집 및 반영

### Phase E: Dashboard 고도화 (지속)
- [ ] Dynamic Dashboard UI 구현
- [ ] 관심사 변화 추적 및 자동 업데이트
- [ ] 커리큘럼 로드맵 시각화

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
| 블랙박스 추천 | 3레벨 Explainability (FDV 투명성 + 매칭 근거 + 상세 보고서) |
| 정보 큐레이션 서비스 | 자기 이해 → 진로 설계의 성장형 서비스 |
| Gap 없음 | Gap Analysis로 미충족 욕망 탐지 + 보완 제안 |

---

*이 문서는 살아있는 계획서입니다. OQ-1~7 전체 확정 완료. 이후 변경 사항은 해당 섹션을 직접 업데이트하세요.*
