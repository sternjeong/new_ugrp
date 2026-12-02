# 서비스 코드 작업의 기본 맥락

현재 서비스 골격은 저장소 루트의 `curri/`(코드), `data/`(앱 데이터), `tests/`, `tools/`다. `data/raw/`는 앱 변환 전 원자료, `experiments/`는 앱에 반영하지 않은 실험, `archive/legacy_demo/`는 이전 정적 데모다. 2026-10-08에 기존 `2026-UGRP-sunwoo/` 폴더 내용을 루트로 옮겼다.

코드 작업을 시작할 때 `docs/analysis/SERVICE_CODEBASE_ANALYSIS.md`를 먼저 읽고, 작업과 관련된 `docs/product/PRODUCT_PLAN.md` 및 실제 구현을 확인한다. 최신 사용자 지시는 기존 분석과 기획보다 우선한다.

분석 문서는 현재 제품 흐름, 화면·API·데이터·저장 책임, 구현된 기능과 후속 기능, 설문과 앱의 차이를 정리한다. 제품 정책이나 구조가 바뀌면 해당 문서도 갱신한다.

연구실·교과목·논문 데이터 및 추천 작업에서는 `docs/analysis/RECOMMENDATION_DATASET_ANALYSIS.md`도 읽는다. 새 원자료와 앱 변환자료의 대응, 복합 과목 코드, 논문 출처·연구실 연결과 원문/추론 구분을 확인한다.

논문과 교수의 연결을 고치거나 논문·연구실 프로필 데이터를 다시 만들 때는 `docs/analysis/PAPER_ATTRIBUTION_REVIEW.md`의 절차를 따른다. 저자 프로필에 붙어 있다는 것만으로 본인 논문으로 쓰지 않는다. 판정은 근거와 함께 `data/sunwoo/curation/lab_overrides.json`에 적고 `python3 tools/paper_attribution.py apply <연구실 ID>`로 반영하며, 작업 뒤 `python3 tools/paper_attribution.py check`가 통과해야 한다. 새로 만난 사례는 `data/sunwoo/curation/CASES.md`에 선례로 남긴다.

# 디자인 작업의 기준

"디자인 시스템"은 `docs/design-system/` 폴더를 뜻한다(같은 내용의 디자인 시스템 페이지 주소가 그 README 맨 위에 있다). 로고, 앱 아이콘, 로딩 표시, 색·글자·간격·모서리 값은 `docs/design-system/README.md`와 `components/`를 따른다. `curri/static/styles.css`의 `:root`와 `curri/static/brand/`의 아이콘 파일은 이 폴더와 같아야 하고, `tests/test_design_system.py`가 있는 브랜치에서는 그 테스트가 확인한다. 한쪽을 고치면 다른 쪽과 디자인 시스템 페이지도 함께 맞춘다.

`docs/product/DESIGN_GUIDE.md`는 디자인 시스템이 아니다. 규칙을 그렇게 정한 이유와 문구 전후 기록이다. 2026-11-17 로고(지그재그 3, 검은고딕 "분커리")의 문서·파일 `docs/brand/`와 생성 도구 `tools/build_logo.py`는 2026-12-02에 지웠다(커밋 `becd693`까지의 git 이력에 있다). 옛 로고를 다시 만들거나 쓰지 않는다. `docs/brand/instagram/`은 옛 로고로 만든 인스타그램 키트의 결과물로 남아 있다(그 폴더의 `render.cjs`는 지운 로고 파일을 읽으므로 그대로는 다시 돌릴 수 없다). 내용이 서로 다르면 `docs/design-system/`을 따른다.

사용자가 문서나 기준을 이름으로만 말하면("디자인 시스템", "그 문서") 경로를 짐작하지 않는다. 모든 워크트리(`git worktree list`)에서 커밋되지 않은 파일까지 이름으로 찾고, 저장소 밖에 같은 이름의 페이지가 있는지도 확인한다. 후보가 둘 이상이거나 확실하지 않으면 무엇을 기준으로 삼았는지 작업 전에 밝히고, 보고의 첫 줄에도 적는다.
