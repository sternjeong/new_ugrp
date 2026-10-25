# 3분커리 — 작업 지침

POSTECH 학부생용 연구실 탐색 프로토타입. 의존성 없는 Python 서버(`curri/`) + 정적 프론트엔드(`curri/static/`).

이 파일은 사람과 모든 AI 코딩 도구(Claude Code, Codex 등)가 함께 따르는 **단일 작업 지침**이다. 도구별 진입 파일(`CLAUDE.md` 등)은 이 파일을 가리키기만 하고, 규칙은 여기에만 쓴다.

## 도구 독립 원칙
- 저장소는 여러 AI 도구로 번갈아, 또는 병렬로 개발한다. 작업에 필요한 정보와 규칙은 모두 **저장소 안의 파일**에 둔다. 특정 도구의 메모리·설정·플러그인·외부 페이지에만 있는 정보에 의존하지 않는다.
- 규칙 강제는 git 훅(`.githooks/`)과 표준 라이브러리 Python 스크립트(`tools/`)로만 한다. 특정 도구 전용 훅이나 설정으로 저장소 규칙을 대신하지 않는다.
- 문서와 코드에 특정 도구 전용 명령(예: 플러그인 스킬 이름)을 쓰지 않는다. 데이터의 작성 출처 기록(`drafted_by` 등)은 사실이므로 그대로 둔다.
- 다른 도구가 동시에 작업 중일 수 있다. 작업 시작 전에 `git status`와 `docs/STATUS.md`를 확인하고, 내가 만들지 않은 변경은 되돌리지 않는다.

## 먼저 읽을 문서
- [docs/README.md](docs/README.md) — 문서 지도. 어떤 문서를 언제 읽고 고치는지 정리했다.
- [docs/STATUS.md](docs/STATUS.md) — 현재 개발 현황과 다음 할 일
- [docs/PRODUCT_PLAN.md](docs/PRODUCT_PLAN.md) — 제품 기준과 결정 기록. 범위 판단의 기준이다.
- [docs/repo-map.html](docs/repo-map.html) — 저장소 구조도(자동 생성)

## 데이터 정제
연구실 데이터를 수집·검증·크롤링할 때는 [data/curation/CASES.md](data/curation/CASES.md)(사례집)를 먼저 본다. 한 번 만난 문제는 특이 케이스로 넘기지 않고 선례로 남긴다. 비슷한 상황이면 기존 사례의 처리 방식을 따르고, 새 상황이면 사례를 추가한다. 도구에 반영한 사례는 코드 주석에 사례 번호를 적는다.

## 디자인
UI를 만들거나 고칠 때는 작업 전에 [DESIGN.md](DESIGN.md)를 읽고 그 디자인 시스템을 따른다. 토큰에 없는 색·크기·간격을 새로 만들지 말고, 필요하면 DESIGN.md부터 고친다.

## 실행·검증
- 실행: `python3 -m curri` → http://127.0.0.1:8000
- 단위 테스트: `python3 -m unittest discover -s tests`
- JS 문법: `node --check curri/static/app.js`
- 브라우저 테스트: 새 DB로 서버를 띄운 뒤 `CURRI_URL=... PLAYWRIGHT_MODULE=<playwright 경로> node tests/browser.cjs` (자세한 방법은 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md#테스트))
- 문서·구조도 검사: `python3 tools/build_repo_map.py --check`

## 커밋 전 절차
기능·구조·데이터가 바뀐 커밋 전에는 항상 아래를 순서대로 한다. 자세한 기준은 [docs/README.md](docs/README.md#커밋-전-갱신-절차)에 있다.

1. 새 파일·폴더가 생겼다면 `docs/repo-map.json`에 설명을 추가한다.
2. `docs/DEVLOG.md`에 항목을 추가한다. 작업 도구를 적는다.
3. `docs/STATUS.md`를 현재 상태로 고친다(구현 상태, 다음 할 일, 검증 현황). 바뀐 행은 이어 붙이지 말고 덮어쓴다.
4. 변경에 해당하는 기준 문서(계획·팀 문서 목록, DEVELOPMENT.md 실행 방법, 데이터 README, 사례집)를 고친다. 무엇을 고칠지는 [docs/README.md](docs/README.md#커밋-전-갱신-절차)의 표에 있다.
5. `python3 tools/build_repo_map.py`로 `docs/repo-map.html`을 다시 만든다.
6. 테스트를 실행하고 커밋한다. pre-commit 훅이 5번 결과, 설명 누락, 문서 목록·원본 해시·실행 방법·STATUS 날짜와 테스트 수를 검사한다.

새 클론에서는 훅을 한 번 켠다: `git config core.hooksPath .githooks`

## 계획 문서
구현 계획은 `docs/plans/YYYY-MM-DD-<주제>.md`에 쓴다. 어떤 도구의 계획 기능을 쓰더라도 이 위치를 사용한다.
