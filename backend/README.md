# Current Backend Modules

현재 backend는 HTTP 애플리케이션이 아니라 PVQ-RR 측정 기반만 제공한다.

## Modules

- `app/data/pvq_forms.py`: 서비스가 받아들일 수 있는 4개 설문 형식, 언어와 고정 원본 SHA-256을 등록한다.
- `app/core/pvq.py`: 한 형식의 문항 순서대로 된 57개 응답을 검증하고 Schwartz 19가치 점수를 계산한다.

`score_pvq(responses, form_id=...)`의 `responses`는 정확히 57칸인 배열이며 각 값은 1~6 정수 또는 `None`이다. 누락이 있으면 결과 상태는 `incomplete`이고 점수를 만들지 않는다. 응답이 완전하면 가치별 3문항 평균인 `raw`, 전체 응답 평균 `mrat`, `raw - mrat`인 `centered`를 반환한다.

현재 FastAPI 진입점, router, 세션 저장소 또는 HTTP API는 없다. 이전 웹 backend는 `legacy/v1-21d-prototype/backend/`에 참고용으로 보존되어 있다.
