# GitHub Codespaces 개발 환경 팁

## VS Code `python.terminal.useEnvFile` 설정

### 알림 의미

`.env` 파일이 감지되었지만 VS Code 통합 터미널에는 환경변수가 자동 주입되지 않는다는 알림.

```
경로 A: FastAPI 백엔드 코드
  main.py → load_dotenv() → .env 읽음 ✅ 이미 작동

경로 B: VS Code 통합 터미널 (직접 python 실행 시)
  → .env 없음 ← 이 알림의 대상
```

### 활성화 방법

`Ctrl + Shift + P` → `Preferences: Open Settings (JSON)` → 추가:

```json
{
  "python.terminal.useEnvFile": true
}
```

또는 알림창에서 **"활성화"** 버튼 클릭.

### 언제 필요한가

- 터미널에서 테스트 스크립트를 직접 실행할 때 API 키 등이 자동 로드됨
- 백엔드 서버는 `load_dotenv()`가 코드 레벨에서 처리하므로 이 설정과 무관하게 동작
- **편의성** 목적 — 활성화 권장

---

## .env 파일 로딩 두 가지 경로 이해

| 경로 | 담당 | 대상 |
|------|------|------|
| `python-dotenv`의 `load_dotenv()` | 코드 | FastAPI 서버 프로세스 |
| `python.terminal.useEnvFile` | VS Code 확장 | 통합 터미널 세션 |

두 경로는 독립적. 서버가 정상 동작해도 터미널에선 env가 없을 수 있음.

---

## "오픈소스 LLM 사용 = 로컬 CLI" 오해 정리

**오해**: 오픈소스 LLM을 쓰려면 Ollama 같은 CLI 도구로 직접 실행해야 한다.

**실제**: Groq, Cerebras는 오픈소스 모델(Llama, Qwen)을 클라우드에서 대신 실행해주는 서비스.

```
Groq API → Llama 3.3 70B (Meta 오픈소스) 실행
                  ↑
    CLI 없이 API 키만으로 오픈소스 LLM 사용 가능
```

**Codespace(항상 온라인) 환경에서의 판단**:

| 방법 | CLI 필요 | GPU 필요 | 속도 | 비용 | Codespace 적합도 |
|------|----------|----------|------|------|-----------------|
| Groq API | ❌ | ❌ | 매우 빠름 | 무료 | ✅ 최적 |
| Ollama 로컬 | ✅ | 없으면 느림 | CPU라면 느림 | 무료 | △ 불필요 |

→ **Codespace + 상시 온라인 환경**에서는 Groq API가 최적. Ollama CLI 불필요.

---

## Ollama CLI 참고 (오프라인 환경이 생길 경우)

```bash
# 설치
curl -fsSL https://ollama.com/install.sh | sh

# 서버 백그라운드 시작
ollama serve > /tmp/ollama.log 2>&1 &

# 모델 다운로드 (최초 1회, 2GB)
ollama pull qwen2.5:3b

# 대화형 채팅
ollama run qwen2.5:3b
# >>> 질문 입력, /bye 로 종료

# 단발 쿼리
ollama run qwen2.5:3b "진로 분석 요약해줘"

# 모델 목록 확인
ollama list

# 백엔드 연동: .env 에서
LLM_PROVIDER=ollama  # 이 한 줄만 변경
```

---

## 관련 문서

- [오픈소스 LLM 서빙 전략](./open-source-llm-serving.md)
- [LLM Provider 추상화 패턴](../backend/llm-provider-abstraction.md)
