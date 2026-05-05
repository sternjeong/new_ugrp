# 3분커리 실행 방법

## 구조

백엔드(Python FastAPI)와 프론트엔드(React+Vite), 두 서버를 동시에 실행해야 합니다.

```
백엔드 (포트 8000)  ←→  프론트엔드 (포트 5173)
```

---

## 0단계 — API 키 설정 (최초 1회)

`backend/.env`를 열어 `GROQ_API_KEY` 값이 들어있는지 확인합니다.
없으면 https://console.groq.com 에서 무료로 발급받아 입력하세요.

---

## 1단계 — 백엔드 실행 (터미널 1)

```bash
cd /workspaces/2026-UGRP
source .venv/bin/activate
uvicorn backend.app.main:app --reload --port 8000
```

성공 시 터미널에 `Uvicorn running on http://0.0.0.0:8000` 표시.

---

## 2단계 — 프론트엔드 실행 (터미널 2)

새 터미널을 열고:

```bash
cd /workspaces/2026-UGRP/frontend
npm run dev
```

성공 시 `Local: http://localhost:5173` 표시.

---

## 확인

| 확인 항목 | 주소 |
|-----------|------|
| UI | http://localhost:5173 |
| 백엔드 헬스체크 | http://localhost:8000/api/health |

헬스체크에서 `{"status":"ok"}` 가 나오면 정상입니다.

---

## 자주 생기는 문제

| 증상 | 해결 |
|------|------|
| `ModuleNotFoundError` | `source .venv/bin/activate` 재실행 |
| `GROQ_API_KEY not set` 오류 | `backend/.env` 키 확인 |
| 화면은 뜨는데 데이터가 없음 | 백엔드(1단계)를 먼저 실행했는지 확인 |
| `npm: command not found` | Codespaces 터미널에서 실행하고 있는지 확인 |
