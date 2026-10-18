# 중간보고서 (2026 UGRP 기술창업트랙)

2026 UGRP 기술창업트랙 중간보고서를 작성하는 공간이다. 실제 제출 파일(학교 양식)에는 [report.md](report.md)의 본문을 칸마다 붙여넣고, 그림은 아래 파일을 내려받아 넣는다.

## 파일

| 파일 | 내용 |
|---|---|
| [report.md](report.md) | 중간보고서 본문. 양식의 Ⅰ~Ⅲ 순서대로 칸마다 붙여넣을 글 |
| [business-model.png](business-model.png) | "비즈니스 모델" 칸의 그림 |
| [business-model.html](business-model.html) | BM 그림의 원본. 고치면 아래 명령으로 PNG를 다시 만든다 |
| [screenshots/](screenshots/) | "시제품 사진" 칸의 화면 캡처(데스크톱 2배율, 모바일 3배율). 그림 번호와 설명은 report.md 맨 끝 표 |
| [capture_screenshots.cjs](capture_screenshots.cjs) | 화면 캡처와 BM 그림을 다시 만드는 스크립트 |

### 참고 자료 (`sources/`, 2026-10-18 업로드)

| 파일 | 내용 |
|---|---|
| [연구계획서_2026-04-26.pdf](sources/연구계획서_2026-04-26.pdf) | 제출한 연구계획서(팀 소개, 아이템, 목표·실현계획, 연구비 집행 계획). 문체와 핵심 표현의 기준 |
| [중간보고서_양식.md](sources/중간보고서_양식.md) | 학교 중간보고서 양식(작성 요령 포함). report.md가 이 순서를 따른다 |
| [설문_학부생_연구실선택경험과정보수요.pdf](sources/설문_학부생_연구실선택경험과정보수요.pdf) | 학부생 대상 Google Forms 설문(U1~U13): 연구실 선택 기준·정보원·연구참여 만족·필요한 정보·커피챗 이용 의향. 정우철 학우 작성, 베타테스트 기간에 보완해 배포 예정 |
| [설문_대학원생_커피챗참여조건.pdf](sources/설문_대학원생_커피챗참여조건.pdf) | 대학원생 대상 Google Forms 설문(G1~G9): 커피챗 참여 관심·최소 보상 금액·비금전 보상·월 참여 횟수. 정우철 학우 작성 |

## 작성 기준

- 현재 아이템(연구실 탐색 서비스)을 기준으로 쓰고, 연구계획서와 레거시 자료는 제작 과정을 설명할 때만 쓴다.
- 문체와 핵심 표현은 연구계획서(`sources/연구계획서_2026-04-26.pdf`)를 따른다: "저희 팀은 ~했습니다", ○·- 구조, '파편화된 대학 내 교육 자원', 'AI Wrapper', '데이터 반영구 재사용', 'Low-Friction', 'Build-Expand-Scale', '클로즈베타' 등.
- 수치는 저장소 문서의 기록만 쓴다. 출처: [STATUS](../STATUS.md), [DEVLOG](../DEVLOG.md), [제품 기준](../PRODUCT_PLAN.md), [정제 계획](../plans/2026-10-15-data-curation.md), `feat/vectorRAG`의 `docs/advisor-eval-results.md`, `feat/GraphRAG`의 `docs/roadmap.md`, 레거시 커밋 `2f95926`.
- 대외 성과(수상·특허·지원사업)는 기준일(2026-10-18) 현재 없음으로 적었다. 생기면 report.md의 "주요 성과"를 고친다.

## 다시 만들기

```bash
# 새 DB로 서버를 띄운다(캡처가 비회원 탐색·저장을 하므로 사용자 DB를 쓰지 않는다)
python3 -m curri --port 8011 --db /tmp/curri-shot.sqlite &
CURRI_URL=http://127.0.0.1:8011 node docs/midterm-report/capture_screenshots.cjs
```

Playwright는 `.local/pw`(또는 `PLAYWRIGHT_MODULE`)를 쓴다. 설치 방법은 [DEVELOPMENT.md](../DEVELOPMENT.md#연구-페이지-크롤러)에 있다. 검증 도구 캡처(그림 8)는 `.local/curation_review.html`이 있을 때만 만든다.
