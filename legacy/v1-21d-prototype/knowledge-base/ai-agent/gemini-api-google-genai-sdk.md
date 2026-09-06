# Gemini API 통합 — google-genai SDK 사용법

**도메인**: ai-agent
**작성일**: 2026-05-04 10:14
**최근 수정**: 2026-05-04 10:14
**버전**: v1

---

## 문제 상황

프로젝트에서 LLM 리포트 생성을 위해 처음에 google-generativeai 패키지를 사용했으나, "All support for the google.generativeai package has ended"라는 FutureWarning이 발생했다. 구글이 SDK를 google-genai로 완전히 교체했으며, 기존 코드를 새 SDK에 맞게 재작성해야 했다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| google-genai vs google-generativeai | google-generativeai는 더 이상 지원되지 않는 주력 SDK. google-genai가 2024년 이후의 신규 공식 SDK다. `pip install google-genai`로 설치. |
| genai.Client 패턴 | API 키로 `genai.Client(api_key=...)`를 생성한 후, `client.models.generate_content()`로 호출. 전역 클라이언트를 싱글턴으로 유지하면 연결 재사용이 가능하다. |
| GenerateContentConfig | types.GenerateContentConfig으로 시스템 프롬프트, 최대 토큰 수 등을 졌정한다. 이전 SDK의 generation_config 딕셔너리와 다른 API다. |
| gemini-2.0-flash 모델 | 빠르고 비용 효율적인 Gemini 모델. 텍스트 생성 작업(500자 리포트 생성 등)에 충분하다. |

---

## 핵심 용어

- **google-genai**: 2024년 이후 구글의 Gemini API 공식 SDK. 이전 google-generativeai를 대체한다.
- **API 키**: 외부 서비스(여기서는 Gemini)에 내 프로그램임을 신원하고 사용량을 추적하기 위한 비밀 문자열.

---

## 상세 설명

구글 Gemini SDK는 2024년 말에 `google-generativeai`에서 `google-genai`로 완전히 교체되었다. 두 패키지는 import 경로부터 다르다: 구 SDK는 `import google.generativeai as genai`, 신 SDK는 `from google import genai`다.

신 SDK의 핵심 패턴은 클라이언트 객체를 먼저 생성하는 것이다. `client = genai.Client(api_key="...")` 이후 모든 API 호출은 이 클라이언트를 통해 이루어진다. 이는 구 SDK가 `genai.configure(api_key=...)`로 전역 설정하던 방식과 다르다.

응답 생성은 `client.models.generate_content(model="gemini-2.0-flash", contents=prompt, config=types.GenerateContentConfig(...))`. `config`에 `system_instruction`을 문자열로 직접 넣을 수 있다 — 구 SDK에서는 별도의 `SystemInstruction` 타입이 필요했다. 응답은 `response.text`로 접근한다.

클라이언트를 모듈 수준 전역 변수(`_client`)로 캐싱하면 매 요청마다 새 클라이언트를 생성하지 않아도 된다. API 키가 없을 때 `RuntimeError`를 발생시켜 FastAPI에서 사용자에게 명확한 오류 메시지를 보여줄 수 있다.

---

## 코드 예제

```python
# llm.py — gemini-2.0-flash 사용법
import os
from google import genai
from google.genai import types

_client: genai.Client | None = None

SYSTEM_PROMPT = """당신은 3분코리의 AI 진로 분석 전문가입니다..."""

def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set. Please add it to backend/.env")
        _client = genai.Client(api_key=api_key)
    return _client

def generate_report(fdv, career_matches, resource_matches, domain_selections) -> str:
    client = _get_client()
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=1024,
        ),
    )
    return response.text
```

---

## 실전 팁

- requirements.txt에는 `google-genai>=0.8.0` (하이픈 포함). `google-generativeai`가 이미 설치되어 있으면 `pip uninstall google-generativeai`로 제거해야 FutureWarning이 사라진다.
- API 키 눈에 맞게 모델을 선택하라: 짧은 텍스트 출력에는 flash, 라운드트립 대화나 복잡한 추론에는 pro 모델이 적합하다.
- LLM 응답 실패 시 RuntimeError를 잘눵 슬리면 FastAPI가 500 에러를 낸다. report.py에서 try/except로 잘플어 사용자에게 친절한 코리어 메시지를 보여주는 것이 좋다.

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-04 10:14 | 초기 작성 |

---

## 다음 단계

응답 스트리밍(`stream=True`)을 활용하면 긴 리포트를 생성할 때 첫 토큰부터 사용자에게 표시해 체감 속도를 크게 개선할 수 있다.
