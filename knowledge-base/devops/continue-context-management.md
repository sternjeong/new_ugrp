# Continue IDE 컨텍스트 관리 및 모델 설정

> 작성: 2026-05-05 | 실전 경험 기반

## 문제: "File exceeds model's context length" 에러

### 원인

Continue는 파일 첨부(`@file`) 전에 클라이언트 측에서 파일 크기를 검사한다.  
모델의 `contextLength`가 설정되지 않으면 **Continue 기본값**(≈4K~8K 토큰)으로 비교해 차단.

→ 모델이 실제로 128K context를 지원해도, config에 명시하지 않으면 소용없음.

### 해결: 모든 모델에 `contextLength` 명시

```yaml
models:
  - name: Llama 4 Scout 17B (Groq)
    provider: groq
    model: meta-llama/llama-4-scout-17b-16e-instruct
    contextLength: 131072   # ← 이게 없으면 Continue가 파일 차단
    roles:
      - chat
      - edit
```

---

## 문제: Groq TPM 초과 (413 Request too large)

### 원인

Groq 무료 티어의 TPM(Tokens Per Minute) 한계: **6,000 토큰/분**.  
84KB 파일 = 약 35K 토큰 → 단일 요청으로도 한도 6배 초과.

```
413 Request too large for model `qwen/qwen3-32b`
Limit 6,000, Requested 35,155
```

### 해결 전략

1. **대용량 문서는 OpenRouter 모델 사용** (TPM 제한 없음)
2. **문서 분할**: dev_plan.md → plan_*.md 5개로 나눠 필요한 섹션만 참조
3. **PROJECT_BRIEF.md**: 3KB 요약본을 Continue rules로 등록 → 매번 @file 불필요

---

## Continue 모델 Provider 설정

### Groq 모델

```yaml
- name: Llama 4 Scout 17B (Groq)
  provider: groq
  model: meta-llama/llama-4-scout-17b-16e-instruct
  apiKey: $GROQ_API_KEY         # 환경변수 치환 지원
  contextLength: 131072
  roles: [chat, edit]
  temperature: 0.3
```

### OpenRouter 모델

```yaml
- name: Qwen3 235B (OpenRouter, free)
  provider: openrouter
  model: qwen/qwen3-235b-a22b:free   # :free 태그로 무료 사용
  apiKey: $OPENROUTER_API_KEY
  contextLength: 131072
  roles: [chat]
  temperature: 0.6
```

> Continue는 `provider: openrouter`를 네이티브 지원.  
> 모델 ID 끝에 `:free`를 붙이면 OpenRouter free tier 모델 사용.

### 주요 모델 ID 목록 (2026-05 기준)

| 용도 | Provider | model 값 |
|------|---------|----------|
| 기본 채팅 | groq | `meta-llama/llama-4-scout-17b-16e-instruct` |
| 빠른 응답 | groq | `llama-3.1-8b-instant` |
| 추론 특화 | groq | `qwen/qwen3-32b` |
| 대용량 문서 | openrouter | `qwen/qwen3-235b-a22b:free` |
| 코딩 집중 | openrouter | `qwen/qwen3-coder-480b-a35b:free` |
| 탭 자동완성 | groq | `llama-3.1-8b-instant` |

---

## Rules — 항상 주입되는 컨텍스트

### ⚠️ 잘못된 방식 (파일을 읽지 않음)

```yaml
# config.yaml — 이 방식은 경로 문자열 자체가 rule text로 주입됨
rules:
  - /workspaces/2026-UGRP/docs/PROJECT_BRIEF.md
```

`rules:` 항목의 문자열은 파일을 읽어오지 않고 **그대로 rule text로 취급**한다.  
즉, 위 설정은 경로 문자열 자체를 context에 주입할 뿐, 파일 내용은 전달되지 않는다.

### ✅ 올바른 방식 — `.continue/rules/` 폴더

워크스페이스 루트의 `.continue/rules/*.md` 파일이 자동 로드된다.

```
.continue/
  rules/
    project-brief.md    ← 이 파일이 모든 대화에 자동 주입
```

각 파일은 Continue frontmatter 형식 필요:

```markdown
---
description: 규칙 한 줄 설명 (파일 선택 UI에 표시)
---

실제 rule 내용...
```

### 단일 소스 유지 — 심링크 패턴

문서 파일이 이미 있다면 복사 대신 심링크로 연결:

```bash
# docs/PROJECT_BRIEF.md를 단일 소스로 유지
ln -sf ../../docs/PROJECT_BRIEF.md .continue/rules/project-brief.md
```

- `docs/PROJECT_BRIEF.md` 수정 → 심링크를 통해 Continue에 자동 반영
- 콘텐츠 이중 관리 불필요

---

## MCP 서버 연동

```yaml
# config.yaml
mcpServers:
  - name: plan-sync
    command: python3
    args:
      - /workspaces/2026-UGRP/mcp-servers/plan_sync_server.py
    env: {}
  - name: learning-summarizer
    command: /workspaces/2026-UGRP/.venv/bin/python
    args:
      - /workspaces/2026-UGRP/mcp-servers/learning_mcp.py
    env: {}
```

- MCP 서버는 **에이전트 모드**에서만 도구로 호출 가능
- 모든 MCP 서버는 `mcp-servers/` 디렉토리에 위치 (`.mcp/`, `.continue/mcpServers/` 금지)
- MCP 규칙 상세: [`mcp-server-conventions.md`](./mcp-server-conventions.md)

---

## 환경변수 관리 (Codespaces)

Continue config.yaml에서 `$ENV_VAR` 형식으로 환경변수를 참조할 수 있다.

```yaml
apiKey: $GROQ_API_KEY        # 환경변수에서 자동 치환
apiKey: $OPENROUTER_API_KEY
```

### Codespaces Secret 등록 방법

1. GitHub → Settings → Codespaces → Secrets
2. `OPENROUTER_API_KEY` 추가 → 해당 리포지토리 접근 권한 부여
3. Codespace 재시작 시 자동 환경변수로 주입

### devcontainer 연동 흐름

```
postCreateCommand:
  cp .devcontainer/continue-config.yaml ~/.continue/config.yaml
```

→ 컨테이너 생성 시 템플릿에서 활성 config 자동 복사.  
→ 환경변수는 Codespaces Secret에서 주입되어 `$VAR` 치환 작동.

---

## 대용량 문서 참조 권장 패턴

```
평소 코딩 질의   → Groq 모델 + PROJECT_BRIEF.md (rules 자동 주입)
특정 섹션 참조   → @file plan_roadmap.md (6KB) + Groq 모델
전체 파이프라인  → @file plan_pipeline.md (49KB) + OpenRouter 모델
전체 계획 이해   → @file plan_*.md 여러 개 + OpenRouter 모델
```
