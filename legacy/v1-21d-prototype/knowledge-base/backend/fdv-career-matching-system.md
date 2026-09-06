# FDV(욕망 벡터) 기반 진로 매칭 시스템 설계

**도메인**: backend
**작성일**: 2026-05-04 10:12
**최근 수정**: 2026-05-04 10:12
**버전**: v1

---

## 문제 상황

진로 추천 시스템을 만들 때 "사용자에게 왜 이 진로가 맞는가"를 수치로 설명해야 했다. 단순한 키워드 매칭은 이유를 설명하기 어렵고, 설문 점수를 직접 비교하면 척도가 달라 비교 자체가 불가능하다는 문제가 있었다. 심리학 이론(Maslow, RIASEC, SDT, Career Anchors)을 조합해 하나의 통합 벡터로 표현하는 방식을 설계했다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| FDV (Fundamental Desire Vector) | 21차원 실수 벡터. Maslow 4차원 + RIASEC 6차원 + SDT 3차원 + Career Anchors 8차원으로 구성. 사용자의 욕구 프로파일을 하나의 벡터로 표현한다. |
| 코사인 유사도 매칭 | 사용자 FDV와 각 과목/연구실의 FDV 프로파일 사이의 코사인 유사도를 계산해 순위를 매긴다. 벡터 크기가 아닌 방향만 비교하므로 척도 차이를 자동으로 보정한다. |
| L2 도메인 분류체계 | 28개 지식 서브도메인(ml_ai, systems, pure_math 등)을 6개 L1 카테고리 아래 계층적으로 구성. 학과 경계 없이 내용 기반으로 분류한다. |
| L2→FDV 매핑 | 각 L2 도메인에 사전 보정된 FDV 프로파일을 부여(L2_FDV dict). 과목이 여러 도메인에 속하면 해당 FDV들의 평균으로 과목의 FDV를 산출한다. |
| Ikigai 검증 | 욕구(FDV), 재능(선택 도메인), 사회적 필요(시장성), 보상 가능성 4개 축으로 진로 방향의 균형을 평가해 보완이 필요한 부분을 피드백한다. |

---

## 핵심 용어

- **FDV (Fundamental Desire Vector)**: 사람의 욕구와 성향을 21개 숫자로 표현한 벡터. 심리학 이론 4가지(Maslow, RIASEC, SDT, Career Anchors)를 합쳐서 만든다.
- **코사인 유사도**: 두 벡터가 같은 방향을 가리키는 정도를 0~1로 나타낸 수치. 1에 가까울수록 성향이 비슷하다.
- **RIASEC**: Holland의 직업 흥미 모델: 현실형(R), 탐구형(I), 예술형(A), 사회형(S), 진취형(E), 관습형(C).
- **L2 도메인**: 과목이나 연구실의 내용을 학과 구분 없이 28개 지식 영역으로 분류한 태그 시스템. 예: ml_ai, pure_math, biomedical.

---

## 상세 설명

FDV 시스템의 핵심 아이디어는 심리학의 여러 욕구 이론을 하나의 공통 벡터 공간으로 통합하는 것이다. Maslow의 욕구 5단계(자아실현/존중/소속/안전), Holland의 RIASEC 직업 흥미 유형, Deci&Ryan의 자기결정이론(자율성/유능감/관계성), Schein의 Career Anchors(기술전문성/도전/자율/사회기여 등)를 각각 정규화(0~1)해 이어붙이면 21차원 벡터가 된다.

매칭 알고리즘은 numpy의 코사인 유사도를 사용한다. `score = dot(u, r) / (norm(u) * norm(r))`. 결과를 0~100% 퍼센트로 변환해 사용자에게 표시한다. 코사인 유사도를 쓰는 이유는, 어떤 사람이 모든 욕구 항목에 높은 점수를 줬다고 해서 매칭률이 높아지면 안 되기 때문이다. 방향(성향의 패턴)이 비슷한지를 보는 것이 핵심이다.

데이터 파이프라인은 `scripts/enrich_postech_data.py`가 담당한다. 원시 과목 데이터(이름, 설명)에서 키워드 기반 텍스트 분류(KEYWORD_L2)로 L2 도메인을 태그하고, L2_FDV에서 해당 도메인 프로파일을 가져와 평균내어 각 과목의 FDV를 생성한다. 완성된 데이터는 JSONL 형식으로 저장된다.

---

## 코드 예제

```python
# FDV 모델 정의 (fdv_model.py)
from pydantic import BaseModel

class FDV(BaseModel):
    maslow: dict[str, float]       # self_actualization, esteem, belonging, safety
    riasec: dict[str, float]       # R, I, A, S, E, C
    sdt: dict[str, float]          # autonomy, competence, relatedness
    career_anchors: dict[str, float]  # technical, challenge, autonomy, social ...

    def to_vector(self) -> list[float]:
        return [
            *self.maslow.values(),
            *self.riasec.values(),
            *self.sdt.values(),
            *self.career_anchors.values(),
        ]

    def to_dict(self) -> dict:
        return self.model_dump()
```

```python
# 코사인 유사도 매칭 (matching.py)
import numpy as np

def _cosine(a: list, b: list) -> float:
    a, b = np.array(a), np.array(b)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom > 0 else 0.0

def match_resources(fdv: FDV, top_k: int = 5) -> list[dict]:
    user_vec = fdv.to_vector()
    results = []
    for r in get_resources():
        r_vec = _fdv_dict_to_vector(r["fdv_profile"])
        score = _cosine(user_vec, r_vec)
        results.append({**r, "score": score, "score_pct": round(score * 100)})
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
```

---

## 실전 팁

- 코사인 유사도는 벡터 크기를 무시하고 방향만 비교하므로, 설문에서 '모든 항목 최고점'을 주는 사람도 부당하게 높은 매칭률을 받지 않는다.
- FDV의 각 차원은 0~1 범위로 정규화해야 한다. 그렇지 않으면 범위가 큰 차원이 코사인 계산을 지배한다.
- L2→FDV 매핑 테이블(L2_FDV)은 직접 도메인 전문가 지식을 반영해 수동으로 보정하는 것이 좋다. LLM에 맡기면 일관성이 떨어진다.
- 키워드 기반 L2 분류의 fallback은 가장 일반적인 도메인(예: theory_cs)으로 설정하되, 너무 많은 과목이 fallback으로 몰리지 않도록 키워드 커버리지를 주기적으로 점검해야 한다.

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-04 10:12 | 초기 작성 |

---

## 다음 단계

L2 도메인 분류의 정확도를 높이기 위해 LLM을 활용한 의미론적 분류(zero-shot classification)를 실험할 수 있다. 또한 사용자 피드백 데이터가 쌓이면 FDV 프로파일의 가중치를 학습 기반으로 보정하는 방향도 검토할 수 있다.
