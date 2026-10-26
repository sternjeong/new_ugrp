# 연구실 정제본 만들기 (형식 통일)

[정제 계획](2026-10-15-data-curation.md) 4절 5단계(정제본 생성과 데이터 README 갱신)의 계획이다. 사람 검증(365건)이 끝났으므로, 원본과 검증 결과를 합쳐 앱·추천·논문 선정이 바로 읽을 수 있는 한 파일을 만든다.

## 1. 원칙

- **원본은 고치지 않는다(데이터 README G-05).** `final_labs.jsonl`·`advisors.jsonl`은 그대로 두고, `tools/build_labs.py`가 둘을 읽어 `data/labs.jsonl`을 만든다. 다시 실행하면 같은 결과가 나온다.
- **의미 있는 정보를 지우지 않는다.** 형식을 바꾼 값은 원래 값을 `raw`로 함께 남긴다. 지우는 것은 의미가 없는 것뿐이다: 세션 ID 같은 URL 군더더기(`PHPSESSID`, `authuser`), 줄 끝 공백, 3줄 이상 빈 줄, 폭 없는 공백 문자, 항상 비어 있는 검토용 칸.
- **지어내지 않는다(사례집 R-12).** 약자의 풀네임은 이름이나 사이트 글에 실제로 있을 때만 쓴다. 약자만 있는 이름은 글에서 찾은 후보를 목록으로 보여 주고, 사람이 정하면 `data/curation/lab_overrides.json`에 적는다(이름을 확인한 사이트 `source`와 이유 `why`를 함께).
- **자동으로 바꾼 것은 모두 보고서에 남긴다.** `data/curation/normalize_report.json`에 바뀐 이름·분야와 사람이 볼 것을 적는다.

## 2. 정한 형식

| 항목 | 형식 | 예 |
|---|---|---|
| 연구실 영문 이름 | `풀네임 (약자)`. 약자 뒤의 `Lab`·`Group`은 풀네임과 약자 양쪽에 붙인다. `Lab.`은 `Lab`으로 | `Programming Languages (PL) Lab` → `Programming Languages Lab (PL Lab)`, `SMART(Sustainable Materials & …) Lab` → `Sustainable Materials & … Lab (SMART Lab)`, `Statistics and Data Science / SDS / Lab.` → `Statistics and Data Science Lab (SDS Lab)` |
| 약자가 아닌 괄호 | 별칭(`alias`)으로 나눈다 | `Data Systems Lab (Big Data Lab)` |
| 전부 대문자인 이름 | 세 단어 이상이면 첫 글자만 대문자. 두 단어 이하는 약자일 수 있어 `LAB`→`Lab`만 바꾸고 보고서에 올린다 | `LEE RESEARCH GROUP` → `Lee Research Group`, `MAGIC LAB` → `MAGIC Lab` |
| 표시 이름 `lab.name` | 한글 이름이 있으면 한글, 없으면 영문 풀네임. 약자가 있으면 뒤에 `(약자)` | `기계학습 연구실 (ML Lab)`, `인공 복합 산화물 연구실 (ACOL)` |
| 학과 이름 | 학교 공식 명칭(사례집 A-14) | `인문사회과학부` → `인문사회학부` |
| 연구 분야 | 앞의 글머리표·번호, 끝의 마침표를 뗀다. `영문 (한글)`이면 두 언어로도 나눈다. 끝이 `:`인 줄은 소제목(`heading`), 긴 문장은 `sentence`로 표시한다. 전부 대문자인 여러 단어는 첫 글자만 대문자 | `•Tissue development` → `Tissue development`, `Regenerative Medicine (재생의학)` → en·ko |
| URL | 앞뒤 공백, 세션·로그인 군더더기 매개변수를 뗀다. `http`→`https`는 바꾸지 않는다(안 열리는 사이트가 있다) | `…?PHPSESSID=…` |
| 결측 | 문자열·객체는 `null`, 목록은 `[]`, 참거짓은 `false`. 모든 레코드가 같은 키를 같은 순서로 가진다(G-02) | |
| 본문 | 줄바꿈 `\n`, 줄 끝 공백·3줄 이상 빈 줄·폭 없는 문자 제거. 내용은 그대로 | |

## 3. 정제본 스키마 (`data/labs.jsonl`, 1줄 = 교수·연구실 기록 1건)

365건을 모두 담는다(추천 제외도 이유와 함께 남긴다). 쓰는 쪽은 `recommendable`로 거른다. 필드 설명은 데이터 README 4절 뒤에 추가한다.

```
id, kind(professor|lab_only), status(verified|excluded), recommendable, exclusion{kind, of}
professor{name_ko, name_en, position, departments[], researcher_id, in_researcher_db}   # 이메일은 넣지 않는다(G-06)
lab{name, name_ko, name_en, acronym, alias, raw{name, name_ko, name_en, url}, url, link_kind, url_status,
    extra_links[], group, mates[], centers[]}
intro{text, chars, source_url, source_kind, is_image, image_page_urls[], noise[]}
research_areas[{name, name_en, name_ko, kind, raw}], research_areas_none
openalex{author_ids[], status, profile_flags[]}   # profile_flags: 사례집 D-10 검사 결과
scholar_url, note
review{by, at, seconds_spent, queue_generated_at, intro_blocks[], duplicate}
```

## 4. 순서

- [x] 1. `tools/normalize.py`(이름·분야·URL·본문 규칙)와 단위 테스트
- [x] 2. `tools/build_labs.py` → `data/labs.jsonl`, `data/curation/normalize_report.json`
- [x] 3. 보고서의 사람 확인 목록(약자만 있는 이름, 애매한 대문자 이름, 규칙에 맞지 않는 괄호)을 정하고 `lab_overrides.json`에 반영(2026-10-25, 14곳). 사용자 기준: ① 사이트에 풀네임이 있으면 그대로 병기 ② 못 찾으면 약자 그대로 ③ 그 밖에는 정보를 잃지 않게 모두 남김(사례집 A-15). 사이트를 확인하다 잘못된 링크 2곳(모상우: 다른 학교 연구실, 서영주: `http` 404)도 같은 파일의 `url`로 바로잡았다(A-16)
- [x] 4. 데이터 README에 정제본 절과 변경 기록 추가, 사례집에 새 사례 추가

## 5. 이어서 한 일

- [x] OpenAlex 프로필 검증(2026-10-26): 다시 확인 후보 31개만이 아니라 확인 완료 프로필 351개 전부를 학교 연구자 검색 논문 목록(`final_labs.professor_papers`)과 제목으로 대조했다(`tools/match_openalex_papers.py`, 사례집 D-11). 25곳을 `lab_overrides.json`으로 고쳐 프로필 338개 중 290개가 본인 확인됐다. 규칙으로 못 정한 5곳은 결과 파일의 `review`에 있다
- [x] 논문 선정 v2(2026-10-26): [논문 선정 v2](2026-10-26-paper-selection-v2.md) → `data/papers.jsonl`
