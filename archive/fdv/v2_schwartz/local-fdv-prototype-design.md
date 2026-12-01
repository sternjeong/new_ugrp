# 로컬 FDV 제품 프로토타입 설계

**상태:** 구현 완료 · 최종 시각 검증 진행
**승인일:** 2026-09-07
**작성일:** 2026-09-06  
**목적:** 한 사용자가 로컬에서 Schwartz 기반 가치 설문부터 규칙 기반 경험 인터뷰와 최종 개인 FDV 확인까지 한 사이클을 직접 실행한다.

## 1. 배경과 성공 기준

설계 착수 당시 저장소에는 공식 자료에서 재현한 PVQ-RR 4개 형식·228문항 카탈로그와 57개 응답을 Schwartz 19가치로 채점하는 Python 모듈만 있었다. 이 명세에 따라 현재는 UI, HTTP API, 브라우저 상태, 경험 인터뷰와 통합 FDV 조립까지 구현했다.

첫 제품은 연구참여·수업·교내 활동을 고민하는 POSTECH 1~3학년 사용자의 다음 흐름을 실제로 연결한다.

```text
가치 설문 → 현재 맥락 → 개인화 경험 질문 → 사용자 확인 → 나의 FDV
```

완료 기준은 다음과 같다.

- 외부 네트워크와 별도 패키지 설치 없이 명령 하나로 실행된다.
- 직접 응답과 예시 응답 모두 시작부터 결과까지 완료할 수 있다.
- 새로고침 후 진행 상태가 복구된다.
- 설문 점수, 사용자 원문, 규칙의 후보, 사용자 확인 결과가 데이터에서 구분된다.
- 최종 결과와 JSON을 확인할 수 있다.
- 현재 10개 PVQ 테스트와 새 제품 테스트가 모두 통과한다.

## 2. 범위

### 포함

- 서비스용 한국어 1인칭 57문항과 6단계 응답.
- 기존 `score_pvq()`를 사용하는 가치 프로필 API.
- 현재 고민, 선택 종류, 관심, 선택지와 제약 입력.
- 최대 네 질문의 규칙 기반 적응형 경험 인터뷰.
- 자유서술과 구조화된 조건의 사용자 확인.
- FDV 결과 시각화, JSON 내보내기, 이어하기와 초기화.
- 데스크톱·모바일 반응형 로컬 웹 UI.

### 제외

- LLM 호출 또는 자유서술 의미의 자동 추론.
- 계정, 로그인, 쿠키 세션, 서버 저장, 데이터베이스.
- 원격 배포와 다중 사용자 운영.
- 연구실·수업·활동 추천 및 자원 매칭.
- 공식 PVQ-RR과 1인칭 개작본의 심리측정 동등성 주장.
- 이전 `legacy/v1-21d-prototype/` 코드 재사용 또는 수정.

## 3. 선택한 기술 구조

Python 표준 라이브러리 HTTP 서버와 네이티브 HTML·CSS·JavaScript 모듈을 사용한다. React/Vite와 FastAPI는 첫 실행까지 의존성 설치와 빌드 구성을 늘리므로 사용하지 않는다. 브라우저 전용 구현은 기존 Python 채점기를 JavaScript로 중복하게 되므로 사용하지 않는다.

```text
Browser
  ├── views and navigation
  ├── fdv-local-state-v1
  └── localStorage
          │ same-origin JSON
          ▼
Python HTTP server
  ├── static file server
  ├── service questionnaire loader
  ├── PVQ scorer adapter
  ├── RuleBasedInterviewEngine
  └── FDV assembler
```

서버는 요청 사이의 사용자 상태를 보유하지 않는다. 브라우저가 필요한 현재 상태를 매 요청에 보내므로 프로세스를 다시 시작해도 로컬 저장 상태에서 계속할 수 있다.

## 4. 목표 파일 구조

```text
backend/app/
├── main.py
├── http.py
├── core/
│   ├── pvq.py
│   ├── service_pvq.py
│   ├── interview.py
│   └── profile.py
└── data/
    ├── pvq_forms.py
    └── interview_questions.py

data/processed/assessments/
├── pvq_rr.json
└── pvq_rr_ko_first_person_v1.json

scripts/
└── build_service_pvq.py

frontend/
├── index.html
├── package.json
├── styles.css
└── js/
    ├── api.js
    ├── app.js
    ├── state.js
    ├── components.js
    └── views/

tests/
├── test_pvq_import.py
├── test_pvq_scoring.py
├── test_service_pvq.py
├── test_interview.py
├── test_profile.py
└── test_http.py

frontend/tests/
├── state.test.js
└── presenters.test.js
```

`main.py`는 실행 인자와 서버 생명주기만 담당한다. `http.py`는 경로·JSON 변환을 담당하고 도메인 계산은 `core/`의 순수 함수 또는 엔진에 위임한다. 프론트엔드는 화면별 모듈과 공통 상태·API·컴포넌트를 분리한다.

## 5. 서비스용 가치 설문

### 5.1 데이터 계약

공식 한국어 남성형을 출처 기준으로 삼되 원문은 수정하지 않는다. 별도 파일의 각 항목은 다음 필드를 갖는다.

```json
{
  "form_id": "pvq-rr-ko-first-person-prototype-v1",
  "instrument_label": "PVQ-RR 기반 내부 프로토타입",
  "use_status": "internal_prototype",
  "source_form_id": "pvq-rr-ko-male-2014",
  "source_sha256": "...",
  "adaptation_version": "ko-first-person-v1",
  "items": [
    {
      "id": 1,
      "source_text": "...",
      "service_text": "나는 ...을 중요하게 생각한다.",
      "adaptation_note": "subject_and_style"
    }
  ]
}
```

57개 항목의 ID, 순서와 가치 채점 키는 원문 형식과 동일하다. 원문의 중복 마침표와 누락 문장부호는 `source_text`에 보존하고 `service_text`에서만 정상화한다. 대명사와 행위 주체가 복수로 나오는 문항을 포함해 전 항목을 수동 대조한다.

### 5.2 문장과 척도

서비스 문장은 `나는 ...을 중요하게 생각한다` 형식을 기본으로 한다. 안내는 다음과 같다.

> 각 문장이 평소의 나를 얼마나 잘 설명하는지 답해 주세요.

| 값 | 응답 문구 |
|---:|---|
| 1 | 전혀 나를 설명하지 않는다 |
| 2 | 나를 설명하지 않는 편이다 |
| 3 | 나를 조금 설명한다 |
| 4 | 나를 어느 정도 설명한다 |
| 5 | 나를 잘 설명한다 |
| 6 | 나를 매우 잘 설명한다 |

서비스 adapter는 service form ID를 출처 form ID로 매핑해 기존 scorer를 호출한다. 반환 결과에는 service form ID, source form ID, 원본 해시, 개작 버전과 `internal_prototype` 상태를 기록한다. 기존 `score_pvq()`와 공식 형식 레지스트리의 의미는 변경하지 않는다.

## 6. 사용자 화면 흐름

### 6.1 시작

마케팅 페이지 없이 실제 시작 화면을 첫 화면으로 둔다. 로컬 저장, 내부 프로토타입, 비진단 목적을 짧게 표시한다. `직접 응답하기`가 기본 동작이고 `예시 응답으로 체험하기`는 명확히 demo로 표시한다.

### 6.2 가치 설문

57개 문장을 한 화면에 하나씩 보여준다. 상단에 전체 단계와 문항 진행률을 고정하고, 6개 응답을 안정된 크기의 선택 컨트롤로 제공한다. 응답 즉시 다음 문항으로 이동하되 이전 문항 수정이 가능하다. 미응답 상태로 완료할 수 없다.

### 6.3 현재 맥락

다음을 받는다.

- 선택 종류: 연구참여, 수업, 교내 활동.
- 현재 고민: 필수 자유서술.
- 고려 중인 선택지: 선택 입력.
- 관심 분야: 복수 선택과 직접 입력.
- 제약: 시간, 학업, 접근성 및 직접 입력.

관심은 `interest_profile`, 현실 조건은 `decision_context.constraints`에 저장해 가치와 섞지 않는다.

### 6.4 경험 인터뷰와 확인

한 번에 질문 하나만 보여준다. 질문에 자유서술한 다음 같은 화면에서 관련 구조화 조건을 선택하고 `확정`, `보류`, `건너뛰기` 중 하나로 처리한다. 최대 네 슬롯을 마치면 확인 화면으로 이동한다.

### 6.5 최종 확인

확인된 조건으로 `나는 ...할 때 ...하면 몰입한다` 형태의 편집 가능한 자기서술을 조합한다. 사용자가 문장을 승인한 경우에만 `personal_context`에 저장한다.

구조화 조건을 선택했다는 사실은 `experience_preferences`의 확인이지 Schwartz 가치 해석의 확인은 아니다. 질문 대상 가치와 경험 근거를 연결한 비기술적 설명을 별도로 보여주고, 사용자가 이를 승인한 경우에만 `contextual_value_profile.active`에 넣는다. 승인하지 않으면 `candidate` 또는 `unresolved`로 남긴다. 가치 점수는 이 화면에서 직접 수정하지 않으며 설문 응답으로 돌아가 재채점해야 한다.

### 6.6 나의 FDV

다음 순서로 보여준다.

- 상대적으로 두드러진 가치와 해석 제한.
- 중심 0을 기준으로 한 19가치 발산형 막대.
- 관심 분야와 현재 선택 맥락.
- 확인된 몰입·회피 조건.
- 승인한 자기서술과 연결된 경험 원문.
- 가치 긴장과 미해결 항목.
- JSON 내보내기와 전체 초기화.

## 7. 규칙 기반 질문 엔진

### 7.1 계약

```text
next_question(
  value_profile,
  decision_context,
  interest_profile,
  confirmed_preferences,
  evidence,
  asked_question_ids
) -> question | interview_complete
```

질문은 다음 필드를 반환한다.

```text
question_id
slot
prompt
target_values
confirmation_groups
selection_reason
```

`selection_reason`과 `target_values`는 내부 상태와 JSON에만 쓰고 질문 화면에는 표시하지 않는다.

### 7.2 네 질문 슬롯

| 순서 | 슬롯 | 규칙 |
|---:|---|---|
| 1 | `positive_peak` | 가치명을 드러내지 않는 최근 긍정 경험 질문 |
| 2 | `value_in_context` | 현재 선택과 연결되고 상대순위가 높지만 근거가 없는 가치 |
| 3 | `tension_or_gap` | 큐레이션된 긴장 후보가 있으면 trade-off, 없으면 다음 근거 공백 |
| 4 | `counterexample` | 앞에서 확인한 조건이 성립하지 않았던 반례 |

값의 크기는 모집단 비교가 아니라 개인 내 순위로만 사용한다. 질문 은행은 중립 질문, 19가치별 경험 질문, 큐레이션된 긴장 질문과 반례 질문을 가진다. 동점은 `VALUE_ITEMS`의 고정 순서로 처리한다. 이미 물은 질문을 제외하고 후보가 없으면 일반 경험 질문을 사용한다.

긴장 후보는 자율성·새로움과 예측 가능성, 개인 성취·영향력과 돌봄·공정성처럼 실제 선택에서 함께 만족하기 어려울 수 있는 조건을 탐색하기 위한 것이다. 두 가치가 공존할 수 없다고 단정하거나 심리적 모순으로 표시하지 않는다.

### 7.3 구조화 확인 어휘

- 과업: 문제 정의, 방법 선택, 실행·제작, 분석, 실험, 설명·소통.
- 작업 조건: 목표 주도권, 방법 자율성, 불확실성, 지도 접근성, 협업 의존도, 피드백 주기, 결과 가시성.
- 보상: 배움, 숙련, 성취, 영향, 인정, 관계, 안정, 즐거움.
- 반례: 몰입을 깨거나 다시 선택하지 않게 만드는 조건.

자유서술을 규칙으로 해석하지 않는다. 사용자가 직접 선택하고 `confirmed`로 처리한 항목만 프로필의 확정 영역에 들어간다.

## 8. 상태와 데이터 모델

브라우저 저장 키는 `fdv-prototype-state-v1`로 고정한다.

```text
schema_version
mode: self | demo
stage
survey_responses[57]
value_profile
interest_profile
decision_context
asked_question_ids
interview_answers
confirmed_preferences
personal_context
final_fdv
updated_at
```

저장할 때마다 전체 객체를 스키마 검증한다. 버전 불일치나 손상된 JSON은 조용히 보정하지 않는다. 사용자가 초기화를 승인하기 전까지 원문 값을 덮어쓰지 않는다.

최종 `fdv-profile-v1`은 다음 영역을 분리한다.

- `value_profile`: 원 응답, raw, MRAT, centered, 형식·채점 버전과 품질 표식.
- `interest_profile`: 사용자가 직접 선택·입력한 관심.
- `decision_context`: 현재 고민, 선택 종류·선택지와 제약.
- `contextual_value_profile`: 별도 설명을 사용자가 승인한 활성 가치와 아직 확인되지 않은 긴장 후보.
- `experience_preferences`: 확인된 과업·작업 조건·보상·회피 조건.
- `personal_context`: 사용자가 편집하고 승인한 자기서술.
- `evidence`: 질문 ID, 자유서술 원문, 구조화 선택과 확인 상태.
- `unresolved`: 보류·건너뛰기·미확인 후보.

모든 확정 항목은 하나 이상의 `evidence_ids`를 가져야 한다.

## 9. HTTP API

모든 API는 동일 origin의 `/api/` 아래 JSON을 사용한다.

### `GET /api/questionnaire`

서비스 형식 메타데이터, 안내, 6개 응답과 57개 문항을 반환한다. 원문은 UI 응답에 포함하지 않고 서버 검증과 결과 provenance에만 사용한다.

### `POST /api/value-profile`

입력은 service form ID와 57칸 응답 배열이다. service adapter가 출처 form을 이용해 채점하고 provenance가 포함된 `value_profile`을 반환한다. 미응답은 `incomplete`, 형식·범위 오류는 `400 invalid_request`다.

### `POST /api/interview/next`

service form ID와 설문 응답, 현재 관심·결정 맥락, 확인된 조건, 근거와 질문 이력을 입력받는다. 서버는 요청의 설문 응답을 매번 다시 채점한 뒤 다음 질문 하나 또는 `interview_complete`를 반환한다. 클라이언트가 저장한 점수 객체는 입력으로 받거나 신뢰하지 않는다.

### `POST /api/fdv`

service form ID와 설문 응답을 포함한 전체 snapshot을 검증하고 서버에서 가치 점수를 다시 계산한 뒤, 확정 항목만 포함한 `fdv-profile-v1`을 반환한다. 근거 없는 확정 항목, 알 수 없는 어휘 ID와 승인되지 않은 자기서술은 거부한다.

API 오류는 다음 형식으로 통일한다.

```json
{
  "error": {
    "code": "invalid_request",
    "message": "사용자에게 보여줄 한국어 메시지",
    "fields": ["survey_responses.4"]
  }
}
```

## 10. 시각·상호작용 원칙

운영 도구처럼 조용하고 집중 가능한 화면을 사용한다. 흰색·밝은 회색 바탕, 짙은 중립색 본문에 녹색을 진행·확정 강조색으로 두고 노랑은 보류, 적색은 오류에만 사용한다. 단일 색조로 화면 전체를 채우지 않는다.

- 데스크톱 본문은 읽기 좋은 최대 너비를 갖고 모바일에서는 화면 폭을 사용한다.
- 상단 진행 영역은 고정 높이를 유지해 문항 변경 시 레이아웃이 흔들리지 않는다.
- 카드 중첩 없이 화면 섹션과 실제 선택 항목만 구분한다.
- 설문 응답과 주요 버튼은 모바일에서도 최소 44px 터치 영역을 갖는다.
- 색상만으로 선택·오류·상태를 구분하지 않는다.
- 결과의 19가치 차트는 중심 0을 명시하고 음수를 부정적 가치로 표현하지 않는다.
- 긴 문항, 직접 입력, 오류 문구가 컨테이너 밖으로 넘치거나 다른 요소를 가리지 않게 한다.

## 11. 오류와 복구

- 미응답 설문은 채점하지 않고 첫 미응답으로 이동한다.
- `uniform_responses`는 결과를 유지하되 검토 안내를 표시한다.
- 질문의 보류·건너뛰기는 `unresolved`에 남긴다.
- 질문 후보가 없으면 검토된 일반 질문으로 대체한다.
- 서버 요청 실패 시 현재 브라우저 입력을 유지하고 재시도를 제공한다.
- 로컬 저장이 손상되거나 버전이 다르면 자동 변환하지 않고 초기화 여부를 묻는다.
- demo 결과는 모든 화면과 JSON에 `mode: demo`로 표시한다.
- 초기화는 확인 뒤 해당 localStorage 키만 삭제한다.
- 예상하지 못한 서버 오류는 내부 예외 내용을 노출하지 않는 `500 internal_error`로 반환한다.

## 12. 테스트와 검증

### Python 단위 테스트

- 서비스 형식이 정확히 57개이며 각 source ID와 source text가 현재 카탈로그와 일치한다.
- 서비스 문장이 비어 있지 않고 성별 지시어와 원문 문장부호 오류를 노출하지 않는다.
- service adapter 결과가 같은 응답의 출처 scorer 점수와 동일하다.
- 네 질문 슬롯, 동점, 긴장 후보, 근거 공백, fallback과 중복 방지가 결정적이다.
- 미확인·보류 항목은 확정 프로필에 들어가지 않는다.
- 확정 프로필 항목은 실제 근거 ID를 가진다.
- API 정상·불완전·잘못된 JSON·알 수 없는 경로·내부 오류 응답을 검증한다.

### 브라우저 검증

- 직접 응답과 demo 흐름이 모두 결과에 도달한다.
- 뒤로 이동해 응답을 바꾸면 점수와 후속 결과가 다시 계산된다.
- 새로고침 후 같은 단계와 입력이 복구된다.
- JSON 내보내기와 초기화가 동작한다.
- 데스크톱과 모바일 viewport에서 텍스트 겹침, 가로 overflow와 주요 동작 실패가 없다.
- 개발자 콘솔 오류와 실패한 네트워크 요청이 없다.

### 완료 명령

```bash
python3 -m scripts.import_pvq
.venv/bin/python -m unittest discover -s tests -v
python3 -m backend.app.main
```

서버는 기본적으로 loopback에 바인딩하고 host·port 인자를 제공한다. Codespaces에서 브라우저 확인이 필요하면 명시적으로 `0.0.0.0`에 바인딩한 뒤 비공개 전달 포트를 사용한다.

## 13. 개인정보와 해석 경계

- 모든 사용자 데이터는 브라우저 localStorage와 사용자가 직접 내려받은 JSON에만 남는다.
- 외부 네트워크 요청과 분석 도구를 사용하지 않는다.
- 결과는 진단, 사람 유형, 진로의 정답이나 모집단 백분위가 아니다.
- 중심화 점수의 음수는 사용자의 전체 응답 평균보다 상대적으로 낮다는 뜻이다.
- 개작 형식의 사용·번안·재배포 조건 확인 전에는 로컬 내부 검토 범위를 넘지 않는다.
- 추천팀 전달과 실제 학생 파일럿은 별도 승인과 개인정보·연구 윤리 검토 뒤 진행한다.

## 14. 이후 LLM 전환

`LLMInterviewEngine`은 `RuleBasedInterviewEngine`과 같은 입력·출력 계약을 구현한다. LLM은 질문 후보와 근거 구조를 생성할 수 있지만 PVQ 점수를 변경할 수 없다. LLM 출력도 사용자 확인 전에는 `candidate`이며 자유서술 원문, 모델 해석과 확인 상태를 분리한다.

첫 제품의 규칙 엔진 결과를 기준선으로 보존해, LLM 전환 후 질문 적합성, 새로운 정보량, 사용자 부담과 재현성 차이를 비교한다.
