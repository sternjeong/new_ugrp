# 문서 지도

3분커리 문서를 역할별로 정리했다. 무엇을 언제 읽고, 언제 고치는지 적어 두었다.
저장소 전체 구조는 [repo-map.html](repo-map.html)을 브라우저로 열어 보면 된다.

## 외부 페이지(claude.ai 아티팩트)

저장소 밖에 올린 페이지의 링크를 모아 둔다. claude.ai 계정으로 로그인해야 열린다. 저장 결과의 기준은 항상 저장소 파일이므로, 페이지에서 입력한 내용은 저장소로 옮겨 커밋한다.

| 페이지 | 링크 | 용도 | 저장소 쪽 기준 파일 |
|---|---|---|---|
| **연구실 데이터 정제 결과** | https://claude.ai/artifact/NRohYsDXF92YYzeFPnNawq | 과거 공유본(2026-10-25), 10-27 정책 미반영. 최신 기준은 저장소 HTML·PDF | `docs/team/src/lab-data-curation-result.html` |
| **연구실 데이터 검증** | https://claude.ai/artifact/VUFwUrZDpA56QepxDuEnxq | 지금 쓰는 검증 페이지. 여럿이 나눠 검토한다([사용법](DEVELOPMENT.md#여럿이-나눠-검토하기아티팩트)) | `data/curation/advisors.jsonl` |
| 연구실 프로필 검토 | https://claude.ai/artifact/FuBiPCfHXfUgPARhivuY8b | 4개 학과 MVP 프로필 판정 입력(2026-09) | `data/legacy/mvp-4dept/profile_reviews.json` |
| 추천 흐름 데이터 모델 | https://claude.ai/artifact/MEW8sBGBowzDPR5R9yEV1v | 과거 데이터 모델 공유본(2026-10-14), 10-27 논문 입력 정책 미반영 | [guides/data-model.html](guides/data-model.html) |
| 연구실 데이터 수집 개편 | https://claude.ai/artifact/NyZN2voP4yn4CNiPewJum6 | 데이터 수집 설명 이전판(2026-10-17). 지금은 PDF로 대체 | [team/lab-data-collection.pdf](team/lab-data-collection.pdf) |
| 3분커리 화면 검토 | https://claude.ai/artifact/HaeQAy687qUHqUQRwCJB4u | 초기 MVP 화면 검토(2026-09-16) | — |

새 아티팩트를 올리면 이 표에 한 줄 추가한다.

## 문서 종류

| 종류 | 문서 | 언제 읽나 | 언제 고치나 | 고치는 방식 |
|---|---|---|---|---|
| **현재** | [STATUS.md](STATUS.md) | 작업을 시작할 때 가장 먼저 | 기능·구조·데이터·검증 결과가 바뀐 커밋 전 | 최신 상태로 덮어쓴다 |
| **현재** | [DEVLOG.md](DEVLOG.md) | 무엇이 언제, 왜 바뀌었는지 볼 때 | 의미 있는 작업을 커밋하기 전 | 위쪽에 새 항목만 추가한다 |
| **현재** | [repo-map.html](repo-map.html) | 저장소 구조와 파일 관계를 볼 때 | 자동 생성. 직접 고치지 않는다 | `python3 tools/build_repo_map.py` |
| 기준 | [PRODUCT_PLAN.md](PRODUCT_PLAN.md) | 범위·흐름·정책을 판단할 때 | 제품 결정이 바뀔 때 | 해당 절을 고치고 결정 기록에 날짜와 이유를 남긴다 |
| 기준 | [DEVELOPMENT.md](DEVELOPMENT.md) | 실행·API·테스트·추천 방식을 볼 때 | 실행 방법·API·기술 계약이 바뀔 때 | 해당 절을 고친다 |
| 기준 | [../DESIGN.md](../DESIGN.md) | UI를 만들거나 고치기 전 | 새 토큰·컴포넌트가 필요할 때 | 코드보다 먼저 고친다 |
| 기준 | [../data/README.md](../data/README.md) | 데이터 필드·출처·검토 상태를 볼 때 | 데이터 필드나 파일이 바뀔 때 | 해당 표를 고친다 |
| 기준 | [../data/curation/CASES.md](../data/curation/CASES.md) | 연구실 데이터를 수집·검증하다 막힐 때 | 새 상황을 만나거나 처리 방식이 바뀔 때 | 사례를 추가한다. 번호는 지우지 않고, 바뀐 처리는 날짜와 이유를 남긴다 |
| 기준 | [../AGENTS.md](../AGENTS.md) | 사람·AI 도구가 작업을 시작할 때 | 작업 규칙이 바뀔 때 | 해당 항목을 고친다 |
| 계획 | [plans/](plans/) | 특정 기능의 구현 범위·결정을 볼 때 | 새 기능을 시작할 때 새 파일로 | `YYYY-MM-DD-<주제>.md`. 끝나면 체크만 한다 |
| 설명 | [guides/](guides/) | 팀원에게 구조·원리를 설명할 때 | 필요할 때 | 독립 HTML·MD |
| 공유 | [team/](team/) | 팀원에게 문서를 나눠 줄 때 | 공유할 내용이 바뀔 때 | 원본 `team/src/*.html`을 고치고 `node tools/build_team_docs.cjs`로 PDF를 다시 만든다. 목록은 [team/README.md](team/README.md) |
| 레거시 | [archive/](archive/) | 초기 배경이 궁금할 때 | 고치지 않는다 | 옮겨 넣기만 한다 |

### 현재 계획 문서
- [2026-09-16 로컬 MVP](plans/2026-09-16-mvp.md) — 완료
- [2026-10-01 커뮤니티 확장](plans/2026-10-01-community.md) — 완료(더미 데이터 프로토타입)
- [2026-10-15 연구실 데이터 정제](plans/2026-10-15-data-curation.md) — 완료(정제본, 논문별 저자 확인). 눈가림 비교는 남음
- [2026-10-25 연구실 정제본 만들기](plans/2026-10-25-lab-data-normalization.md) — 완료(`data/labs.jsonl`, 사람이 정한 이름 14곳 반영)
- [2026-10-26 논문 선정 v2](plans/2026-10-26-paper-selection-v2.md) — 완료. 저자 확인된 논문에 적용(`data/papers.jsonl`, 281곳 2,520편). 눈가림 비교는 남음
- [2026-10-27 논문별 저자 검증](plans/2026-10-27-paper-identity.md) — 1~5단계 구현(`tools/paper_identity.py`, 쌍 19,955개: 확인 13,314·보류 6,610·제외 31). 보류 후보 사람 확인·독립 평가 세트는 남음

### 설명 자료
- [system-guide.html](guides/system-guide.html) — 코드 구조, 추천 원리, 크롤링·임베딩·RAG를 붙일 위치를 팀원에게 설명하는 독립 페이지(팀 공유용 초안). 2026-11-07 이전의 4개 학과 프로필 엔진(`profile_catalog.py`, 삭제됨)을 기준으로 쓰여 코드 설명은 낡았다. 지금 구조는 [DEVELOPMENT.md](DEVELOPMENT.md#추천-방식과-한계)를 본다
- [data-model.html](guides/data-model.html) — 관심분야 → 연구실 → 과목 → 연구주제 추천에 필요한 데이터 모델 제안. ERD와 관계 의미, 기준 데이터로 채울 수 있는지, 임베딩과 개념의 역할 분담, 개념 체계 정의 기준, 관심 입력 해석, LLM 연구주제 제안 설계, 보완 우선순위, 기존 MVP 추천과의 비교(2026-10-13, 검토 중)
- [paper-matching.md](guides/paper-matching.md) — 교수에게 논문을 붙이는 방법: 이전 방식의 한계(프로필 단위 신뢰로 다른 사람 논문 415편 위험 등), 정확성 우선 정책·논문별 근거와 보류·ORCID 출처·최소 비용 조회 순서와 적용 결과(2026-10-27)

### 팀 공유 문서(PDF)
- [연구실 데이터 수집 과정](team/lab-data-collection.pdf) — 기존 크롤링 오류 진단부터 크롤러 v2, 전체 실행, 사람 검증 98명 결과, 견고한 크롤러 요구사항까지(2026-10-17). 이전 `guides/data-collection.html`을 보완해 대체했다
- [연구실 데이터 정제 결과](team/lab-data-curation-result.pdf) — 사람 검증 365건의 결론(확인 완료 307·추천 제외 58), 정한 규칙, 데이터 위치, 남은 일(2026-10-25). 2026-10-27 논문별 저자 재검증 정책 추가. 위 외부 공유 페이지는 과거판

### 보고서
- [2026 UGRP 중간보고서](midterm-report/README.md) — 학교 양식에 붙여넣을 본문(`report.md`), 비즈니스 모델 그림, 시제품 화면 캡처와 캡처 스크립트(2026-10-18)

## 커밋 전 갱신 절차

기능·구조·데이터가 바뀐 커밋 전에는 항상 아래를 한다. 어떤 도구(사람, Claude Code, Codex 등)로 작업하든 같다.

1. **구조도 설명**: 새 파일·폴더가 생겼거나 역할이 바뀌었다면 [repo-map.json](repo-map.json)의 `entries`에 한 줄 설명을 추가하거나 고친다.
2. **DEVLOG**: 새 항목을 추가한다. 작업자와 도구, 한 일, 구조 변경, 결정, 검증, 다음 할 일을 적는다.
3. **STATUS**: 기준일, 구현 상태, 다음 할 일의 상태, 검증 현황을 지금 기준으로 고친다. 바뀐 영역의 **행 전체를 지금 상태로 덮어쓴다.** 다음 할 일 메모 칸에 새 소식만 이어 붙이면 구현 상태 표가 낡은 채 남는다(2026-10-25에 실제로 열흘 낡아 있었다).
4. **기준 문서**: 아래 표에서 이번 변경에 해당하는 문서를 고친다. DEVLOG·STATUS만 고치고 끝내지 않는다.
5. **구조도 생성**: `python3 tools/build_repo_map.py`를 실행한다.
6. **검사와 커밋**: 테스트를 실행한 뒤 커밋한다.

| 이번에 바뀐 것 | 함께 고칠 문서 |
|---|---|
| 계획 문서를 추가했거나 계획의 단계를 끝냄 | 이 문서의 "현재 계획 문서"(상태 포함), 그 계획의 단계 표 |
| 팀 공유 문서를 추가했거나 내용(숫자)이 바뀜 | `team/src/*.html` → PDF 다시 만들기, [team/README.md](team/README.md)와 이 문서의 목록, 같은 내용의 외부 페이지(아티팩트) |
| 실행할 수 있는 스크립트(`tools/`)를 추가했거나 옵션이 바뀜 | [DEVELOPMENT.md](DEVELOPMENT.md)의 실행 방법 |
| 데이터 파일·필드가 바뀜, 원본을 고침(G-05 예외) | [데이터 README](../data/README.md)의 파일 표·필드 표·1.1절 해시·9절 변경 기록 |
| 데이터 정제에서 새 상황을 만났거나 처리 방식이 바뀜 | [사례집](../data/curation/CASES.md)(사례 수가 다른 문서에 적혀 있으면 그 숫자도) |
| 제품 범위·정책을 정함 | [PRODUCT_PLAN.md](PRODUCT_PLAN.md)의 해당 절과 결정 기록 |
| 테스트를 추가·삭제함 | STATUS 검증 현황의 테스트 수 |

오타 수정처럼 작은 변경은 2·3번을 건너뛰어도 된다. 다만 파일을 추가·삭제·이동했다면 DEVLOG 항목이 꼭 있어야 한다.

### pre-commit 훅이 검사하는 것

`.githooks/pre-commit`이 `python3 tools/build_repo_map.py --check --staged`를 실행한다. 검사는 작업 트리가 아니라 **이번 커밋에 들어갈 내용(git 인덱스)** 을 기준으로 한다. 그래서 같은 폴더에서 다른 도구가 작업 중이어도 결과가 흔들리지 않는다.

- `docs/repo-map.html`이 커밋 내용과 다르면 훅이 다시 만들어 이번 커밋에 함께 넣는다. 4번을 잊어도 구조도는 항상 최신이다.

다음 경우에는 커밋을 막는다.

- 설명이 없는 파일·폴더가 있거나, 설명은 있는데 파일이 없을 때 → `docs/repo-map.json`을 고친다
- 문서 안의 상대 링크가 없는 파일을 가리킬 때
- `curri/server.py`의 API 경로가 [DEVELOPMENT.md의 API 표](DEVELOPMENT.md#api)에 없을 때
- 파일을 추가·삭제·이동했는데 `docs/DEVLOG.md`를 함께 스테이징하지 않았을 때
- `docs/plans/`의 계획 문서가 이 문서의 "현재 계획 문서"에 없을 때
- `docs/team/`의 PDF가 [team/README.md](team/README.md)나 이 문서의 목록에 없거나, `team/src/`의 원본에 PDF가 없을 때
- 데이터 원본(`data/README.md` 1.1절 표의 파일)의 해시가 표와 다를 때(G-05: 원본을 고쳤다면 허용된 예외인지 확인하고 해시와 변경 기록을 고친다)
- 실행할 수 있는 `tools/` 스크립트(`__main__`이 있는 `.py`, `.cjs`)의 이름이 실행 방법 문서(DEVELOPMENT.md, 데이터 README, 팀 문서 README)에 없을 때
- STATUS 기준일이 DEVLOG 최신 항목 날짜보다 이전이거나, STATUS 검증 현황의 단위 테스트 수가 실제 테스트 수와 다를 때

이 검사들은 `tools/build_repo_map.py`의 `freshness_problems`에 있고, `tests/test_repo_map.py`가 검사마다 낡은 상태를 만들어 잡히는지 확인한다. 2026-10-25 점검에서 낡아 있던 곳(계획 목록, 팀 문서 목록, 실행 방법, 테스트 수)을 기준으로 만들었다. 내용이 맞는지(예: STATUS 구현 상태 표의 설명)는 검사할 수 없으니 3·4번은 사람이 한다.

코드만 바뀌고 DEVLOG·STATUS가 그대로면 경고만 보여 준다. 훅은 클론마다 한 번 켜야 한다.

```bash
git config core.hooksPath .githooks
```

꼭 필요할 때만 `git commit --no-verify`로 건너뛴다. 이때도 다음 커밋에서 문서를 맞춘다.

## 병렬 작업 메모

- DEVLOG는 `.gitattributes`의 `merge=union` 설정 덕분에 여러 브랜치에서 동시에 추가한 항목이 충돌 없이 합쳐진다. 합친 뒤 날짜 순서만 확인한다.
- STATUS는 덮어쓰는 문서라서 병합 때 충돌이 날 수 있다. 두 쪽 내용을 모두 반영해 고친다.
- `repo-map.html`이 충돌하면 고치지 말고 병합 후 다시 생성한다.

전체 데이터 적용 결과: [2026-11-07 검토 기록](reviews/2026-11-07-campus-data-application.md).
