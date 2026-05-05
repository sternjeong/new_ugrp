# LLM Provider 추상화 패턴 (LiteLLM 기반)

## 문제

- LLM API를 단일 provider에 종속시키면 쿼타 고갈 시 전체 기능 마비
- provider 교체 시 코드 전면 수정 필요
- 예외 처리를 provider마다 다르게 해야 함

## 해결: LiteLLM + Provider-Agnostic 구조

LiteLLM은 100+ LLM provider를 동일 인터페이스로 추상화하는 라이브러리.  
`LLM_PROVIDER` 환경변수 하나로 전체 전환.

```bash
pip install litellm
```

---

## 현재 구현 상태 (2026-05-05 기준 실제 작동 확인)

- **기본 provider**: `groq/llama-3.3-70b-versatile`
- **검증**: FastAPI E2E 테스트 통과, 984자 한국어 보고서 생성 확인
- **fallback**: Groq 키 오류 시 템플릿 보고서 자동 반환 (500 없음)
- **언어 순도**: system prompt에 "한국어로만" 명시 → 다국어 모델의 중국어 혼용 방지

---

## 핵심 패턴

### Provider 매핑 테이블

```python
_PROVIDER_MODEL_MAP = {
    "groq":       "groq/llama-3.3-70b-versatile",   # 기본
    "groq_fast":  "groq/llama-3.1-8b-instant",       # 빠른 테스트
    "cerebras":   "cerebras/llama-3.3-70b",           # 초고속
    "ollama":     "ollama/qwen2.5:3b",                # 로컬
    "ollama_7b":  "ollama/qwen2.5:7b-q4_K_M",        # 로컬 고품질
    "openrouter": "openrouter/meta-llama/llama-3.3-70b-instruct:free",
    "gemini":     "gemini/gemini-2.0-flash-lite",     # 레거시
}
```

### 실제 구현 (`backend/app/core/llm.py`)

```python
import os, logging
import litellm
from .fdv_model import FDV

logger = logging.getLogger(__name__)
litellm.drop_params = True       # 미지원 파라미터 자동 무시
litellm.suppress_debug_info = True

def _get_model() -> str:
    provider = os.environ.get("LLM_PROVIDER", "groq")
    return _PROVIDER_MODEL_MAP.get(provider, provider)

def generate_report(fdv: FDV, career_matches, resource_matches, domain_selections) -> str:
    model = _get_model()
    try:
        response = litellm.completion(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=1024,
            temperature=0.7,
        )
        text = response.choices[0].message.content
        if text and text.strip():
            return text.strip()
    except litellm.RateLimitError as e:
        logger.warning("Rate limit on %s: %s", model, e)
    except litellm.AuthenticationError as e:
        logger.error("Auth error on %s: %s", model, e)
    except Exception as e:
        logger.error("LLM call failed (%s): %s", model, e)
    return _template_report(fdv, career_matches, resource_matches)
```

### 한국어 전용 system prompt 작성 요령

다국어 모델(Llama, Qwen 등)은 한국어 입력에도 중국어·일어를 섞어 출력할 수 있음.  
system prompt 마지막에 반드시 아래 구문 추가:

```python
SYSTEM_PROMPT = """...본문...

중요: 반드시 한국어로만 작성하세요. 영어·중국어·일어 등 다른 언어를 절대 섞지 마세요."""
```

### `.env` 전환 예시

```bash
# 개발 (Groq 무료) ← 현재 기본값
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_xxxx

# 빠른 테스트 (8B 소형)
LLM_PROVIDER=groq_fast

# 프로덕션 전환
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-xxxx
```

---

## 필수: 템플릿 폴백 (항상 동작 보장)

모든 LLM 호출이 실패해도 500 에러 없이 구조화된 보고서를 반환.

```python
def _template_report(fdv: FDV, career_matches: list[dict], resource_matches: list[dict]) -> str:
    top = career_matches[0] if career_matches else {}
    dominant = max(
        {
            "자아실현 지향": fdv.maslow["self_actualization"],
            "사회기여 지향": fdv.career_anchors["social"],
            "기술 전문성 지향": fdv.career_anchors["technical"],
            "자율성 지향": fdv.sdt["autonomy"],
        }.items(),
        key=lambda x: x[1],
    )[0]
    # ... 템플릿 구성
    return "\n".join(lines)
```

---

## 500 에러 방지: 라우터 레벨 예외 처리

`report.py`에서 `RuntimeError`만 잡으면 Gemini `ClientError`(429) 등이 500으로 전파됨.

```python
# 잘못된 방식
except RuntimeError as e:
    report_text = f"[LLM 보고서 생성 불가: {e}]"

# 올바른 방식
except Exception as e:
    report_text = f"[LLM 보고서 생성 불가: {type(e).__name__}: {e}]"
```

LiteLLM을 쓰면 라우터가 아닌 `llm.py` 내부에서 모두 처리되므로 라우터는 깔끔해짐.

---

## Gemini SDK 직접 사용 시 모델 폴백 패턴

LiteLLM 없이 google-genai SDK를 직접 쓸 때는 모델 후보를 순서대로 시도.

```python
_MODEL_CANDIDATES = [
    "gemini-2.0-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.5-flash",
]

for model in _MODEL_CANDIDATES:
    try:
        response = client.models.generate_content(model=model, ...)
        if response.text:
            return response.text
    except Exception as e:
        status = getattr(e, "status_code", None) or getattr(e, "code", None)
        if status in (401, 403):  # 인증 오류 → 더 시도해도 의미 없음
            break
        # 429(쿼타), 404(모델 없음) → 다음 모델로

return _template_report(...)  # 전부 실패 시 템플릿
```

사용 가능한 모델 목록 확인:
```python
for m in client.models.list():
    if 'generateContent' in (m.supported_actions or []):
        print(m.name)
```

---

## 관련 문서

- [오픈소스 LLM 서빙 전략](../devops/open-source-llm-serving.md)
- [FastAPI 프로젝트 구조](./fastapi-project-structure-env-management.md)
