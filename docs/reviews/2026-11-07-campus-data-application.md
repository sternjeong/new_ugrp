# 전체 정제 데이터 제품 적용 — 2026-11-07

## 범위와 출처

사용자의 최신 지시로 이전 `2026-11-07-full-data-rollout-*` 계획 3개를 실행하지 않았다. 기존 sunwoo HEAD `8386667aaa4c6f713acc72c6bfcba80d360ca944`를 유지하고 `c5b7b6ff983eab481814972f9e46082781d84876`의 `data/labs.jsonl`, `data/papers.jsonl`, `data/curation/lab_overrides.json`만 Git blob 그대로 채택했다. courses는 바꾸지 않았다. 해시는 [데이터 설명](../../data/README.md)의 제품 채택 출처 및 `tests/test_full_catalog.py`에 고정했다.

연구실 365/추천 가능 307/제외 58. 과목 1,316/추천 가능 1,151. 논문 307묶음·2,763연결·초록 결측 200·논문 없는 연구실 7곳. PL 4편은 `unverified_after_exclusions` 그대로다. 논문 전체를 검색·가이드 근거에서 제외했다. 원시 데이터·identity 도구/파일·레거시 데이터·기존 DB를 수정하지 않았다. 선정기 및 데이터 재생성 실행 없음.

## 구현

FullCatalog는 기존 Catalog 초기화와 검색·상세·가이드 메서드를 재사용한다. 추천 가능한 기록만 사용하고 같은 URL의 교수는 합치지 않는다. 명시적 duplicate.of만 활성 기록으로 해소한다. 교수 이름 결측은 연구실명으로 표시한다. 내부 검토자·이메일 필드는 공개하지 않고 출력 본문의 이메일·전화도 가린다. 연구소개와 kind=area 분야, 과목 제목·설명·강의계획만 주제 근거로 쓴다. 담당교수·학과 일치는 연결 점수에 쓰지 않는다.

full 모드의 기본 DB는 `.local/curri-full.sqlite`, legacy는 `.local/curri.sqlite`다. 데이터셋 표시가 없는 기존 DB는 legacy로 취급하고 full에서 거부한다. 저장 테이블·인증·UI는 변경하지 않았다. 전체 데이터의 관심 태그/커뮤니티 더미 시드는 없으며 기존 관심 직접 입력이 동작한다.

## 검증

- RED: FullCatalog 모듈 부재, configuration 함수 부재를 각각 확인했다.
- 전체 unittest: 최초 샌드박스 실행은 로컬 HTTP 소켓 금지로 8 errors. 소켓 허용 환경에서 107개 통과. 스냅샷 해시 테스트 추가 후 총 108개 최종 재검증.
- 전체 카탈로그: 추천 가능한 307곳 모두 상세·빈 수강 목록 가이드 생성. null 교수·동일 URL·명시적 중복·제외 과목·담당교수만 일치하는 과목·위조 선택 ID를 합성 테스트로 확인.
- HTTP: 임시 DB에서 검색→첫 비회원 상세→과목 선택→가이드→메모 저장→두 번째 401→가입→두 번째 상세→첫 메모 재열기, 빈 과목 상세와 근거 부족 가이드 확인.
- 브라우저: `CURRI_URL=http://127.0.0.1:8123 PLAYWRIGHT_MODULE=/workspaces/2026-UGRP/.local/pw/node_modules/playwright node tests/browser_full.cjs` 통과. 데스크톱 1440/모바일 390, 선택·가이드·저장·새로고침·로그인·익명 기록 승계, 페이지 오류 0.
- 레거시: 별도 임시 DB/8124 서버에서 기존 `tests/browser.cjs` 그대로 통과. 커뮤니티·쪽지·로그아웃 등 기존 시나리오 포함.
- 두 브라우저 및 107개 테스트 통과 후 기본값을 full로 전환했다. 최종 검사 결과는 아래에 기록한다.

## 원문 표본 검토

외부 웹 재검증은 하지 않았다. 저장된 연구소개·분야와 과목 제목/본문의 연결을 검토했다. 각 표본에서 앞의 과목 2개를 확인했다. 넓은 주제 일치는 연구실 필수 과목이나 적합성 검증을 뜻하지 않는다.

| 교수 | 학과·과정 | 연구 원문 단서 | 과목 표본 |
|---|---|---|---|
| 이승우 | 물리학과 | Quantum Information Theory, Quantum Algorithm | PHYS533 양자통신 및 양자암호, PHYS647 양자알고리즘 |
| 김동우 | 인공지능대학원 | Distributed and Federated Learning with Privacy | CHEB301 화공 프로그래밍 및 AI, CSED490H 인공지능보안 |
| 이을범 | 친환경소재학과 | 인공지능, 프로그래밍 언어/자연어 처리 | CHEB301, IMEN891N 이산최적화를 위한 인공지능 |
| 안혜민 | 전자전기공학과 | AI-based algorithms for robots | CHEB301, EECE490F 인공지능 프로그래밍 입문 |
| 허윤하 | 생명과학과 | Stem cell biology, Tissue development | AMSE416 바이오의료소재, CITE490C 의학 개론 |
| 정운룡 | 신소재공학과 | stretchable electronics, transistor, battery | CHEM481C 화학 및 재료과학을 위한 양자컴퓨팅, CITE490I 전자회로 및 소자개론 |
| 서대하 | 화학과 | optical imaging, biological processes | CHEB208 화학생명공학, CHEB213 화학생명공학실험 |
| 전상민 | 화학공학과 | 태양에너지, 에너지 하베스팅, 소재 | CHEM481C, BATT536 Organic energy materials |
| 박성우 | 컴퓨터공학과 | Programming Languages, Numerical Computation | CHEB301, CSED343 기계학습을 위한 수학 |
| 이지원 | 반도체공학과 | materials and device technologies, quantum dots | CITE490I, CHEM481C |

이 표는 추천 정확도 평가가 아니다. 특히 CHEM481C와 재료 분야, CHEB301과 일반 프로그래밍처럼 연구의 세부 목적보다 넓은 연결이 나타난다. 기존 안내처럼 내용상 주제 연결 후보로만 제시하며, 공식 선수과목이나 필요 역량으로 단정하지 않는다. 학생 대상 품질 평가·학과별 어휘 보완은 남는다.

## Git 및 남은 제한

현재 실행 도구에서 작업 트리는 rw, `.git`은 ro 마운트다. Git 쓰기 문제 시 해당 작업을 중단하라는 최신 지시에 따라 fetch/merge/commit/push는 실행하지 않았다. 원격 최신 상태는 미확인이다. 두 review 브랜치·기존 커밋·세 이전 계획서는 보존했다. Git 쓰기 가능한 환경에서 상태와 원격 변경을 다시 확인하고 관련 변경만 커밋·일반 push해야 한다.

현재 저장소의 논문 생성기와 교정 스냅샷은 별도 계보다. 기존 생성기로 재생성하면 교정 데이터가 바뀔 수 있으므로 실행하지 않는다. 과거 identity 판정을 현재 논문 전체에 적용했다고 주장하지 않는다. PL 4편·다른 귀속 미해결 사항은 원본 상태 그대로이며 이번 제품에서 사용하지 않는다. 기존 ResourceWarning은 남아 있다.

## 최종 결과

- 기본값 전환 후 전체 unittest **108개 OK** (46.404초). 기존 ResourceWarning 외 실패 없음.
- --dataset을 생략한 기본 실행(별도 새 DB, 8125)에서도 full 엔진으로 시작하고 browser_full 데스크톱·모바일 시험 통과.
- JS 문법, 문서·구조도 검사, git diff --check 통과.
- 교정 세 파일은 c5b7b6f Git blob과 동일. courses·final_labs·final_courses·paper_identity는 HEAD와 동일. 이전 계획 3개의 SHA-256도 진단 당시와 동일.
- 최종 기본 모드 full. 커밋·push 미실행(.git ro); 원격 현재 값 미검증.
