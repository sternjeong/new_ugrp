# 프로젝트 작업 지침

## 언어와 보안

- 사용자 설명과 프로젝트 문서는 한국어로 작성한다.
- 코드 식별자는 영어를 사용한다. 주석은 필요한 경우에만 간결하게 작성한다.
- API 키와 개인 비밀정보는 `.env`에만 두고 문서, 코드, 로그에 기록하지 않는다.

## 현재 기준

- FDV 설계의 단일 기준 문서(SSOT)는 `docs/research/fdv-setting-design.md`다.
- FDV 설계·문항·구현에 관한 답변을 마칠 때마다 SSOT의 결정, 진행 현황, 다음 작업과 변경 기록을 최신화한다.
- 현재 핵심 코드는 `backend/app/core/pvq.py`, `backend/app/data/pvq_forms.py`, `scripts/import_pvq.py`다.
- 제공 원본은 `docs/references/schwartz/`, 생성 카탈로그는 `data/processed/assessments/pvq_rr.json`에 둔다.
- 테스트는 `tests/`에 둔다.

## 모델 경계

- PVQ-RR 응답에서 계산한 Schwartz 19가치 점수는 LLM이나 대화 결과로 변경하지 않는다.
- 관심, 개인 맥락, 현재 고민, 경험 선호, 근거와 제약은 `value_profile`과 분리한다.
- LLM 해석은 후보와 근거를 남기고 사용자 확인 전에는 확정 정보로 취급하지 않는다.
- 중심화 점수를 확률, 백분위, 진단 또는 고정된 사람 유형으로 표현하지 않는다.

## Legacy 정책

- `legacy/v1-21d-prototype/`은 실행·유지보수를 보장하지 않는 참고용 아카이브다.
- 명시적으로 과거 버전을 조사하라는 요청이 없으면 legacy 파일을 수정하거나 활성 설계의 근거로 사용하지 않는다.
- 현재 코드에서 legacy 모듈을 import하지 않는다.

## 검증

```bash
python3 -m scripts.import_pvq
.venv/bin/python -m unittest discover -s tests -v
git diff --check
```
