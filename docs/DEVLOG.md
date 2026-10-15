# 개발 로그

> 날짜별 작업 기록이다. **추가만 하고 지난 항목은 고치지 않는다.** 새 항목은 아래 `<!-- 새 항목은 이 줄 아래 -->` 바로 밑에 쓴다(최신이 위).
> 여러 사람과 AI 도구(Claude Code, Codex 등)가 병렬로 작업한다. 그래서 항목마다 작업 도구를 적는다. `.gitattributes`의 `merge=union` 설정으로 동시에 추가한 항목은 충돌 없이 함께 남는다.
> 현재 상태는 [STATUS.md](STATUS.md), 제품 결정의 이유는 [결정 기록](PRODUCT_PLAN.md#결정-기록)에서 관리한다.

항목 양식:

```markdown
## YYYY-MM-DD · 작업 제목
- 작업: 이름 / 도구(Claude Code, Codex, 직접 등) · 브랜치
- 한 일: 무엇을 바꿨는지 1–3줄
- 구조 변경: 추가·삭제·이동한 파일과 폴더 (없으면 "없음")
- 결정: 이번에 정한 것과 이유 (없으면 생략)
- 검증: 실행한 검사와 결과
- 다음: 이어서 할 일 (STATUS.md의 다음 할 일과 맞춘다)
```

<!-- 새 항목은 이 줄 아래 -->

## 2026-10-15 · 연구실 데이터 오류 진단과 사람 검증 도구
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: 기준 데이터(`final_labs.jsonl`)의 오류 원인을 `feat/GraphRAG`·`feat/vectorRAG`의 크롤러 코드와 크롤링 원본에 대조해 확인했다. 메뉴 링크를 부분 문자열로 분류하는 문제, 얇은 페이지를 이어 붙이는 문제, JS·프레임 미렌더링, 메뉴 문구 미제거, 느슨한 오류 페이지 판정, LLM 논문 추출에 원문 대조가 없는 문제, 낡은 학과 목록이 원인이었다. 이를 바탕으로 정제 계획을 썼다. 사람이 링크·연구소개·OpenAlex 저자를 확정하고, 논문은 확정한 저자 ID로 다시 모은다. 검증 대기열 생성 스크립트와 검증 페이지를 만들었다. 페이지는 claude.ai 아티팩트로도, 로그인 없이 HTML 파일로도(로컬 모드, 브라우저에 저장) 쓸 수 있고, 결과는 JSONL로 내보내 저장소에 넣는다.
- 구조 변경: `docs/plans/2026-10-15-data-curation.md`, `tools/build_curation_queue.py`, `tools/curation_review.html`, `tools/romanize.py`(feat/vectorRAG에서 옮기고 성씨 Hahn·Gho 추가), `data/curation/queue.json` 추가. `docs/DEVELOPMENT.md`에 "연구실 데이터 정제" 절(실행, OpenAlex API 키 설정) 추가
- 결정: 링크·연구소개는 사람이 확정하고 크롤러는 후보 제시에만 쓴다. 논문은 구글 스칼라가 아니라 OpenAlex로 모은다(스칼라는 API·초록이 없고 자동 수집 금지). MVP의 연구실 근거는 연구소개와 논문 두 가지다. 논문 선정 기준은 핵심 분야·최근 연구·새 방향을 나눠 고르는 초안으로 바꾸고, 시험 20명 눈가림 비교로 검증한다(계획 3절).
- 검증: 대기열 365건 생성, 검증 페이지를 데스크톱(1440px)·모바일(390px)에서 렌더링해 스크립트 오류와 가로 스크롤 없음을 확인. `node --check`(페이지 스크립트) 통과. 로컬 모드를 Playwright로 시험해 저장 → 새로고침 후 유지 → JSONL 내보내기 → 새 브라우저에서 불러오기를 확인했다. 처음에는 OpenAlex 공용 일일 한도에 걸렸고, API 키를 환경변수로 설정한 뒤 대기열을 완성했다(`openalex_complete: true`). 저자 후보가 있는 교수 293/313명, 후보 대부분에 최근 논문 3편
- 시험 검증: 이안나 교수 1명을 검증했다(3분 41초). 연구 페이지 전체(연구 분야 4개 개요 + 과제 13개 설명 + 관련 논문 15편)를 붙여넣었다. 결과는 `data/curation/advisors.jsonl`. 확인한 OpenAlex 저자의 논문에 선정 기준 v1을 적용하니, Elsevier 학술지 논문 13편이 OpenAlex에 초록이 없어 대표 분야(셸 좌굴)가 빠지고 논문 1편짜리 주제가 핵심 분야로 들어갔다. 단어 일치 검색(BM25)으로 학생 질문 9개를 넣어 보니 영어 질문은 대부분 1위였고, 한국어 질문은 영어 자료와 단어가 겹치지 않아 찾지 못했다. 결과와 v2 수정안(연구 페이지의 연구 분야로 묶기, 연구실이 소개한 논문 우선, 과제 설명으로 초록 대체)을 정제 계획 3.4절에 적었다
- 다음: 검증 페이지에 "연구 분야 이름" 칸을 추가할지 정한다. 논문 선정 v2 코드를 만들어 이안나 교수에게 먼저 적용한다. 시험 20명 검증을 이어 간다

## 2026-10-13 · 추천 데이터 모델 제안 (검토 중)
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: 관심분야 → 연구실 → 과목 → 연구주제 흐름에 필요한 데이터 모델을 ERD와 관계 의미(온톨로지)로 정의한 페이지를 만들었다. 엔티티 15개와 관계 29개마다 기준 데이터로 채울 수 있는지 표시했다. 개념 체계 정의 기준, 임베딩과 개념의 역할 분담, 관심 입력 해석, LLM 연구주제 제안 설계, 기존 MVP 추천과의 비교를 담았다.
- 구조 변경: `docs/guides/data-model.html` 추가
- 결정: [결정 기록](PRODUCT_PLAN.md#결정-기록)의 2026-10-13 항목 4개다. 레거시 데이터·로직을 이어 쓰지 않는다. 찾기는 임베딩, 구조와 설명은 개념이 맡는다. 연구주제 제안은 LLM이 근거 묶음 안에서 만든다. 연구 동향은 저장하지 않고 요청할 때 받아온다. STATUS의 B·E·G·H를 이 방향에 맞춰 고치고 M(데이터 모델 확정)을 추가했다.
- 검증: 페이지를 데스크톱(1440px)·모바일(390px)에서 렌더링해 스크립트 오류와 가로 스크롤이 없는 것을 확인했다. `python3 tools/build_repo_map.py --check` 통과
- 다음: 페이지 검토와 열린 질문 답변(M). 확정되면 엔티티·관계를 데이터 README에 스키마로 옮긴다. 검토 중 나온 2단계 연구실 집계 문제(연구주제가 많은 연구실이 합산에서 유리함)는 최고 주제 점수 + 관심 포괄도(개념당 한 번) + 연구실별 상위 3개 감쇠 가중(1.0, 0.3, 0.15)으로 고치기로 했고, 아직 페이지에 반영하지 않았다

## 2026-10-13 · 기준 데이터 도입과 데이터 계약서 작성
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: `feat/vectorRAG`(`d358143`)에서 포스텍 전체 크롤링 데이터 `final_courses.jsonl`(1,316과목), `final_labs.jsonl`(365건), `research_centers.jsonl`(29곳)을 수정 없이 가져왔다. 기존 4개 학과 MVP 데이터 8개는 레거시로 옮기고, 앱·도구·테스트의 기본 데이터 경로를 레거시 폴더로 바꿨다. `data/README.md`를 새 데이터의 계약서로 다시 썼다. 파일별 단위·키, 필드 의미·타입·허용값, 파일 간 관계, 무결성 규칙(C·L·R·X·G)과 규칙별 관측 기준선을 담았다.
- 구조 변경: `data/{courses,labs}.jsonl`, `concepts.json`, `lab_profiles.jsonl`, `course_profiles.jsonl`, `goldset.jsonl`, `profile_reviews.json`, `community_seed.json`, `README.md` → `data/legacy/mvp-4dept/`. 새 파일은 `data/final_courses.jsonl`, `data/final_labs.jsonl`, `data/research_centers.jsonl`, `data/README.md`(새로 씀). 경로 수정: `curri/__main__.py`(`--data-dir` 기본값), `tools/build_*.py`, `tools/eval_goldset.py`, `tests/test_profile_catalog.py`
- 결정: 추천·연구주제 제안보다 데이터 검증을 먼저 한다. 2026-09-16의 '과목 419건만 사용' 결정을 대체한다([결정 기록](PRODUCT_PLAN.md#결정-기록)). 앱은 검증이 끝날 때까지 레거시 데이터로 동작한다. 가져올 범위는 final 두 파일과 연구센터 파일로 정했다. 생성 스크립트와 중간 산출물은 `feat/vectorRAG`에 남겨 둔다.
- 검증: 세 파일 SHA-256을 원본 브랜치와 대조했다. 단위 테스트 33건 통과. `tools/build_course_profiles.py`·`build_lab_profiles.py`·`build_community_seed.py`를 다시 실행해 레거시 결과가 바이트 단위로 같은 것을 확인했다. `tools/eval_goldset.py`도 정상 실행됐다
- 다음: 데이터 README 8절 1단계로 `필수` 규칙의 자동 검사를 진행한다

## 2026-10-13 · 문서 구조 개편과 저장소 지도
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: 현재 시점 문서(STATUS)와 누적 로그(DEVLOG)를 새로 만들었다. docs 폴더를 역할별로 나누고, 저장소 구조도 생성기와 커밋 전 검사 훅을 추가했다. 에이전트 공통 지침을 `AGENTS.md`로 모아 특정 AI 도구에 의존하지 않게 했다.
- 구조 변경: `docs/superpowers/plans/` → `docs/plans/`, `docs/PRODUCT_README_v1.md` → `docs/archive/`, `docs/system-guide.html` → `docs/guides/`. 새 파일은 `AGENTS.md`, `docs/README.md`, `docs/STATUS.md`, `docs/DEVLOG.md`, `docs/archive/README.md`, `docs/repo-map.json`, `docs/repo-map.html`, `tools/build_repo_map.py`, `.githooks/pre-commit`, `.gitattributes`. `CLAUDE.md`는 `AGENTS.md`를 불러오는 진입점으로 줄였다.
- 결정: PRODUCT_PLAN 9절의 진행 표와 다음 계획(A~H)은 STATUS로 옮겼다. PRODUCT_PLAN에는 제품 기준과 결정만 둔다. 절 번호가 겹치던 커뮤니티 확장 절은 13절로 바꿨다. 저장소 규칙은 어떤 AI 도구로 작업하든 같아야 해서 git 훅과 Python 스크립트로만 강제한다.
- 검증: `python3 tools/build_repo_map.py --check` 통과, 단위 테스트 33건 통과
- 다음: STATUS의 A(팀 공유) 마무리, B(골드셋 확정)

## 2026-10-13 · 디자인 시스템 적용 (`df9a655`)
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: Elicit·Toss·Vercel Geist·Are.na의 측정값으로 디자인 토큰을 정의했다(`DESIGN.md`). 화면을 청록 계열로 다시 만들고 Pretendard를 직접 호스팅했다. 학년 선택지를 '4학년 이상'으로 합치고(기존 값 이전), 비밀번호 최소 길이를 10자에서 7자로 줄였다.
- 구조 변경: `DESIGN.md`, `CLAUDE.md`, `curri/static/fonts.css`, `curri/static/fonts/`(서브셋 92개 + 라이선스) 추가
- 결정: 주색을 테라코타에서 청록으로 바꿨다. 이유는 결정 기록에 있다.
- 검증: 단위 테스트 33건, `node --check`, 브라우저 테스트(데스크톱·모바일) 통과

## 2026-10-01 · 커뮤니티 확장 프로토타입 (`ecdeb55`)
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: 가입 시 확장 프로필, 연구참여 후기(자기 신고), 연구실 상세의 선배 정보와 웹 내 쪽지를 추가했다. 사람 데이터는 더미 시드로 채웠다. 같은 날 Codespaces 공개 링크로 팀에 시연했다.
- 구조 변경: `curri/community.py`, `data/community_seed.json`, `tools/build_community_seed.py`, `tests/test_community.py`, `docs/superpowers/plans/2026-10-01-community.md` 추가
- 결정: [커뮤니티 확장 계획](plans/2026-10-01-community.md)의 '확정한 결정' 표
- 검증: 단위·HTTP 테스트, 실제 데이터 HTTP 시나리오(가입 → 후기 → 쪽지 → 답장)

## 2026-09-16 ~ 09-18 · 방향 전환과 로컬 MVP (`021ecaf`, `10ffcd8`)
- 작업: 최선우 / Claude Code · `sunwoo`
- 한 일: 범용 학술 로드맵에서 연구실 선택 지원으로 방향을 바꿨다. 이전 FastAPI·React·LLM 구조를 걷어내고 의존성 없는 Python 서버, SQLite, 바닐라 JS로 다시 만들었다. 원문 매칭 엔진을 프로필 기반 엔진으로 교체했다.
- 구조 변경: `curri/`, `data/`(과목·연구실·프로필·골드셋), `tools/`, `tests/`, `docs/PRODUCT_PLAN.md`, `docs/DEVELOPMENT.md` 생성. 이전 구조는 삭제했다([레거시 안내](archive/README.md)).
- 결정: PRODUCT_PLAN 결정 기록의 2026-09-16 항목들
- 검증: 단위·HTTP 24건, Playwright 시나리오 1건. 골드셋 상위 5 적중률 0.28 → 0.81, 재현율 0.55 → 0.91
- 당시 진행 표(09-16 기준): 1 데이터 점검 완료 · 2 흐름 프로토타입 완료 · 3 근거 연결 1차 완료 · 4 준비 가이드 형식 완료 · 5 인증·저장 완료 · 6 사용자 검증 착수 전

## 2026-04-26 ~ 05-24 · 초기 기획과 1차 MVP (레거시)
- 작업: 팀 / 여러 도구
- 한 일: v1 기획, 일일 로그, MCP·스킬 실험, FastAPI + React + 오픈소스 LLM 기반 1차 MVP를 만들었다.
- 구조 변경: 2026-09-17 방향 전환 때 모두 삭제했다. 보는 방법은 [레거시 안내](archive/README.md)에 있다.
