# 3분커리

POSTECH 학부생용 연구실 탐색 프로토타입. 의존성 없는 Python 서버(`curri/`) + 정적 프론트엔드(`curri/static/`).

## 디자인
UI를 만들거나 고칠 때는 아래 디자인 시스템을 따른다. 토큰에 없는 색·크기·간격을 새로 만들지 말고, 필요하면 DESIGN.md부터 고친다.

@DESIGN.md

## 실행·검증
- 실행: `python3 -m curri` → http://127.0.0.1:8000
- 단위 테스트: `python3 -m unittest discover -s tests`
- JS 문법: `node --check curri/static/app.js`
- 브라우저 테스트: 새 DB로 서버를 띄운 뒤 `CURRI_URL=... PLAYWRIGHT_MODULE=<playwright 경로> node tests/browser.cjs`
