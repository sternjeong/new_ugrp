# FastAPI 프로젝트 구조와 환경변수 관리

**도메인**: backend
**작성일**: 2026-05-04 10:15
**최근 수정**: 2026-05-04 10:15
**버전**: v1

---

## 문제 상황

처음 FastAPI 프로젝트를 설계할 때 파일을 어떻게 나눌지, API 키를 코드에 직접 쓰지 않고 어떻게 관리할지, 그리고 git에 업로드할 때 민감한 정보가 노출되지 않게 하는 방법을 몰랐다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| FastAPI 라우터 분리 | APIRouter를 사용해 기능별로 파일을 분리(interview.py, report.py)하고 main.py에서 `include_router()`로 합친다. |
| .env 파일과 python-dotenv | API 키등 민감한 값은 backend/.env에 저장. `python-dotenv`의 `load_dotenv()`를 main.py 업로드 시점에 호출하면 호스트 OS 환경변수에 로드된다. |
| .env.example 템플릿 | 실제 .env는 .gitignore로 차단하고, 키이름만 알려주는 .env.example을 git에 커밋해 팀원들이 환경 설정 방법을 알 수 있게 한다. |
| CORS 미들웨어 | 프론트엔드(localhost:5173)가 백엔드 API를 호출할 때 브라우저 보안 정유가 본력접을 막는다. FastAPI의 CORSMiddleware로 허용할 주소를 명시하면 해결된다. |

---

## 핵심 용어

- **APIRouter**: FastAPI에서 라우트를 동작별로 나누는 도구. 개시판 글 관련 API, 사용자 관련 API를 별도 파일로 관리할 수 있다.
- **.env 파일**: API 키등 민감한 환경변수를 저장하는 파일. git에 올리지 않도록 .gitignore에 반드시 사로 지정한다.
- **CORS**: 프론트엔드와 백엔드가 다른 주소(도메인/포트)에서 실행될 때 브라우저가 자동으로 차단하는 보안 정유. 서버에서 명시적으로 허용해야 한다.

---

## 상세 설명

FastAPI 프로젝트는 계층적 폴더 구조로 유지보수성을 높인다. 권장 구조: `backend/app/main.py` (앱 진입점), `routers/` (기능별 라우터), `core/` (비즈니스 로직 — 매칭, LLM, FDV 모델), `data/` (정적 데이터 — 도메인 트리, 커리어 타입).

환경변수 관리의 황금 규칙: API 키는 절대 코드에 하드코딩하지 않는다. `.env` 파일에 저장하고 `.gitignore`에 추가한다. `.env.example`을 git에 올려 팀원에게 필요한 변수명을 알려준다. `load_dotenv()`는 `main.py`의 맨 위에서 호출해야 다른 모듈이 import될 때 환경변수가 이미 설정되어 있다.

세션 관리는 딕셔너리 기반 인메모리 스토어(`session_id → Session 객체`)로 간단히 구현할 수 있다. MVP 단계에서 DB는 과한 선택이며, 실제 서비스로 발전하면 Redis로 교체하면 된다. `require_session()` 헬퍼 함수로 모든 라우터에서 일관되게 세션을 조회하고 404를 반환한다.

---

## 코드 예제

```python
# 프론젍트 폴더 구조
backend/
├── app/
│   ├── main.py           # FastAPI 앱 진입점, load_dotenv(), CORS 설정
│   ├── routers/
│   │   ├── interview.py  # /api/interview/* 라우터
│   │   ├── report.py     # /api/report/* 라우터
│   │   └── session.py    # 세션 스토어 + require_session() 헬퍼
│   └── core/
│       ├── fdv_model.py  # FDV Pydantic 모델
│       ├── matching.py   # 코사인 유사도 매칭
│       ├── llm.py        # Gemini API 래퍼
│       └── data_loader.py  # JSONL 로더 + 캐싱
├── requirements.txt
├── .env              # 실제 키 (깃했어서 제외)
└── .env.example      # 틀플릿 (깃햻에 코밀)
```

```python
# main.py — 핵심 파턴
from dotenv import load_dotenv
load_dotenv()  # 다른 import 전에 호출해야 한다!

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import interview, report

app = FastAPI(title="3분코리 API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite 기본 포트
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(interview.router)
app.include_router(report.router)
```

```python
# session.py — 인메모리 세션 스토어
from fastapi import HTTPException
import uuid

_sessions: dict[str, Session] = {}

def create_session() -> str:
    sid = str(uuid.uuid4())
    _sessions[sid] = Session()
    return sid

def require_session(session_id: str) -> Session:
    s = _sessions.get(session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return s
```

---

## 실전 팁

- `load_dotenv()`를 main.py에서 가장 먼저 호출해야 한다. 다른 모듈을 import한 뒤 호출하면 해당 모듈에서 `os.getenv()`가 None을 반환할 수 있다.
- .gitignore에 깃했 .env파일이 이미 git에 트래킹되어 있다면 `git rm --cached backend/.env`로 스테이징을 제거해야 한다.
- uvicorn 실행 명령: `uvicorn app.main:app --reload --port 8000` (backend/ 디렉토리에서 실행). `--reload`는 개발 중에만 사용하고 보프닥에는 제거한다.
- Pydantic BaseModel은 FastAPI의 요청/응답 검증을 자동화한다. 입력값 검증 코드를 직접 작성할 필요가 없다.

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-04 10:15 | 초기 작성 |

---

## 다음 단계

세션을 인메모리 딕셔너리로 관리하면 서버 재시작 시 모든 세션이 사라진다. 실사용 서비스라면 Redis나 DB 기반 세션 스토어로 교체하고, JWT 토큰 기반 인증을 추가하는 것을 검토할 수 있다.
