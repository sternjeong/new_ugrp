# 웹 서버 핵심 개념 (초보자용)

> 이 문서는 3분커리 프로젝트를 실행하면서 등장하는 용어들을 **비유 중심**으로 설명합니다.

---

## 큰 그림 먼저

```
[사용자 브라우저]  ←→  [프론트엔드: React/Vite, 포트 5173]  ←→  [백엔드: FastAPI/uvicorn, 포트 8000]  ←→  [Gemini AI]
```

사용자는 브라우저만 봅니다. 뒤에서 프론트엔드와 백엔드가 서로 대화하며 결과를 만들어냅니다.

---

## 1. HTTP 요청 (HTTP Request)

### 비유
편지를 주고받는 것과 똑같습니다.

- **요청(Request)**: 내가 서버에게 보내는 편지. "이 데이터 줘", "이 정보 저장해줘"
- **응답(Response)**: 서버가 나에게 보내는 답장. "여기 데이터야", "저장했어"

### 실제로는
브라우저 주소창에 URL을 입력하거나, 버튼을 클릭하면 **HTTP 요청**이 자동으로 발송됩니다.

```
브라우저가 서버에게: "GET /api/health 보내줘"
서버가 브라우저에게: { "status": "ok" }
```

### 주요 요청 종류
| 종류 | 의미 | 예시 |
|------|------|------|
| `GET` | 데이터를 **읽어와** | 게시물 목록 불러오기 |
| `POST` | 새 데이터를 **서버에 보내** | 회원가입 정보 제출 |
| `PUT` | 기존 데이터를 **수정해** | 프로필 수정 |
| `DELETE` | 데이터를 **지워** | 계정 삭제 |

---

## 2. 포트 (Port)

### 비유
**아파트 동 번호**와 같습니다.

- 아파트 주소(`localhost` = 내 컴퓨터)는 하나지만,
- 동 번호(포트)가 달라지면 완전히 다른 집(프로그램)으로 연결됩니다.

```
localhost:5173  →  프론트엔드 (React 개발 서버가 사는 집)
localhost:8000  →  백엔드    (FastAPI 서버가 사는 집)
```

### 왜 포트가 필요한가
한 컴퓨터에서 여러 프로그램이 동시에 인터넷 통신을 해야 하기 때문입니다. 포트 번호로 "이 요청은 어느 프로그램에게 전달할지" 구분합니다.

### 주요 약속된 포트
| 포트 | 용도 |
|------|------|
| 80 | 일반 웹사이트 (http://) |
| 443 | 보안 웹사이트 (https://) |
| 5173 | Vite 개발 서버 기본값 |
| 8000 | FastAPI/uvicorn 기본값 |

---

## 3. 웹 프레임워크 (Web Framework)

### 비유
**요리할 때 쓰는 조리 도구 세트**입니다.

요리(웹 서비스)를 만들려면 냄비, 프라이팬, 국자, 도마가 필요합니다. 이걸 매번 처음부터 만들 필요 없이 **이미 잘 만들어진 세트**를 사다 쓰는 것이 프레임워크입니다.

### 이 프로젝트에서

**FastAPI (백엔드 프레임워크)**
- Python으로 API 서버를 만들 때 쓰는 도구 세트
- HTTP 요청을 받아서 처리하고 응답을 돌려주는 틀을 제공
- 직접 만들면 수백 줄인 코드가 수십 줄로 줄어듦

**React (프론트엔드 프레임워크)**
- 브라우저에 보이는 화면(UI)을 만들 때 쓰는 도구 세트
- HTML/CSS/JS를 직접 조작하는 대신, 컴포넌트 단위로 화면을 구성

---

## 4. 서버 (Server) vs 클라이언트 (Client)

### 비유
**식당과 손님**의 관계입니다.

| 역할 | 설명 | 이 프로젝트에서 |
|------|------|----------------|
| **클라이언트** | 주문하는 손님 | 브라우저 (사용자) |
| **서버** | 요리해서 가져다주는 주방 | FastAPI 백엔드 |

- 클라이언트가 먼저 요청해야만 서버가 응답합니다. 서버가 먼저 연락하지 않습니다.
- 서버는 24시간 켜진 채로 요청을 기다립니다.

### ASGI 서버 (uvicorn)
FastAPI 자체는 "요리 레시피(로직)"만 담당합니다. 실제로 손님을 맞이하고 주문을 받는 역할은 **uvicorn**이 합니다.

```bash
uvicorn backend.app.main:app --reload --port 8000
#  ↑ 실제 서버    ↑ FastAPI 앱     ↑ 개발용  ↑ 포트
```

- `uvicorn`: 손님 맞이 담당 (실제 HTTP 통신 처리)
- `FastAPI(app)`: 주방 담당 (요청에 따른 로직 처리)

---

## 5. 라우터 (Router)

### 비유
**안내데스크 직원**입니다.

병원에 가면 안내데스크에서 "내과는 3층, 외과는 4층"이라고 알려줍니다. 라우터도 URL 경로에 따라 요청을 올바른 처리 함수로 안내합니다.

### 실제 코드 ([backend/app/main.py](../../../backend/app/main.py))
```python
app.include_router(interview.router)  # /api/interview/... 경로 담당
app.include_router(report.router)     # /api/report/...   경로 담당
```

### URL과 라우터의 관계
```
GET /api/health        → main.py의 health() 함수
GET /api/domains       → main.py의 get_domains() 함수
POST /api/interview/.. → interview.py 라우터가 처리
POST /api/report/..    → report.py 라우터가 처리
```

라우터를 파일로 분리하는 이유: 코드가 길어지면 한 파일에 다 넣으면 복잡해지므로, 기능별로 파일을 나눠 관리합니다.

---

## 6. 프록시 (Proxy)

### 비유
**비서 또는 대리인**입니다.

내가 해외에 있는 사람에게 직접 연락하기 어려울 때, 비서가 대신 연락해주는 것처럼, 프록시도 클라이언트와 서버 사이에서 요청을 대신 전달합니다.

### 왜 필요한가 — CORS 문제

브라우저에는 **보안 규칙**이 있습니다: "출처(포트)가 다른 서버에는 직접 요청하지 마라"

```
브라우저(5173)가 백엔드(8000)에게 직접 요청 → 브라우저가 차단! (CORS 에러)
```

이 문제를 Vite 프록시가 해결합니다:

```
브라우저(5173) → Vite 서버(5173) → 백엔드(8000)
               ↑ 같은 포트라서 OK  ↑ 서버끼리는 CORS 규칙 없음
```

### 실제 설정 ([frontend/vite.config.ts](../../../frontend/vite.config.ts))
```ts
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',  // 이 경로로 오면 백엔드로 전달
      changeOrigin: true,
    },
  },
},
```

브라우저 입장에서는 `localhost:5173/api/health`에 요청하지만, Vite가 몰래 `localhost:8000/api/health`로 전달해줍니다.

---

## 7. CORS (Cross-Origin Resource Sharing)

### 비유
**지역 간 통행 허가증**입니다.

서울에서 경기도로 넘어갈 때 허가가 필요하다면, 경기도청에서 "서울 사람 출입 허용"이라고 선언해줘야 합니다. 백엔드가 프론트엔드의 출입을 허가하는 것이 CORS 설정입니다.

### 실제 코드 ([backend/app/main.py:12](../../../backend/app/main.py#L12))
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:4173"],
    # ↑ 이 주소(프론트엔드)에서 오는 요청은 허용한다
)
```

---

## 8. 환경변수 (Environment Variable)

### 비유
**금고에 잠긴 비밀번호**입니다.

코드에 API 키를 직접 쓰면, 코드가 공개될 때 키도 유출됩니다. 환경변수는 코드 밖에서 비밀 정보를 관리하는 방법입니다.

### 이 프로젝트에서
```bash
# backend/.env 파일 (git에 올라가지 않음)
GEMINI_API_KEY=실제키값여기에
```

`main.py`에서 `load_dotenv()`를 가장 먼저 호출하는 이유: 라우터들이 import될 때 이미 API 키가 필요하기 때문입니다.

---

## 전체 흐름 요약

```
1. 터미널 A: uvicorn 실행 → FastAPI 서버가 포트 8000에서 대기
2. 터미널 B: npm run dev  → Vite 서버가 포트 5173에서 대기
3. 브라우저 → localhost:5173 접속
4. 사용자가 버튼 클릭
5. React 코드가 axios.post('/api/interview/start') 호출
6. Vite 프록시가 → localhost:8000/api/interview/start 로 전달
7. FastAPI 라우터가 경로 보고 → interview.py의 함수 실행
8. 함수가 Gemini AI 호출 → 결과 받아서 JSON으로 응답
9. Vite → React → 화면에 결과 표시
```

---

## 개발 시 실행 명령 정리

```bash
# 백엔드 (터미널 1)
pip install -r backend/requirements.txt   # 최초 1회
uvicorn backend.app.main:app --reload --port 8000

# 프론트엔드 (터미널 2)
cd frontend
npm install    # 최초 1회
npm run dev
```

접속: `http://localhost:5173`
