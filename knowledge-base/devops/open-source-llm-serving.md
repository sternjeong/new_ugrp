# 오픈소스 LLM 서빙 전략 (비용 최적화)

## 배경

Gemini 무료 티어 쿼타 고갈 + 프로젝트 규모 증가로 인해 API 비용 부담 발생.  
오픈소스 LLM + 무료 클라우드 API를 조합해 비용을 최소화하는 전략.

환경 조건: GitHub Codespace (CPU-only, RAM 7.8GB, GPU 없음, 항상 온라인)

---

## 중요 개념: "오픈소스 LLM 사용 ≠ 반드시 로컬 CLI"

**오해**: 오픈소스 LLM을 쓰려면 Ollama 같은 CLI 도구로 직접 실행해야 한다.  
**실제**: Groq, Cerebras 같은 서비스는 오픈소스 모델(Llama, Qwen)을 클라우드에서 대신 실행해주는 API 서비스다.

```
Groq API → 내부적으로 Llama 3.3 70B (Meta 오픈소스) 실행
                             ↑
              CLI 없이 API 키만으로 오픈소스 LLM 사용 가능
```

**Codespace(항상 온라인) 환경에서의 판단**:
- Groq API: 빠르고 무료, CLI 불필요 → **채택**
- Ollama 로컬: GPU 없어 느리고, 온라인이므로 장점 없음 → 불필요

---

## 현행 구성 (2026-05-05 기준)

**기본 provider**: `groq/llama-3.3-70b-versatile` (무료, E2E 검증 완료)

---

## 3-Layer 서빙 전략 (참고용)

```
Layer 1: Ollama 로컬 (오프라인 전용)      ← 무료, 느림 (현재 불필요)
Layer 2: Groq / Cerebras API (개발/테스트) ← 무료 티어, 매우 빠름 ← 현재 여기
Layer 3: OpenRouter (프로덕션)             ← 유료, 어떤 모델이든 라우팅
```

`.env`의 `LLM_PROVIDER` 하나만 바꿔 레이어 전환. (→ `backend/llm-provider-abstraction.md` 참조)

---

## Layer 1: Ollama 로컬 CLI 서빙

### 설치

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama serve > /tmp/ollama.log 2>&1 &   # 백그라운드 서버 시작
```

### Codespace RAM 4GB 여유 기준 권장 모델

| 모델 | 크기 | 한국어 | 비고 |
|------|------|--------|------|
| `qwen2.5:3b` | 2.0GB | ★★★★☆ | **로컬 1순위** |
| `qwen2.5:7b-q4_K_M` | 4.7GB | ★★★★★ | RAM 빠듯 |
| `llama3.2:3b` | 2.0GB | ★★★☆☆ | 영어 위주 |
| `deepseek-r1:1.5b` | 1.1GB | ★★★☆☆ | 추론 특화 초경량 |
| `phi4-mini:3.8b` | 2.3GB | ★★★★☆ | 균형형 |

```bash
ollama pull qwen2.5:3b

# 대화형 채팅
ollama run qwen2.5:3b

# 단발 쿼리 (스크립트 자동화)
ollama run qwen2.5:3b "진로 분석 요약: 자아실현 지향, AI/ML 추천"

# REST API (FastAPI 백엔드 연동)
curl http://localhost:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen2.5:3b","messages":[{"role":"user","content":"안녕"}]}'
```

Ollama는 OpenAI 호환 엔드포인트(`/v1/`)를 제공하므로 LiteLLM과 바로 연동됨.

---

## Layer 2: 무료 클라우드 API

### Groq — 최우선 권장

- 가입: [console.groq.com](https://console.groq.com) (카드 불필요)
- 키: `GROQ_API_KEY=gsk_xxxx`

| 모델 | 무료 한도 | 한국어 |
|------|-----------|--------|
| `llama-3.3-70b-versatile` | 1,000 RPD / 6,000 TPM | ★★★★★ |
| `llama-3.1-8b-instant` | 14,400 RPD / 6,000 TPM | ★★★★☆ (빠름) |
| `deepseek-r1-distill-llama-70b` | 1,000 RPD | ★★★★☆ |
| `qwen-qwq-32b` | 500 RPD | ★★★★★ |

### Cerebras — 초고속 무료

- 가입: [cloud.cerebras.ai](https://cloud.cerebras.ai) (카드 불필요)
- Llama 3.3 70B를 2,000+ tokens/sec 처리 (Groq보다 빠름)
- 한도: 30 RPM, 1M tokens/hour
- 키: `CEREBRAS_API_KEY=csk_xxxx`

### OpenRouter — 무료 모델 라우팅

- 가입: [openrouter.ai](https://openrouter.ai)
- `:free` 태그 모델은 무료 (deepseek-r1, llama-3.3-70b 등)
- 키: `OPENROUTER_API_KEY=sk-or-xxxx`

### HuggingFace Serverless Inference

- 키: [hf.co/settings/tokens](https://hf.co/settings/tokens) → `HF_TOKEN=hf_xxxx`
- 소형 모델 무제한, 대형 모델 rate limit
- Qwen, Mistral 최신 모델 바로 사용 가능

### 무료 API 우선순위 요약

```
1. Groq (llama-3.3-70b)   — 품질 최고, 한국어 우수, 넉넉한 한도
2. Cerebras                — 속도 최고
3. OpenRouter (:free 모델) — 모델 다양성
4. HuggingFace             — 최후 fallback
5. Ollama local            — 오프라인/개발
```

---

## 모델별 평가 (이 프로젝트 기준)

| 모델 | 무료 방법 | 한국어 | 적합도 |
|------|-----------|--------|--------|
| **Llama 3.3 70B** | Groq, Cerebras, Ollama | ★★★★★ | ✅ 강력 추천 |
| **Qwen 2.5** | Groq(QwQ-32B), Ollama, HF | ★★★★★ | ✅ 한국어 1위 |
| **DeepSeek R1** | Groq, OpenRouter:free | ★★★★☆ | ✅ 추론형 보고서 |
| **MiniMax (MiMi-v2-pro)** | 제한적 무료 크레딧 | ★★★☆☆ | △ API 불안정 |
| **Kimi (Moonshot)** | 가입 시 크레딧, 이후 유료 | ★★★★☆ | △ 중국 서버 latency |
| **Gemini** | 무료 쿼타 소진 주의 | ★★★★☆ | △ 새 키 발급 필요 |

---

## 권장 운영 구성

```
평소 개발   → Groq (llama-3.3-70b, 무료)
오프라인    → Ollama + qwen2.5:3b (로컬)
프로덕션    → OpenRouter (비용 최소화, provider 자동 폴백)
비상 폴백   → 템플릿 기반 보고서 (항상 동작 보장)
```

---

## 관련 문서

- [LLM Provider 추상화 패턴](../backend/llm-provider-abstraction.md)
- [Gemini API 오류 처리](./gemini-api-google-genai-sdk.md)
