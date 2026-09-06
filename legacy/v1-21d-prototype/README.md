# FDV 21차원 프로토타입 아카이브

**동결일:** 2026-09-06  
**상태:** `reference-only`

이 디렉터리는 Schwartz 기반 현 프로토타입 이전에 개발한 FDV 웹 프로토타입을 보존한다. 코드를 유지보수하거나 실행 환경과 의존성을 복구하는 공간이 아니며, 현재 제품 코드에서 이 디렉터리를 import해서는 안 된다.

## 이전 모델

이 프로토타입은 다음 네 이론에서 가져온 총 21개 차원을 하나의 FDV 벡터로 사용했다.

- Maslow 욕구 4차원
- RIASEC 흥미 6차원
- Self-Determination Theory 3차원
- Career Anchors 8차원

이 21차원 값과 여기 포함된 자원별 `fdv_profile`은 현재 Schwartz 19가치 점수와 호환되지 않는다.

## 보존 내용

| 경로 | 내용 |
|---|---|
| `frontend/` | 이전 React 사용자 흐름과 리포트 화면 |
| `backend/` | 이전 FastAPI, 인터뷰, 21차원 업데이트와 매칭 코드 |
| `data/` | 이전 21차원 값이 포함된 POSTECH 파생 데이터와 임베딩 경로 |
| `scripts/` | 이전 자원 데이터 생성 스크립트 |
| `docs/` | 이전 계획, 일지, 전환 전 프로젝트 요약 |
| `knowledge-base/` | 이전 프로토타입의 지식 자료 |
| `mcp-servers/` | 이전 개발 보조 MCP 서버 |
| `config/` | 이전 Claude, Continue, VS Code, devcontainer 설정 |
| `PRODUCT_README.md` | 이동 전 제품 README |
| `RUNNING.md` | 이동 전 실행 기록 |

로컬 `backend/.env`는 비밀정보 보호를 위해 이 아카이브에 복사하지 않았다. 프론트엔드의 로컬 의존성과 빌드 산출물은 폴더와 함께 이동했을 수 있으나 Git 추적 대상으로 추가하지 않는다.

현재 작업은 [저장소 루트](../..)와 [FDV 설계 SSOT](../../docs/research/fdv-setting-design.md)를 기준으로 한다.
