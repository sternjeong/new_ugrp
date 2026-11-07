# 로컬 MVP 개발 안내

## 실행

Python 3.11 이상에서 실행한다. 앱 실행에는 추가 Python 패키지나 API 키가 필요 없다.

```bash
python3 -m curri
```

주소는 `http://127.0.0.1:8000`이다. Codespaces 포트 전달 등 다른 인터페이스가 필요하면 다음처럼 실행한다.

```bash
python3 -m curri --host 0.0.0.0 --port 8000
```

HTTPS 프록시 뒤에서는 `--secure-cookie`를 추가한다. 이 서버는 로컬 프로토타입 검증용이며 인터넷 운영 배포용 서버가 아니다.

기본 `--dataset full`은 `data/labs.jsonl`, `data/courses.jsonl`을 읽으며 `.local/curri-full.sqlite`를 사용한다. 연구실 307곳과 과목 1,151개가 추천 대상이다. `FullCatalog`는 기존 `Catalog`의 키워드·근거·과목·가이드 형식을 재사용한다. 논문·담당교수·학과 일치는 과목 연결 근거로 사용하지 않는다. 공동 URL은 병합하지 않고 명시적 duplicate 별칭만 해소한다.

`python3 -m curri --dataset legacy`는 기존 4개 학과 프로필 엔진과 `.local/curri.sqlite`를 사용한다. `--engine rules` 및 `--data-dir`은 legacy에서만 지원한다. `--db`로 별도 시험 DB를 지정할 수 있다. 기존 DB는 legacy로 간주하고, 새 DB에는 데이터셋 표시를 기록하여 서로 다른 데이터셋의 DB를 재사용하지 못하게 한다. 기존 사용자 데이터의 이전·삭제는 하지 않는다.

전체 정제본은 `c5b7b6f`의 교정 스냅샷을 채택했다. 현행 논문 identity 도구와 교정 브랜치 생성기를 통합하지 않았으므로 **기존 선정기로 제품 입력을 재생성하지 않는다**. 출처·해시는 [데이터 README](../data/README.md), 검증은 [전체 데이터 적용 결과](reviews/2026-11-07-campus-data-application.md)를 본다.

## 구현된 범위

- 관심·고민과 탐색 목적(탐색/연구참여/진학)을 입력한다. 목적은 기록만 하며 현재 추천 점수에 사용하지 않는다.
- 한국어·영어의 명시적 연구 주제와 수집 본문을 연결해 후보와 원문 구절을 제시한다. 분야명을 몰라도 알려진 과목명·사전 내 표현으로 탐색할 수 있다.
- 관심이 도메인·방법론 모두에 연결되면 함께 표시한다. 단순 동시 출현이 실제 연구 방법의 활용 관계를 입증하지는 않으므로 확인할 점을 설명한다.
- 연구실 하나를 선택하면 연결되는 모든 과목을 제시한다. 검색창으로 좁힐 수 있고 수강 표시 없이도 진행할 수 있다.
- 수강 선택에 따라 활용 가능한 과목, 추가 학습 과목과 원문을 연결한 두 갈래 탐색 가이드를 제공한다.
- 첫 연구실은 비회원으로 끝까지 탐색할 수 있다. 두 번째 다른 연구실은 서버가 로그인으로 제한한다.
- 비회원도 첫 탐색 초안·후보·메모를 저장한다. 로그인 시 계정으로 승계한다. 기존 계정의 같은 연구실 결과와 충돌하면 직전 익명 결과를 사용하고 이전 버전도 보존한다.
- 저장된 후보와 메모를 다시 확인하고 후보에서 뺄 수 있다. 상세에서 수강·메모를 변경하면 짧은 지연 후 초안을 저장한다. 수강을 변경하면 이전 가이드는 무효화한다.
- 연구실을 다시 열 때 저장된 수강 선택 중 현재 연관 과목 목록에 없는 과목은 서버가 해제하고 이전 가이드를 지운다(추천 엔진이나 프로필이 바뀐 뒤 과거 세션을 이어갈 때 필요). 화면에도 해제 개수를 알린다.

## 커뮤니티 기능 (2026-10-01 추가)

계획과 결정 사항: [커뮤니티 확장 계획](plans/2026-10-01-community.md). 구현은 `curri/community.py`.

- **확장 프로필**: 회원가입 시 이름(실명)·별명(화면 표시명, 중복 불가)·이메일·학교·관심 분야(개념 태그 1개 이상 또는 직접 입력)를 받는다. 학과·복수전공·학년·연구참여 목표·희망 시기·한 줄 소개·자기소개는 선택이며 상단의 별명 버튼 → `내 프로필`에서 수정한다. 프로필 이전에 만든 계정은 필수 항목을 채워야 후기·쪽지를 쓸 수 있다.
- **연구참여 후기**: 로그인 + 필수 프로필 + '연구참여를 마쳤어요' 자기 신고로 작성한다. 4개 항목 1~5점과 서술형. 연구실당 1개(수정·삭제 가능). 연구실 상세 하단과 상단 메뉴 `연구참여 후기` 게시판에서 본다. 후기에는 별명·학과·학년만 보인다.
- **대학원생 선배 연락**: 연구실 상세에 정보 공개에 동의한(`contact_consent`) 선배의 이름·과정·연구 분야를 보여주고, 이메일은 로그인 사용자에게만 보인다. 학부생은 웹 안의 쪽지를 보내고, 선배는 `쪽지함`에서 보낸 학생의 프로필(실명·이메일 포함)과 함께 읽고 답장한다. 실제 이메일은 발송하지 않는다. 하루 30건 제한.
- **더미 데이터**: `data/legacy/mvp-4dept/community_seed.json`(`tools/build_community_seed.py`로 생성)의 가상 선배 30명, 학부생 18명, 후기 49개(18개 연구실), 데모 대화 3개를 서버 시작 시 멱등 삽입한다. 화면에는 구분 표시가 없지만 파일과 DB 행에 `dummy` 표시가 있다. 이메일은 수신 불가 도메인 `@postech.example`. 넣지 않으려면 `--no-demo-data`.
- **데모 계정**: 모든 더미 계정의 비밀번호는 `curri-demo-2026`이다. 예) 선배 `minji.kwon@postech.example`(곽수하 연구실), 데모 대화가 있는 선배 `wonna.jung@postech.example`(박부견 연구실).

## 추천 방식과 한계

기본 엔진은 `curri/profile_catalog.py`의 `ProfileCatalog`다. 외부 LLM·임베딩 호출 없이, 사람이 검토하는 **구조화 프로필**을 공유 개념 어휘로 연결하는 규칙 기반 구현이다. 이전 엔진(`curri/catalog.py`, 원문 키워드 매칭)은 `--engine rules`로 남겨 두었고 골드셋 비교의 기준선이다.

입력 데이터는 `data/legacy/mvp-4dept/concepts.json`(개념 70개), `lab_profiles.jsonl`(연구실 58곳의 주제·역할·근거 인용), `course_profiles.jsonl`(과목 419건의 개념 태그)이다. 모두 `data/legacy/mvp-4dept/`에 있다. 만드는 방법과 검토 상태는 [MVP 데이터 설명](../data/legacy/mvp-4dept/README.md)에 있다.

- **관심 해석**: 관심 문장에서 개념 키워드(`keywords` + 검색 전용 `query_keywords`)를 찾는다. 과목명이 들어 있으면 그 과목의 제목 수준 개념을 더한다. 개념이 하나도 안 잡히면 프로필 요약·라벨·인용에 대한 낱말 검색으로 후퇴한다.
- **연구실 점수**: 일치한 주요 주제마다 1점(AI·기계학습 같은 일반 개념은 0.7), 서로 다른 주제가 여럿이면 가산한다. 근거 등급(연구 소개 1.0, 논문 목록 0.8, 구성원 관심사·연구실명 0.5)과 자료 상태(제목 수준 0.7, 본문 없음 0)를 곱한다. AI·기계학습이 `method` 역할인 연구실에서는 이 주제만으로 후보가 되지 않는다(검토자 규칙).
- **과목 연결**: 연구실의 **핵심** 주제(`scope: core`)와 과목 태그가 겹칠 때만 연결한다. 응용 주제(`scope: application`, 예: 기계학습 연구실의 신약 발굴)는 관심 검색에는 쓰지만 과목을 끌어오지 않는다. 한국어 키워드는 부분 문자열 매칭이라 '분자'가 '고분자'에 걸리는 식의 오탐이 생기므로 짧고 일반적인 낱말은 어휘에서 빼거나 약한 키워드로 둔다. 프로필이 넓은 연구실(주요 개념 4개 이상)에서는 과목명에 개념이 있거나 개념이 둘 이상 겹쳐야 한다. 연구실당 과목 수 중앙값은 13개다.
- **가이드**: 이전과 같은 두 갈래 구조이며 주제 라벨과 근거 인용을 프로필에서 가져온다.

골드셋 25문장(`data/legacy/mvp-4dept/goldset.jsonl`, 초안)에 대한 `tools/eval_goldset.py` 결과는 상위 5개 적중률 0.28→0.81, 재현율 0.55→0.91이다(2026-09-16). 골드셋과 프로필은 검토 전 초안이므로 이 수치는 방향 확인용이다.

한계는 다음과 같다. 프로필과 골드셋 대부분은 AI(Claude) 작성 초안이며 9곳만 사람이 판정했다. 어휘 밖 표현은 놓친다. 논문 제목만으로 추정한 연구실 12곳, 자료가 제목 수준인 5곳, 본문이 없는 2곳은 재수집이 필요하다. 가이드는 여전히 공개 자료 탐색·재현 제안이지 실제 진행 중인 프로젝트가 아니다.

## 인증·저장

`curri/store.py`가 SQLite 소유권과 트랜잭션을 담당한다.

- 로컬 이메일·비밀번호 계정이다. 이메일 소유 확인, 비밀번호 복구, 학교 소속 검증은 없다.
- 비밀번호는 사용자별 salt와 scrypt 해시로 저장한다. 세션은 임의 토큰의 해시를 DB에 저장하며 로그인 시 토큰을 회전한다.
- 쿠키는 HttpOnly, SameSite=Lax이며 HTTPS 옵션에서 Secure를 적용한다. 토큰은 브라우저 저장소에 노출하지 않는다.
- 익명·계정 세션 수명은 발급 후 30일이다. 비회원의 첫 연구실 제한은 동일 세션 내에서 유지한다. 쿠키 삭제나 새 브라우저에서 반복 이용을 막는 엄격한 무료 사용량 제한은 아니다.
- 로그인 실패·취소는 첫 탐색을 유지한다. 로그아웃 후에는 새 비회원 세션으로 돌아가며 계정 기록은 남는다.
- API는 클라이언트가 보낸 사용자 ID를 신뢰하지 않고 서버 세션에서 소유자를 결정한다. 최초 연구실 지정은 트랜잭션으로 직렬화해 동시 요청도 한 연구실만 허용한다.
- JSON 요청 크기, 문자열 길이, 과목 소속을 검사하고 교차 출처 변경 요청을 차단한다. 비밀번호 시도는 IP 기준 5분 15회로 제한한다.

실제 운영 배포 전에는 운영용 서버·HTTPS, 검증된 인증 수단과 계정 복구, 만료 데이터 정리·보관 정책, 모니터링, 프록시 환경·부하·보안 검토가 필요하다. 결제는 구현하지 않았다.

## API

| 경로 | 역할 |
|---|---|
| `GET /api/session` | 세션 생성/확인과 사용자 소유 탐색 복원 |
| `POST /api/search` | `{interests, goal}` 저장 및 후보 검색 |
| `POST /api/explore` | `{lab_id}`의 상세 탐색 권한 확인 및 과목 제공 |
| `POST /api/guide` | `{lab_id, selected_ids}`로 가이드 작성·저장 |
| `POST /api/save` | `{lab_id, selected_ids, note, saved}` 초안·후보 저장 |
| `POST /api/register` | `{email, password, account}` 필수 프로필과 함께 계정 생성 및 익명 탐색 승계 |
| `POST /api/login` | `{email, password}` 로그인 및 익명 탐색 승계 |
| `POST /api/logout` | 현재 세션 종료 및 새 익명 세션 발급 |
| `GET /api/concepts` | 관심 분야 태그 후보 |
| `POST /api/account` | 내 프로필 수정 |
| `GET /api/community?lab_id=` | 연구실 후기 요약·목록, 선배 목록(이메일은 로그인 시) |
| `GET /api/reviews` | 전체 후기 게시판 |
| `POST /api/review`, `POST /api/review/delete` | `{lab_id, completed, term, duration, activity, ratings, good, improve, recommend_for}` 후기 작성·수정 / 삭제 |
| `POST /api/contact` | `{graduate_id, subject, body}` 선배에게 쪽지 |
| `GET /api/inbox`, `GET /api/thread?id=`, `POST /api/reply` | 쪽지함, 대화 보기(읽음 처리), `{thread_id, body}` 답장 |

두 번째 비회원 상세 요청은 401과 `code: login_required`, 잘못된 인증은 401과 `invalid_credentials`, 필수 프로필 미완성은 403과 `profile_required`를 반환한다. 내가 참여하지 않은 쪽지 대화는 404다. 검증 오류는 400, 없는 연구실은 404다. API 응답에는 연구실 자료의 로컬 원본 경로나 전체 과목 파일을 노출하지 않는다.

## 테스트

```bash
python3 -m unittest discover -s tests -v
node --check curri/static/app.js
python3 tools/eval_goldset.py
```

프로필 엔진 테스트(`tests/test_profile_catalog.py`)는 실제 데이터를 쓰므로 `data/legacy/mvp-4dept/courses.jsonl`이 없으면 건너뛴다. 프로필을 고치면 `python3 tools/build_lab_profiles.py`로 인용을 다시 대조한다.

`node --check`는 문법만 확인한다. 브라우저 전역 이름(`top`, `name`, `parent` 등)과 충돌하는 전역 함수 선언처럼 Node에서는 통과하고 브라우저에서만 실패하는 문제는 잡지 못하므로, 화면 코드를 바꾸면 아래 브라우저 검증을 함께 실행한다.

실제 HTTP 서버 테스트는 로컬 소켓 실행 권한이 필요하다. 단위·HTTP 테스트는 임시 DB와 작은 명시적 데이터를 사용하며 사용자 DB를 변경하지 않는다.

선택적 브라우저 검증은 Node.js와 Playwright가 필요하다. 테스트 계정을 만들기 때문에 별도 DB로 앱을 실행한다.

```bash
python3 -m curri --dataset legacy --port 8001 --db /tmp/curri-browser-test.sqlite
# 별도 터미널: Playwright가 설치된 환경에서 실행
CURRI_URL=http://127.0.0.1:8001 node tests/browser.cjs
```

Codespaces처럼 Chromium 시스템 라이브러리가 없는 환경에서는 먼저 다음을 한 번 실행한다. 브라우저가 열리지 못하면 `Target page, context or browser has been closed` 오류가 난다.

```bash
npm exec --yes --package=@playwright/test -- playwright install-deps chromium
npm exec --yes --package=@playwright/test -- playwright install chromium
```

Playwright를 전역 설치하지 않았다면 저장소 밖 임시 폴더에 설치하고, `PLAYWRIGHT_MODULE`에 그 모듈의 절대 경로를 지정한다(2026-10-12 확인, v1.64).

```bash
mkdir -p /tmp/pw && cd /tmp/pw && npm init -y && npm i playwright && npx playwright install chromium-headless-shell
CURRI_URL=http://127.0.0.1:8001 PLAYWRIGHT_MODULE=/tmp/pw/node_modules/playwright node tests/browser.cjs
```

후기 개수를 단언하므로 실행할 때마다 새 DB를 쓴다. 브라우저 스크립트는 데스크톱·모바일 흐름, 저장·새로고침, 로그인 전환과 입력 경합을 검증하고 `/tmp/curri-screenshots/`에 화면을 저장한다.

## 팀 공유 (Codespaces)

Codespaces에서 팀원에게 링크로 시연할 때는 공유용 DB를 따로 쓴다.

```bash
python3 -m curri --host 0.0.0.0 --port 8000 --secure-cookie --db .local/share.sqlite
gh codespace ports visibility 8000:public -c $CODESPACE_NAME
```

링크는 `https://<codespace 이름>-8000.app.github.dev`이다. Codespace가 꺼지면 링크도 끊긴다. HTTPS 프록시 뒤에서도 Origin 검사를 통과하는 것을 확인했다(2026-10-01).

서버를 다시 띄울 때 `pkill -f "curri --port N"`처럼 명령줄 전체로 찾으면 실행 중인 셸까지 함께 종료될 수 있다. `ps`로 PID를 확인한 뒤 `kill <PID>`로 끈다.

## 프로필 검토

연구실 프로필 판정의 **기준 자료는 `data/legacy/mvp-4dept/profile_reviews.json`** 이다. `tools/build_lab_profiles.py`가 이 파일을 읽어 `lab_profiles.jsonl`의 검토 상태에 반영한다.

판정을 입력할 때는 외부 검토 페이지를 썼다: https://claude.ai/artifact/FuBiPCfHXfUgPARhivuY8b (조직 내부 공유). 이 페이지는 claude.ai 계정으로만 열린다. 판정 결과는 반드시 `data/legacy/mvp-4dept/profile_reviews.json`에 옮겨 커밋한다. 그래야 다른 도구와 사람도 같은 결과를 쓴다. 페이지를 쓸 수 없으면 JSON 파일을 직접 고쳐도 된다.

## 연구실 데이터 정제

연구실 링크·연구소개·OpenAlex 저자를 사람이 확인한다. 흐름과 기준은 [정제 계획](plans/2026-10-15-data-curation.md)에 있다.

```bash
python3 tools/build_curation_queue.py --page .local/curation_review.html
```

- 결과: `data/curation/queue.json`(검증 대기열)과 `.local/curation_review.html`(검증 페이지). 페이지는 claude.ai 아티팩트로 공개하거나, 파일을 내려받아 브라우저로 바로 연다(로컬 모드, 결과는 그 브라우저에만 저장).
- 검토 결과는 페이지의 "JSONL 내보내기"로 받아 `data/curation/advisors.jsonl`에 넣고 커밋한다.
- 크롤링 초안을 넣으려면 먼저 `python3 tools/clean_crawl.py`로 `.local/curation/prefill.json`을 만든다. 그다음 위 명령으로 페이지를 만들면 교수마다 "크롤링한 본문" 덩어리, 분야 후보, 크롤링 결과 묶음(본문 확보·부분 확보·실패·링크 없음)이 들어간다.

#### 여럿이 나눠 검토하기(아티팩트)
- 검증 페이지: https://claude.ai/artifact/VUFwUrZDpA56QepxDuEnxq (다른 외부 페이지 링크는 [문서 지도](README.md#외부-페이지claudeai-아티팩트)에 있다)
- 검증 페이지 아티팩트를 팀원에게 **이메일 초대로 공유하고 권한을 "Contributor" 이상**으로 준다. Viewer·Commenter나 조직 밖 사람이 공개 링크로 들어오면 저장할 수 없다.
- 교수를 열면 그 교수에 "작업 중" 표시가 남는다(공유 저장소 `claims/<key>`). 다른 사람의 "남은 것" 목록에서는 숨겨지고, 목록에 "다른 사람 작업 중"으로 보인다. 저장하거나 다른 교수로 넘어가면 풀리고, 30분 동안 저장하지 않으면 저절로 풀린다.
- 학과 필터로 나눠 맡는다. 상단에 전체 처리 수, 내가 처리한 수, 다른 사람이 작업 중인 수가 보인다.
- 목록 위 "확인이 필요한 기록"에 다시 확인(이유), 규칙 검사에 걸린 기록, 보류(메모)가 모여 있다. 누르면 그 기록이 열린다. 페이지는 분야 이름과 "분야 제목 없음"을 함께 저장하지 못하게 막고(사례집 B-11), 메모 없는 보류·추천 제외도 막는다(E-12).
- 같은 연구실이 교수 기록과 연구실 기록으로 두 번 들어간 곳은 "확인이 필요한 기록" 맨 위 "같은 연구실 두 기록"에 나온다(목록은 `data/curation/duplicates.json`). 열면 두 기록을 항목마다 나란히 보여 주고, 고른 값으로 교수 기록에 합친다. 두 기록 모두 맞지 않으면 항목마다 "직접 입력"으로 값을 적고, OpenAlex ID도 직접 넣을 수 있다. 고른 값은 브라우저에 남아 페이지를 다시 열어도 유지된다. 연구실 기록은 추천 제외가 되고 `duplicate` 칸에 대응 교수가 남는다. 다른 연구실이면 이유를 적고 따로 둔다(사례집 A-10).
- 검토 기준이 바뀌거나 뒤늦게 문제가 보인 기록은 지우지 않고 "다시 확인"(`recheck`)으로 바꾸고 이유를 적는다(사례집 E-06). "남은 것"에 다시 나오고, 열면 기존 입력과 이유가 보인다.
- 하루 작업이 끝나면 한 사람이 "JSONL 내보내기"로 받은 파일을 `data/curation/advisors.jsonl`로 넣고 커밋한다.

#### 로그인 없이 파일로 검토하기(로컬 모드)
1. 최신 기록으로 페이지를 만든다: 아티팩트 기록을 `data/curation/advisors.jsonl`로 옮긴 뒤 `python3 tools/build_curation_queue.py --page .local/curation_review.html`. 페이지에 `advisors.jsonl`의 검토 기록이 들어간다(`--reviews`로 다른 파일 지정).
2. VS Code 탐색기에서 `.local/curation_review.html`을 마우스 오른쪽 버튼 → Download로 받아 크롬 등으로 연다. 위쪽에 "로컬 모드" 안내가 보이고, 이미 검토한 교수가 상태와 함께 보인다. 브라우저에 더 최신 기록이 있으면 그것을 남긴다(따로 "JSONL 불러오기"를 하지 않아도 된다).
3. "검토자 이름"을 넣고, "남은 것"을 학과 필터로 골라 검토한다. 로컬 모드에는 "작업 중" 표시가 없으니 아티팩트에서 함께 하는 사람과 학과를 나눠 맡는다.
4. 몇 명마다 "JSONL 내보내기"를 누른다. 받은 파일(지금까지의 모든 검토가 들어 있다)을 VS Code 탐색기의 `data/curation/`으로 끌어다 놓고 이름을 `advisors.jsonl`로 바꿔 덮어쓴다. 아티팩트에도 합치려면 아티팩트에서 "JSONL 불러오기"로 넣는다(같은 교수는 더 최신 검토를 남긴다).

결과는 그 브라우저에만 저장된다. 같은 컴퓨터·같은 브라우저라면 새 버전 HTML을 받아 열어도 결과가 남는다. 다른 브라우저로 옮길 때는 내보낸 파일을 다시 불러온다.
- OpenAlex 응답은 `.local/openalex_cache/`에 캐시한다. 다시 실행해도 같은 요청을 반복하지 않는다.

### 연구실 정제본과 OpenAlex 프로필 검사

사람 검증이 끝난 기록(`advisors.jsonl`)을 원본과 합쳐 쓰기 좋은 한 파일로 만든다. 형식 규칙과 스키마는 [정제본 계획](plans/2026-10-25-lab-data-normalization.md)과 [데이터 README 4.11](../data/README.md#411-정제본-labsjsonl)에 있다.

```bash
python3 tools/match_openalex_papers.py     # OpenAlex 프로필을 학교 연구자 검색 논문 목록과 대조 → data/curation/openalex_paper_match.json
python3 tools/match_openalex_papers.py --apply  # 고칠 제안(빼고 더할 프로필)을 data/curation/lab_overrides.json에 적기
python3 tools/check_openalex_profiles.py   # 확인 완료 기록의 OpenAlex 프로필 소속 검사 → data/curation/openalex_profile_check.json
python3 tools/build_labs.py                # 정제본 → data/labs.jsonl, 변경 보고서 → data/curation/normalize_report.json
python3 tools/build_labs.py --check        # 정제본이 입력과 맞는지만 확인
```

- 순서: `advisors.jsonl`이 바뀌면 목록 대조(`--apply`) → 소속 검사 → 정제본 순서로 돌린다. 두 검사 모두 `lab_overrides.json`으로 고친 프로필을 검사하고, 정제본이 두 결과를 읽는다. `--offline`이면 캐시(`.local/openalex_cache/`)만 쓴다. 목록 대조는 처음 실행에 프로필 논문 약 450쪽을 받아 6개씩 병렬로 몇 분 걸린다.
- 목록 대조 결과의 `review`는 규칙으로 정하지 못한 기록이다(사례집 D-11). 사람이 보고 `lab_overrides.json`의 `openalex_author_ids`를 직접 고친다.
- 사람이 정한 연구실 이름과 바로잡은 링크는 `data/curation/lab_overrides.json`에 적는다(값마다 `source`·`why`, 사례집 A-15·A-16). 보고서의 `lab_names_to_review`가 사람이 아직 정하지 않은 이름이다.
- 형식 규칙은 `tools/normalize.py`, 단위 테스트는 `tests/test_normalize.py`다.

### 연구실 대표 논문

두 단계다. 먼저 교수–논문 쌍마다 저자를 판정하고([논문별 저자 검증 계획](plans/2026-10-27-paper-identity.md), [교수–논문 연결](guides/paper-matching.md) 5절), 확인된 논문 중에서 대표 논문을 고른다.

```bash
python3 tools/paper_identity.py           # 교수–논문 쌍 판정(확인·보류·제외) → data/curation/paper_identity.jsonl
python3 tools/paper_identity.py --offline # 캐시만으로 판정
python3 tools/paper_identity.py --check   # 캐시로 다시 판정해 최신인지 확인
python3 tools/select_papers.py            # 확인된 논문 중 연구실마다 최대 10편 → data/papers.jsonl
python3 tools/select_papers.py --check    # 캐시로 다시 만들어 최신인지 확인
python3 tools/select_papers.py --compare  # 이전 대표 논문(final_labs.representative_papers)과 지표 비교
```

- 순서: 연구실 정제본(`build_labs.py`)을 다시 만들면 `paper_identity.py` → `select_papers.py` 순서로 다시 돌린다. `select_papers.py`는 `paper_identity.jsonl`의 규칙 버전이 코드와 다르면 멈춘다.
- **확인된 쌍만** `papers.jsonl`에 들어간다. 프로필에 붙어 있음, POSTECH 소속, 연구소개에 제목이 나옴은 근거가 아니다(사례집 D-16). 근거가 모자란 연구실은 10편보다 적거나 0편이다. 추천·주제 집계·임베딩·LLM 입력은 `papers.jsonl`(또는 `paper_identity.jsonl`의 `confirmed`)만 읽는다.
- 조회는 캐시가 답하지 못할 때만 한다: 학교 목록과 1년 차이 나는 논문의 Crossref 날짜(`.local/crossref_meta/`), 확인 논문이 모자란 연구실의 학교 목록 제목 검색(0편 → 2024년 이후 없음 → 10편 미만 순서, 연구실당 40건, 전체 `--search-budget` 기본 3,000건). 실패한 요청은 "결과 없음"으로 캐시하지 않는다. 실행 끝에 조회 수·캐시 적중·시간을 보여 준다.
- 사람이 판정한 쌍은 `data/curation/paper_identity_reviews.jsonl`에 한 줄씩 적는다: `{lab_id, work_id, status, evidence_url, excerpt, reason, reviewer, reviewed}`. `evidence_url`이 없는 줄은 쓰지 않는다. 형식은 [데이터 README 4.13](../data/README.md#413-교수논문-쌍-판정-curationpaper_identityjsonl).
- 응답은 `.local/openalex_cache/`, `.local/crossref_meta/`, `.local/crossref_cache/`, `.local/pubmed_cache/`, `.local/s2_cache/`에 남는다. Semantic Scholar 초록은 환경변수 `S2_API_KEY`가 있을 때만 쓴다(키 없이는 클라우드 주소를 막는다). 초록은 선정이 끝난 논문에만 보충한다.
- 규칙과 결과는 [논문 선정 v2](plans/2026-10-26-paper-selection-v2.md)와 [논문별 저자 검증 계획](plans/2026-10-27-paper-identity.md), 필드는 [데이터 README 4.12·4.13](../data/README.md#412-연구실-대표-논문-papersjsonl), 단위 테스트는 `tests/test_paper_identity.py`·`tests/test_select_papers.py`다. `--check`는 재현성 검사이고, 저자 정확성은 판정 규칙과 회귀 테스트가 지킨다.

### 과목 정제본

```bash
python3 tools/build_courses.py           # 과목 정제본 → data/courses.jsonl
python3 tools/build_courses.py --check   # 정제본이 입력과 맞는지만 확인
```

- 입력: `data/final_courses.jsonl`, 학과 대응표 `data/curation/departments.json`, 연구실 정제본 `data/labs.jsonl`(담당교수 연결에 쓴다). 연구실 정제본을 다시 만들면 과목 정제본도 다시 만든다.
- 과목 데이터에 대응표에 없는 학과 이름이 나오면 멈춘다. `departments.json`에 그 이름을 단위로 추가하거나, 기존 단위의 `course_names`·`former_names`에 넣는다.
- 규칙과 필드는 [데이터 README 3.6](../data/README.md#36-정제본-coursesjsonl), 단위 테스트는 `tests/test_courses.py`다.

### 연구 페이지 크롤러

사람이 붙여넣는 연구소개를 크롤러로 대신할 수 있는지 시험한다(정제 계획 3.6절). 코드 실행만으로 돌고 LLM을 쓰지 않으므로, 어떤 도구로 실행해도 결과가 같다.

```bash
# 처음 한 번: Playwright를 작업 폴더 안(.local/pw, git 제외)에 설치한다. /tmp는 Codespace가 다시 시작되면 지워진다
mkdir -p .local/pw && (cd .local/pw && npm init -y && npm i playwright@1.64.0 && npx playwright install chromium-headless-shell)

node tools/crawl_research_pages.cjs --pilot   # 시험 20명 (--all: 전체, --key <키>: 한 곳)
python3 tools/compare_crawl.py --show-missing    # 사람이 붙여넣은 글과 비교

# 전체 실행: 터미널을 닫아도 계속 돈다. 진행은 로그로 본다
nohup node tools/crawl_research_pages.cjs --all --workers 2 > .local/crawl/full.log 2>&1 &
tail -f .local/crawl/full.log

# 실패한 사이트만 다시 돌리기
nohup node tools/crawl_research_pages.cjs --all --retry-errors --workers 2 > .local/crawl/retry.log 2>&1 &
```

크롤러는 `PLAYWRIGHT_MODULE`이 있으면 그 경로를, 없으면 `.local/pw`의 Playwright를 쓴다.

- 결과는 사이트 단위로 `.local/crawl/research_pages.jsonl`에 한 줄씩 쌓인다. 여러 교수가 쓰는 사이트는 한 번만 가져오고 `advisor_ids`에 모두 적는다. 끊겨도 다시 실행하면 남은 곳부터 이어 간다(`--force`는 다시 가져오기).
- 한 줄의 필드: `home`(홈 화면 본문), `overview`(연구 메뉴 페이지), `areas`(하위 메뉴 페이지), `tabs`(탭 영역), `area_source`(`submenu`·`tabs`), `image_heavy`(그림 위주), `status`(`ok`·`no_research_menu`·`empty`·`private`·`error`).
- 크롤러 규칙과 사례 번호는 코드 첫 주석과 [사례집](../data/curation/CASES.md) C절에 있다.
- 비교가 공정하도록, 시험 검증이 끝날 때까지 크롤링 결과를 검증 페이지에 넣지 않는다.

### OpenAlex API 키

OpenAlex는 키가 없으면 같은 IP 대역이 함께 쓰는 작은 공용 일일 한도만 준다(2026-10-15에 한도에 걸림). 무료 키를 [발급](https://help.openalex.org/api/authentication/)받아 환경변수 `OPENALEX_API_KEY`로 둔다. 스크립트는 이 환경변수만 읽고, 키를 캐시나 결과 파일에 쓰지 않는다. **키를 저장소 파일이나 명령줄에 직접 적지 않는다**(셸 히스토리에 남는다).

- Codespace 하나에서만 쓸 때: `~/.bashrc`에 `export OPENALEX_API_KEY=<키>`를 넣고 새 터미널을 연다. Codespace를 지우거나 다시 만들면 사라진다.
- 계속 쓸 때: GitHub 설정 → Codespaces → Secrets에 `OPENALEX_API_KEY`를 추가하고 이 저장소를 허용한다. 모든 Codespace에 환경변수로 들어온다.
- 확인: `test -n "$OPENALEX_API_KEY" && echo 설정됨`

## 문서와 저장소 지도

- 현재 상태: [STATUS.md](STATUS.md), 작업 기록: [DEVLOG.md](DEVLOG.md), 문서 역할: [문서 지도](README.md)
- 저장소 지도: `python3 tools/build_repo_map.py` → [repo-map.html](repo-map.html). 파일 설명은 [repo-map.json](repo-map.json)에서 고친다.
- 커밋 전 검사 훅을 클론마다 한 번 켠다: `git config core.hooksPath .githooks`

## 다음 개발의 초점

우선순위와 완료 기준은 [개발 현황의 다음 할 일](STATUS.md#다음-할-일)을 따른다. 검색·가이드를 교체할 때는 `ProfileCatalog`의 인터페이스를 유지하고 `tools/eval_goldset.py`로 전후를 비교한다.

### 전체 데이터 브라우저 시험

새 DB 경로를 사용한다. `tests/browser.cjs`는 레거시 더미 커뮤니티 회귀로 유지한다.

```bash
python3 -m curri --dataset full --port 8002 --db /tmp/curri-full-browser-new.sqlite --no-demo-data
CURRI_URL=http://127.0.0.1:8002 PLAYWRIGHT_MODULE=/absolute/path/to/playwright node tests/browser_full.cjs
```

`PLAYWRIGHT_MODULE`에는 설치된 모듈의 절대 경로를 지정한다. 전체 모드는 레거시 관심 태그·커뮤니티 더미를 가져오지 않으며 기존 관심 직접 입력을 지원한다.
