# 오픈소스 LLM 서빙/사용 컨텍스트

이 문서는 2026-UGRP 프로젝트에서 보고서 답변 생성을 위해 오픈소스 LLM 모델을 서빙하고 사용하는 방식을 다른 프로젝트로 옮기기 위한 컨텍스트다. 핵심은 직접 모델 서버를 항상 운영하는 것이 아니라, LiteLLM을 얇은 추상화 계층으로 두고 Groq, Cerebras, OpenRouter, Ollama 같은 provider를 환경변수 하나로 교체하는 구조다.

## 현재 프로젝트의 결론

- 백엔드는 FastAPI 기반이며, LLM 호출은 `backend/app/core/llm.py` 한 파일에 모았다.
- 실제 보고서 API는 `backend/app/routers/report.py`에서 매칭 결과를 만든 뒤 `generate_report()`를 호출한다.
- provider 선택은 `LLM_PROVIDER` 환경변수로 한다.
- 기본 provider는 Groq이며, 기본 모델은 `groq/meta-llama/llama-4-scout-17b-16e-instruct`다.
- 오픈소스 LLM을 쓴다는 것은 반드시 로컬 GPU나 Ollama만 뜻하지 않는다. 이 프로젝트에서는 주로 Groq/OpenRouter/Cerebras처럼 오픈소스 모델을 클라우드 API로 실행해주는 서비스를 사용한다.
- 모든 LLM 호출이 실패해도 서비스가 500으로 깨지지 않도록 템플릿 fallback 보고서를 반환한다.

## 사용한 기술 스택

백엔드 의존성은 `backend/requirements.txt` 기준이다.

```txt
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
google-genai>=0.8.0
numpy>=1.26.0
python-dotenv>=1.0.0
pydantic>=2.0.0
litellm>=1.80.0
```

LLM 서빙/호출에서 직접 중요한 것은 `litellm`과 `python-dotenv`다.

- `litellm`: 여러 LLM provider를 OpenAI Chat Completions와 비슷한 단일 인터페이스로 호출한다.
- `python-dotenv`: `backend/.env`에 둔 provider/API 키 설정을 FastAPI 시작 시 로드한다.

`backend/app/main.py`에서는 다음처럼 환경변수를 로드한다.

```python
from dotenv import load_dotenv

load_dotenv()
```

## Provider 선택 전략

이 프로젝트의 기본 전략은 3-layer 구조다.

```txt
Layer 1: Ollama 로컬
  - 네트워크 없이 로컬에서 실행하고 싶을 때
  - Codespace CPU-only 환경에서는 느릴 수 있음

Layer 2: Groq / Cerebras API
  - 개발, 테스트, 일반 보고서 생성
  - 무료 티어가 있고 응답이 매우 빠름
  - 현재 프로젝트의 주 사용 방식

Layer 3: OpenRouter
  - 대용량 context 또는 provider fallback
  - free 모델과 유료 모델을 모두 선택 가능
```

즉, 프로젝트 코드는 직접 GPU 서버에 강하게 묶이지 않는다. 새 프로젝트에서는 `.env`의 `LLM_PROVIDER`만 바꿔 같은 호출 코드를 유지한다.

## 환경변수 설계

`backend/.env.example`에는 다음 형태로 provider와 API 키를 둔다. 실제 키는 절대 문서에 저장하지 말고 `.env`에만 둔다.

```bash
# 사용할 provider:
# groq | groq_reasoning | groq_fast | cerebras | ollama | ollama_7b | openrouter | gemini
LLM_PROVIDER=groq

# Groq
GROQ_API_KEY=gsk_xxxx

# Cerebras
# CEREBRAS_API_KEY=csk_xxxx

# OpenRouter
# OPENROUTER_API_KEY=sk-or-xxxx

# HuggingFace Serverless, 필요 시
# HF_TOKEN=hf_xxxx

# Gemini fallback, 필요 시
GEMINI_API_KEY=your-gemini-api-key-here
```

새 프로젝트로 옮길 때는 최소한 다음 두 줄만 있으면 Groq 기반 보고서 생성이 가능하다.

```bash
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_xxxx
```

## Provider와 모델 매핑

`backend/app/core/llm.py`의 핵심은 provider 이름을 실제 LiteLLM 모델 ID로 매핑하는 테이블이다.

```python
_PROVIDER_MODEL_MAP: dict[str, str] = {
    "groq":           "groq/meta-llama/llama-4-scout-17b-16e-instruct",
    "groq_reasoning": "groq/qwen/qwen3-32b",
    "groq_fast":      "groq/llama-3.1-8b-instant",
    "cerebras":       "cerebras/llama-3.3-70b",
    "ollama":         "ollama/qwen2.5:3b",
    "ollama_7b":      "ollama/qwen2.5:7b-q4_K_M",
    "openrouter":     "openrouter/meta-llama/llama-4-scout:free",
    "gemini":         "gemini/gemini-2.0-flash-lite",
}
```

선택 로직은 단순하다.

```python
def _get_model() -> str:
    provider = os.environ.get("LLM_PROVIDER", "groq")
    return _PROVIDER_MODEL_MAP.get(provider, provider)
```

`_PROVIDER_MODEL_MAP.get(provider, provider)` 형태로 둔 이유는, 매핑 테이블에 없는 LiteLLM 모델 ID를 `.env`에 직접 넣어도 동작하게 하기 위해서다. 예를 들어 새 프로젝트에서 임시로 `LLM_PROVIDER=openrouter/qwen/qwen3-coder:free`처럼 넣어 실험할 수 있다.

## LiteLLM 호출 방식

이 프로젝트에서는 `litellm.completion()` 하나로 모든 provider를 호출한다.

```python
import litellm

litellm.drop_params = True
litellm.suppress_debug_info = True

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
```

`litellm.drop_params = True`를 설정한 이유는 provider마다 지원하지 않는 파라미터가 조금씩 다르기 때문이다. 예를 들어 특정 provider가 일부 옵션을 받지 않더라도 호출 전체가 쉽게 깨지지 않게 한다.

## Prompt 구성

보고서 생성 prompt는 다음 데이터를 한 번에 넣는다.

- 사용자가 선택한 관심 도메인
- FDV 욕망 프로파일
- 진로 방향 매칭 Top 3
- 추천 과목/연구실 Top 5
- 보고서 구성 지시

현재 보고서 구성은 다음 5개 섹션을 요구한다.

```txt
1. 핵심 욕망 프로파일 요약
2. 추천 진로 방향 1위 심층 분석
3. 진로 방향 2·3위 간략 설명
4. 지금 바로 시작할 수 있는 것
5. Ikigai 균형 체크
```

다른 프로젝트로 옮길 때는 이 부분을 도메인에 맞게 바꾸면 된다. 중요한 패턴은 “LLM이 판단해야 할 원자료를 구조화해서 주고, 출력 형식은 명시한다”는 점이다.

## 한국어 출력 안정화

Llama, Qwen 같은 다국어 모델은 한국어 입력을 줘도 영어, 중국어, 일본어가 섞일 수 있다. 이 프로젝트에서는 system prompt 마지막에 강한 언어 제약을 넣었다.

```python
SYSTEM_PROMPT = """당신은 3분커리의 AI 진로 분석 전문가입니다.
...
중요: 반드시 한국어로만 작성하세요. 영어·중국어·일어 등 다른 언어를 절대 섞지 마세요."""
```

새 프로젝트에서도 한국어 사용자용 보고서라면 system prompt에 같은 제약을 유지하는 것이 좋다.

## 실패 처리와 fallback

LLM은 API 키 오류, 무료 티어 rate limit, provider 장애, 모델 ID 변경 등으로 실패할 수 있다. 그래서 `generate_report()` 내부에서 LiteLLM 예외를 잡고, 마지막에는 반드시 템플릿 보고서를 반환한다.

```python
try:
    response = litellm.completion(...)
    text = response.choices[0].message.content
    if text and text.strip():
        return text.strip()
except litellm.RateLimitError as e:
    logger.warning("Rate limit on %s: %s", model, e)
except litellm.AuthenticationError as e:
    logger.error("Auth error on %s (키 확인 필요): %s", model, e)
except litellm.BadRequestError as e:
    logger.error("Bad request to %s: %s", model, e)
except Exception as e:
    logger.error("LLM call failed (%s): %s", model, e)

return _template_report(fdv, career_matches, resource_matches)
```

fallback 템플릿은 LLM 없이도 이미 계산된 FDV와 매칭 결과를 이용해 최소한의 보고서를 만든다. 이 패턴 덕분에 provider가 죽어도 보고서 API 자체는 계속 응답할 수 있다.

## API 라우터 연결

보고서 API 흐름은 `backend/app/routers/report.py`에 있다.

```python
@router.post("/generate")
def generate(req: GenerateReportRequest):
    s = require_session(req.session_id)

    career_matches = match_career_types(s.fdv, top_k=3)
    resource_matches = match_resources(s.fdv, top_k=5)
    ikigai = compute_ikigai_validation(s.fdv)

    if req.use_llm:
        report_text = generate_report(
            fdv=s.fdv,
            career_matches=career_matches,
            resource_matches=resource_matches,
            domain_selections=domain_labels,
        )
    ...
```

새 프로젝트에서는 이 패턴을 그대로 가져가되, `career_matches`, `resource_matches`, `domain_selections` 대신 자기 프로젝트의 분석 결과 객체를 넘기면 된다.

## 실행 방법

현재 프로젝트 기준 백엔드 실행은 다음과 같다.

```bash
cd /workspaces/2026-UGRP
source .venv/bin/activate
uvicorn backend.app.main:app --reload --port 8000
```

헬스체크:

```bash
curl http://localhost:8000/api/health
```

보고서 API는 프론트엔드에서 `/api/report/generate`로 호출한다. 요청 body에는 `session_id`와 선택적으로 `use_llm`이 들어간다.

```json
{
  "session_id": "SESSION_ID",
  "use_llm": true
}
```

## Ollama 로컬 사용 옵션

클라우드 API 없이 로컬 모델을 쓰고 싶다면 Ollama를 붙일 수 있다.

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama serve > /tmp/ollama.log 2>&1 &
ollama pull qwen2.5:3b
```

그 다음 `.env`에서 provider를 바꾼다.

```bash
LLM_PROVIDER=ollama
```

조금 더 큰 로컬 모델을 쓰려면:

```bash
ollama pull qwen2.5:7b-q4_K_M
LLM_PROVIDER=ollama_7b
```

단, GitHub Codespaces처럼 CPU-only, RAM이 작은 환경에서는 로컬 모델이 느릴 수 있다. 이 프로젝트에서는 개발과 보고서 생성에 Groq 같은 클라우드 provider가 더 실용적이었다.

## 다른 프로젝트로 이식하는 순서

1. 백엔드에 `litellm`과 `python-dotenv`를 설치한다.

```bash
pip install litellm python-dotenv
```

2. 앱 시작점에서 `.env`를 로드한다.

```python
from dotenv import load_dotenv
load_dotenv()
```

3. `llm.py` 같은 파일을 만들고 provider 매핑, `_get_model()`, `generate_report()`에 해당하는 함수를 둔다.

4. `.env.example`에 `LLM_PROVIDER`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CEREBRAS_API_KEY` 등을 문서화한다.

5. 실제 `.env`에는 최소 `LLM_PROVIDER=groq`, `GROQ_API_KEY=...`를 넣는다.

6. 라우터나 서비스 레이어에서는 provider별 SDK를 직접 호출하지 말고, `llm.py`의 함수만 호출한다.

7. LLM 호출 실패 시 사용할 fallback 템플릿을 반드시 둔다.

8. 한국어 서비스라면 system prompt에 “반드시 한국어로만 작성” 제약을 둔다.

## 새 프로젝트용 최소 코드 골격

아래 코드는 이 프로젝트의 구조를 일반화한 최소 예시다.

```python
import os
import logging
import litellm

logger = logging.getLogger(__name__)
litellm.drop_params = True
litellm.suppress_debug_info = True

PROVIDER_MODEL_MAP = {
    "groq": "groq/meta-llama/llama-4-scout-17b-16e-instruct",
    "groq_fast": "groq/llama-3.1-8b-instant",
    "cerebras": "cerebras/llama-3.3-70b",
    "openrouter": "openrouter/meta-llama/llama-4-scout:free",
    "ollama": "ollama/qwen2.5:3b",
}

SYSTEM_PROMPT = """당신은 사용자의 입력을 바탕으로 명료한 한국어 보고서를 작성하는 AI입니다.

중요: 반드시 한국어로만 작성하세요. 영어·중국어·일어 등 다른 언어를 절대 섞지 마세요."""


def get_model() -> str:
    provider = os.environ.get("LLM_PROVIDER", "groq")
    return PROVIDER_MODEL_MAP.get(provider, provider)


def build_prompt(data: dict) -> str:
    return f"""다음 데이터를 바탕으로 보고서를 작성하세요.

[입력 데이터]
{data}

[출력 형식]
1. 핵심 요약
2. 근거
3. 추천 행동
"""


def template_fallback(data: dict) -> str:
    return "LLM 호출에 실패했지만, 입력 데이터를 바탕으로 기본 보고서를 생성했습니다."


def generate_report(data: dict) -> str:
    model = get_model()
    prompt = build_prompt(data)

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
    except litellm.BadRequestError as e:
        logger.error("Bad request to %s: %s", model, e)
    except Exception as e:
        logger.error("LLM call failed (%s): %s", model, e)

    return template_fallback(data)
```

## 설계 원칙

- LLM provider 호출은 한 파일에 격리한다.
- 라우터와 비즈니스 로직은 `generate_report()` 같은 내부 함수만 호출한다.
- provider 교체는 코드 수정이 아니라 환경변수 수정으로 끝낸다.
- API 키는 `.env`에만 넣고 Git에는 올리지 않는다.
- LLM 실패는 예외 전파가 아니라 fallback 응답으로 처리한다.
- prompt에는 원자료와 출력 형식을 분리해서 넣는다.
- 한국어 서비스에서는 system prompt로 언어 혼용을 강하게 막는다.

## 이 프로젝트에서 참고할 파일

- `backend/app/core/llm.py`: LiteLLM provider 추상화, prompt 생성, fallback 템플릿
- `backend/app/routers/report.py`: 보고서 API에서 LLM 레이어를 호출하는 방식
- `backend/.env.example`: provider/API 키 환경변수 예시
- `backend/requirements.txt`: 필요한 Python 의존성
- `knowledge-base/devops/open-source-llm-serving.md`: provider 선택 전략과 오픈소스 LLM 사용 전략
- `knowledge-base/backend/llm-provider-abstraction.md`: LiteLLM 기반 추상화 패턴 설명
