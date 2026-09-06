# 오픈소스 LLM 서빙 전략 (2026-05 최신)

> 최종 수정: 2026-05-05

## 핵심 개념 재정리

**오픈소스 LLM 사용 ≠ 반드시 로컬 CLI**  
Groq, Cerebras, OpenRouter 같은 서비스는 오픈소스 모델을 클라우드에서 대신 실행해주는 API 서비스다. API 키만으로 오픈소스 LLM 사용 가능.

**환경 조건**: GitHub Codespace (CPU-only, RAM 7.8GB, GPU 없음, 항상 온라인)

---

## 2026년 주요 오픈소스 모델 현황

### Groq에서 제공하는 주요 모델

| 모델 | context | 무료 TPM | 무료 RPD | 비고 |
|------|---------|---------|---------|------|
| `meta-llama/llama-4-scout-17b-16e-instruct` | 10M | 6,000 | 1,000 | **현재 기본값** |
| `qwen/qwen3-32b` | 131K | 6,000 | 1,000 | 추론 특화 |
| `llama-3.3-70b-versatile` | 128K | 6,000 | 1,000 | 구세대, 안정적 |
| `llama-3.1-8b-instant` | 128K | 6,000 | 14,400 | 자동완성/빠른 응답 |
| `gemma2-9b-it` | 8K | **15,000** | 1,000 | TPM 유일 예외 |

> ⚠️ **Groq 무료 티어 TPM 한계**: 대부분 모델이 6,000 TPM. 84KB 문서(~35K 토큰)는 단일 요청으로도 한도 초과.

### OpenRouter 무료 모델 (대용량 context 대안)

| 모델 ID | 파라미터 | context | 특징 |
|---------|---------|---------|------|
| `qwen/qwen3-235b-a22b:free` | 235B MoE (22B active) | 131K | 추론 최강 |
| `qwen/qwen3-coder-480b-a35b:free` | 480B MoE (35B active) | 262K | 코딩 특화 |
| `meta-llama/llama-4-scout:free` | 17B MoE | 131K | 범용 |

> OpenRouter 무료 티어: TPM 제한 없음, 20 req/min, 200 req/day  
> 가입: [openrouter.ai](https://openrouter.ai) — 카드 없이 무료 키 발급 가능

### HuggingFace 주요 트렌드 (2025~2026)

- **주류**: MoE 구조 + 대형 Context Window + 코딩 강화
- **Qwen 3 시리즈** (Alibaba): HF 트렌드 1위, 235B MoE, 다국어 최강
- **DeepSeek V4 Pro/Flash**: 코딩·추론 최상위, API 가성비 최강
- **GLM 5.1** (Zhipu AI): 200K context, Intelligence Index 1위
- **Kimi K2.6** (Moonshot): 256K context, 코딩 에이전트 특화
- 평균 다운로드 모델 크기: 2023년 827M → 2025년 20.8B (MoE 덕분)

---

## Provider 비교 및 선택 가이드

### 시나리오별 권장 provider

| 시나리오 | Provider | 모델 |
|----------|---------|------|
| 일반 코딩/질의 (< 5K 토큰) | Groq | Llama 4 Scout 17B |
| 대용량 문서 첨부 (> 10K 토큰) | OpenRouter | Qwen3 235B :free |
| 코딩 집중 작업 | OpenRouter | Qwen3 Coder 480B :free |
| 빠른 테스트/자동완성 | Groq | Llama 3.1 8B |
| 초고속 필요 | Cerebras | Llama 3.3 70B (2,000+ t/s) |
| 프로덕션 보고서 생성 | LiteLLM → Groq | Llama 4 Scout (env 교체) |

### API 키 정리

| Provider | 환경변수 | 발급 주소 | 비용 |
|----------|---------|---------|------|
| Groq | `GROQ_API_KEY` | console.groq.com | 무료 |
| OpenRouter | `OPENROUTER_API_KEY` | openrouter.ai/keys | 무료 (free 모델) |
| Cerebras | `CEREBRAS_API_KEY` | cloud.cerebras.ai | 무료 |

---

## Continue IDE에서의 모델 선택 전략

```
Groq 모델 (Llama 4 Scout, 8B Fast)
  → 평소 코딩/질의, 파일 크기 < 10KB
  → TPM 6K/min 한계: 대용량 파일 첨부 불가

OpenRouter 모델 (Qwen3 235B, Coder 480B)
  → @file plan_pipeline.md (49KB) 등 대용량 첨부 시
  → TPM 제한 없음, req/day 200 (충분)
```

> Continue config에 `contextLength` 명시 필수 — 없으면 Continue가 기본값(≈4K)으로 파일 차단

---

## 3-Layer 서빙 전략

```
Layer 1: Ollama 로컬 (오프라인 전용)       ← 무료, 느림 (현재 불필요)
Layer 2: Groq / Cerebras API (개발/테스트) ← 무료 티어, 매우 빠름 ← 현재 여기
Layer 3: OpenRouter (대용량/프로덕션)      ← free 모델 있음, 유료도 지원
```

`.env`의 `LLM_PROVIDER` 하나만 바꿔 레이어 전환. 코드 수정 불필요.

---

## Ollama 로컬 (오프라인 참고용)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama serve > /tmp/ollama.log 2>&1 &

# Codespace RAM 4GB 여유 기준 권장 모델
ollama pull qwen2.5:3b   # 2.0GB, 한국어 ★★★★☆
```

---

## 관련 문서

- [LLM Provider 추상화 패턴](../backend/llm-provider-abstraction.md)
- [Continue IDE 컨텍스트 관리](./continue-context-management.md)
