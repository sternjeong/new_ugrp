# 팀 공유 문서

팀원에게 나눠 주는 문서를 모으는 곳이다. 저장소를 열지 않는 팀원도 읽을 수 있게 **PDF**로 만들어 둔다.

- `docs/team/<이름>.pdf` — 공유본. 이 파일을 메신저·드라이브에 올린다. 직접 고치지 않는다.
- `docs/team/src/<이름>.html` — 원본. 내용은 여기서 고치고 PDF를 다시 만든다.

```bash
node tools/build_team_docs.cjs            # src/의 모든 문서를 PDF로
node tools/build_team_docs.cjs <이름>     # 한 문서만
```

Playwright는 크롤러와 같은 것(`.local/pw`)을 쓴다. 설치 방법은 [DEVELOPMENT.md](../DEVELOPMENT.md)의 "연구실 데이터 정제" 절에 있다.

## 원칙

- 원본은 A4 인쇄용 HTML 한 파일로 쓴다. 색·글꼴은 [DESIGN.md](../../DESIGN.md) 토큰을 쓰고, Pretendard는 빌드 스크립트가 넣는다.
- 첫 장에 기준일, 한눈에 보는 요약, 핵심 숫자를 둔다. 숫자는 저장소 파일에서 센 값만 쓰고, 근거 문서(계획·사례집)를 적는다.
- 내용이 바뀌면 원본을 고치고 PDF를 다시 만들어 함께 커밋한다. 지난 판이 필요하면 git 기록에서 꺼낸다.
- 새 문서를 추가하면 아래 목록과 `docs/repo-map.json`에 적는다.

## 문서

| 문서 | 내용 | 기준일 |
|---|---|---|
| [연구실 데이터 수집 과정](lab-data-collection.pdf) | 기존 크롤링 데이터의 오류 진단 → 원인 9가지 → 사람 정답 20명과 사례집 → 크롤러 v2 → 전체 실행 중 고친 오류 → 정리 → 사람 검증(팀 병렬)과 98명 결과 → 견고한 크롤러 요구사항 15개, 실행 명령 부록. 원본 [src/lab-data-collection.html](src/lab-data-collection.html) | 2026-10-17 |
| [연구실 데이터 정제 결과](lab-data-curation-result.pdf) | 사람 검증 365건의 결론: 확인 완료 307·추천 제외 58, 확인 완료 연구실에 담긴 것(링크·연구소개·분야·OpenAlex, 연구자 DB 대조로 고친 프로필 25곳, 대표 논문), 추천 제외 이유, 열흘 과정, 정한 규칙 5개, 데이터 위치, 남은 일. 원본 [src/lab-data-curation-result.html](src/lab-data-curation-result.html), 같은 내용의 공유 페이지는 [문서 지도](../README.md)의 외부 페이지 목록 | 2026-10-25 |
