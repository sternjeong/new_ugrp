# Schwartz 참고 자료

사용자가 프로젝트 루트에 제공한 원본을 2026-09-06에 이동했다. 파일명만 정리했으며 원본 내용은 수정하지 않았다. 아래 해시는 이동 전후 동일함을 확인했다.

| 현재 파일 | 원래 이름 | 용도 |
|---|---|---|
| [2021-value-scales-repository.pdf](2021-value-scales-repository.pdf) | A Repository of Schwartz Value Scales with Instructions and an Introduction.pdf | 척도 선택과 시행 지침의 개요 |
| [pvq-rr-en.docx](pvq-rr-en.docx) | PVQ-RR Eng M&F.docx | 영어 남성형·여성형 각 57문항 |
| [pvq-rr-ko.docx](pvq-rr-ko.docx) | PVQ-RR Korean MF.docx | 프로젝트 제공자가 공식 번역본으로 확인한 한국어 남성형·여성형 각 57문항 |

```text
eb07b84bfc8f008cb8282b04fe064d8a1d325365b1ac383f83cdfb60e9a69623  2021-value-scales-repository.pdf
12cc29890d4576dcae7b1b963988b9af0018d5fae4c9964feb2685f910680235  pvq-rr-en.docx
7db0cd95e308780655441f944c5b68f404e1d120b35fe767203e1027973f25b9  pvq-rr-ko.docx
```

개인 사례 `fdv_sunwoo.md`는 [docs/research/fdv_sunwoo.md](../../research/fdv_sunwoo.md)로 이동했다. 이동 당시 해시는 `6931f6f2ca8979c7bb6aaf5e18040547e316be60786a5caf86a605f28a59f573`이다. 공개용 표준 데이터가 아니며 외부 공유 전 별도 검토한다.

## 출처와 해석 범위

- Repository: Shalom H. Schwartz (2021), *A Repository of Schwartz Value Scales with Instructions and an Introduction*. [공식 저장소](https://scholarworks.gvsu.edu/orpc/vol2/iss2/9/).
- 채점 키 및 중심화: Shalom H. Schwartz, *Coding and analyzing PVQ-RR data*, [저자 게시 지침](https://www.researchgate.net/publication/308166496_Coding_and_analyzing_PVQ-RR_data_instructions_for_the_revised_Portrait_Values_Questionnaire), DOI `10.13140/RG.2.2.35393.56165`. 지침은 링크로 참조하며 이 폴더의 PDF와 혼동하지 않는다.

한국어 Word의 공식 번역본 여부는 프로젝트 제공자가 확인했다. 이 폴더 자체에는 별도의 번역 승인서나 타당화 자료가 없으므로 외부 문서에 근거를 표시할 때는 확인 가능한 출처를 추가해야 한다. 상세한 제품 해석은 [FDV 설정 설계](../../research/fdv-setting-design.md)를 따른다.

Repository 본문에는 CC BY-NC-ND 3.0 표시가 있다. 이것만으로 각 첨부 설문·번역의 상업적 사용 및 재배포 허용까지 확인되었다고 보지 않는다. 현재 자료와 파생 데이터는 내부 검토용이다. 원저작자 표시를 보존하고, 서비스 공개 전 개별 자료의 사용·번안·배포 조건을 확인해야 한다.

## 추출 및 재현

프로젝트 루트에서 추가 패키지 없이 실행한다.

```bash
python3 -m scripts.import_pvq
python3 -m unittest discover -s tests -v
```

출력은 `data/processed/assessments/pvq_rr.json`이다. 두 Word 파일의 4개 형식, 총 228문항을 담는다.

- `source_sha256`로 원본을 고정한다. 파일이 바뀌면 자동으로 다른 설문을 가져오지 않고 실패한다.
- `source_text`는 문항 셀에서 배치 요소를 제외한 텍스트이고, `text`는 그 공백을 정규화한 값이다. 원본 바이트를 대신하는 필드가 아니다.
- 떠 있는 반복 머리글은 XML 구조를 통해 제외한다. 자동 문항 번호는 고정 원본의 표 행 순서를 사용한다.
- 원문의 중복 마침표·대명사 불일치 등을 수정하지 않는다. 예: 한국어 남성형 4번의 `중요하다..`, 여성형 55번의 `그에게`.
- 영어 선택지의 `Moder-ately`처럼 원본에 있는 표기는 보존한다. 화면 적용 전 별도 검토한다.

한국어 남녀 57문항을 대조하면 성별 지시어를 제외한 내용은 같다. 남성형 54번의 끝 마침표 누락만 비의미적 표기 차이로 확인했다. 서비스의 1인칭 표현은 원본을 수정하지 않고 별도 개작 데이터로 관리한다.

## 내부 채점 사용

```python
from backend.app.core.pvq import score_pvq

# 동작 확인을 위한 합성 응답이며 개인 프로필이 아니다.
result = score_pvq([4] * 57, form_id="pvq-rr-ko-male-2014")
assert result["status"] == "complete"
assert result["mrat"] == 4
assert result["values"]["self_direction_thought"]["centered"] == 0
```

입력은 문항 순서대로 정확히 57칸인 배열이다. 각 칸은 1~6 정수 또는 미응답 `None`이다. 출력은 설문 원 응답의 복사본, 출처 해시, 형식, 채점 버전, 19가치 순서, raw/centered 점수, MRAT, 누락 및 품질 점검 상태를 포함한다. `None`이 하나라도 있으면 `incomplete`이며 점수를 계산하지 않는다. 동일 응답 표식은 재확인 신호일 뿐 응답자의 성격이나 성실성을 진단하지 않는다.

이 함수는 원본에 실제로 응답했는지 인증하지 않으며, 응답 수집·동의·사용자 식별·저장·삭제는 호출 측 책임이다. 현재 HTTP API와 웹 화면에는 연결하지 않았다.
