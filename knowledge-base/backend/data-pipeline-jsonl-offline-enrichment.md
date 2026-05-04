# 데이터 파이프라인 설계 — JSONL과 오프라인 전처리

**도메인**: backend
**작성일**: 2026-05-04 10:13
**최근 수정**: 2026-05-04 10:13
**버전**: v1

---

## 문제 상황

491개 POSTECH 강의와 80개 연구실 데이터를 API 서버가 매 요청마다 원시 마크다운/CSV에서 파싱하면 속도가 느리고 로직이 복잡해진다. 또한 원시 데이터에는 ML 매칭에 필요한 도메인 태그와 FDV 프로파일이 없어 런타임에 계산하면 부담이 크다. 이를 효율적으로 처리하는 구조가 필요했다.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| JSONL (JSON Lines) 형식 | 각 줄이 독립적인 JSON 객체인 텍스트 파일. 대용량 레코드 스트리밍에 적합하고, 줄 단위로 읽으므로 메모리를 아낀다. |
| 오프라인 전처리(Offline Enrichment) | 원시 데이터에서 계산 비용이 큰 작업(도메인 분류, FDV 생성)을 미리 수행해 결과를 저장해두는 패턴. 서버 시작 시 파일만 로드하면 된다. |
| 인메모리 캐싱 | 모듈 레벨 전역변수(`_cache`)를 사용해 파일을 최초 1회만 읽고 이후 요청은 메모리에서 반환하는 패턴. |
| Fallback 데이터 | 실제 데이터 파일이 없을 때 서버가 완전히 깨지지 않도록 최소한의 더미 레코드를 반환하는 방어 코드. |

---

## 핵심 용어

- **JSONL (JSON Lines)**: 텍스트 파일의 각 줄이 하나의 JSON 객체인 형식. 줄 단위로 읽을 수 있어 대용량 데이터에 편리하다.
- **오프라인 전처리**: 서버 실행 전에 미리 계산이 복잡한 작업을 완료해 결과를 파일로 저장해두는 방식. 서버는 저장된 파일만 읽으면 된다.
- **인메모리 캐싱**: 한 번 읽은 데이터를 메모리(변수)에 보관해두고 이후 요청에서는 파일을 다시 읽지 않는 최적화 기법.

---

## 상세 설명

데이터 파이프라인은 역할을 두 계층으로 분리하는 것이 핵심이다. 첫 번째는 `scripts/enrich_postech_data.py` — 개발자가 수동으로 실행하는 전처리 스크립트다. 원시 데이터를 읽어 도메인 분류와 FDV 계산을 수행하고, 결과를 `data/processed/postech/courses.jsonl`과 `labs.jsonl`에 저장한다. 이 파일들은 git에 커밋되어 "계산된 사실"로 취급된다.

두 번째 계층은 `backend/app/core/data_loader.py` — FastAPI 서버가 시작할 때 이 파일들을 로드해 메모리에 캐싱한다. 이후 모든 매칭 요청은 메모리에서 처리되므로 I/O 없이 빠르게 응답할 수 있다.

JSONL은 JSON 배열보다 이 패턴에 적합하다. JSON 배열은 전체를 읽어야 파싱이 시작되지만, JSONL은 줄 단위로 스트리밍 처리가 가능하다. 또한 새 레코드를 추가할 때 파일 전체를 재작성할 필요 없이 append만 하면 된다.

폴더 구조도 중요하다: `data/raw/`(원시 데이터, 읽기전용), `data/processed/`(전처리 완료, 서버가 소비), `scripts/`(전처리 실행 스크립트)로 명확히 분리하면 각 계층의 역할이 분명해진다.

---

## 코드 예제

```python
# data_loader.py — 파일 로드 + 인메모리 캐싱
from pathlib import Path
from typing import List, Dict
import json

_REPO_ROOT = Path(__file__).parent.parent.parent.parent  # backend/app/core → repo root
_COURSES_FILE = _REPO_ROOT / "data/processed/postech/courses.jsonl"
_LABS_FILE = _REPO_ROOT / "data/processed/postech/labs.jsonl"

_cache: List[Dict] | None = None

def get_resources() -> List[Dict]:
    global _cache
    if _cache is not None:
        return _cache  # 캐시 히트: 파일 I/O 없음
    courses = _load_jsonl(_COURSES_FILE)
    labs = _load_jsonl(_LABS_FILE)
    _cache = courses + labs
    return _cache

def _load_jsonl(path: Path) -> List[Dict]:
    records = []
    if not path.exists():
        print(f"⚠️  Data file not found: {path}")
        return records
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records
```

```python
# enrich_postech_data.py — 전처리 스크립트 핵심 구조
def text_to_l2(text: str) -> list[str]:
    """키워드 매칭으로 L2 도메인 태그 반환."""
    text_lower = text.lower()
    matched = []
    for keywords, domain_key in KEYWORD_L2:
        if any(kw in text_lower for kw in keywords):
            matched.append(domain_key)
    return matched if matched else ["theory_cs"]  # fallback

def avg_fdv(domains: list[str]) -> dict:
    """여러 L2 도메인의 FDV를 평균낸다."""
    profiles = [L2_FDV[d] for d in domains if d in L2_FDV]
    if not profiles:
        return L2_FDV["theory_cs"]
    avg = {}
    for dim_key in profiles[0]:                     # maslow, riasec, sdt, career_anchors
        avg[dim_key] = {}
        for sub_key in profiles[0][dim_key]:
            avg[dim_key][sub_key] = sum(p[dim_key][sub_key] for p in profiles) / len(profiles)
    return avg
```

---

## 실전 팁

- 전처리 스크립트를 바꿀 때마다 `python scripts/enrich_postech_data.py`를 다시 실행하고, 생성된 JSONL을 git에 함께 커밋해야 서버 배포 시 최신 데이터가 보장된다.
- Path(__file__).parent를 여러 번 쓰면 파일 위치가 바뀔 때 깨질 수 있다. 가능하면 프로젝트 루트를 상수로 정의하거나 환경 변수로 주입하는 것이 더 안전하다.
- JSONL 검증: `head -n 1 file.jsonl | python3 -m json.tool`로 첫 줄만 파싱해서 형식을 확인할 수 있다. `cat file.jsonl | python3 -m json.tool`은 여러 줄을 한꺼번에 넣으면 'Extra data' 에러가 나므로 줄 단위로 검증해야 한다.
- 레코드 수가 수천 개를 넘어가면 SQLite나 PostgreSQL로 이전을 고려할 시점이다. JSONL은 수백~수천 개 레코드에 적합한 '가벼운' 선택지다.

---

## 참고 링크

- (없음)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-04 10:13 | 초기 작성 |

---

## 다음 단계

데이터가 더 자주 업데이트된다면 CI/CD 파이프라인에 전처리 스크립트 자동 실행을 추가하거나, 관리자 API 엔드포인트로 캐시를 무효화하는 기능을 고려할 수 있다.
