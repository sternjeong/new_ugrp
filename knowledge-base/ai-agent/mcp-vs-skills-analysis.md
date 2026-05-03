# MCP vs Skills 비교 분석

**도메인**: ai-agent
**작성일**: 2026-05-03 06:24
**최근 수정**: 2026-05-03 06:24
**버전**: v1

---

## 문제 상황

에이전트의 기능을 확장할 때 MCP와 Skills를 어떻게 구분해서 사용해야 하는지 명확하지 않았음. 둘 다 에이전트의 기능을 확장하는 것처럼 보였지만, 실제로는 다른 문제를 해결하는 도구여서 언제 어떤 것을 써야 하는지 판단이 필요했음.

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| Integration (통합 방식) | MCP는 클라이언트-서버 프로토콜로 N개의 에이전트를 M개의 백엔드에 연결. Skills는 폴더 기반 구조로 에이전트가 필요시 로드 |
| Architecture (구조) | MCP는 독립적인 프로세스, 자체 런타임, JSON-RPC 프로토콜 사용. Skills는 단순한 디렉토리 구조 (SKILL.md + 자산들) |
| Invocation (호출 방식) | MCP는 타입이 지정된 매개변수를 스키마 검증 후 체이닝 가능. Skills는 에이전트가 SKILL.md를 읽고 bash/python/curl 등 명령어 실행 |
| Runtime (실행 환경) | MCP는 자체 컨테이너/서비스에서 독립실행 (추가 인프라 필요). Skills는 에이전트 환경에서 실행 (추가 인프라 불필요) |
| Core Purpose (핵심 목적) | MCP는 '어디서 데이터를 얻을까' 정의. Skills는 '뭘 해야 할까' 지정 |

---

## 핵심 용어

- **MCP (Model Context Protocol)**: 클라이언트-서버 프로토콜로 에이전트가 외부 시스템/데이터에 접근하는 표준화된 방식. JSON-RPC 기반으로 타입 검증 가능
- **Skills**: SKILL.md 파일로 정의된 에이전트 지식 패키지. 폴더 기반이며 에이전트가 대화 컨텍스트에서 자동으로 로드
- **FastMCP**: MCP 서버를 구축하는 Python 프레임워크. 데코레이터 기반으로 간단하게 도구를 정의할 수 있음
- **JSON-RPC**: MCP의 통신 프로토콜. 메서드 이름, 매개변수, 반환값을 JSON 형식으로 주고받는 표준
- **하이브리드 아키텍처**: MCP와 Skills를 함께 사용하는 구조. MCP로 데이터 접근, Skills로 로직 정의

---

## 상세 설명

MCP와 Skills는 서로 다른 문제를 해결한다. MCP는 에이전트가 외부 시스템과 데이터와 통신할 수 있도록 표준화된 인터페이스를 제공하는 **데이터 접근 계층**이다. 반면 Skills는 에이전트에게 지식, 절차, 비즈니스 로직을 가르쳐주는 **지식 주입 계층**이다.

예를 들어 회사의 직원 정산 시스템을 만든다면:
- MCP는 직원 DB, 급여 규정 DB, 세금 규정 DB 등 외부 데이터 소스에 접근할 수 있게 해준다 (데이터 수집)
- Skills는 "직원 기본급 + 보너스 - 세금 = 정산금"이라는 계산 절차와 각각의 규정을 에이전트에게 알려준다 (데이터 해석)

MCP만으로는 데이터는 있지만 해석 방법이 없고, Skills만으로는 절차는 있지만 외부 데이터에 접근할 수 없다. 따라서 복잡한 시스템에서는 **MCP로 데이터를 가져오고 Skills로 해석하는 하이브리드 방식**을 사용한다.

---

## 코드 예제

```python
# MCP 서버 구조 (learning_mcp.py)
from mcp.server.fastmcp import FastMCP

mcp = FastMCP('learning-summarizer')

@mcp.tool()
def save_learning(
    title: str,
    domain: str,
    problem_situation: str,
    learned_content: list[dict],
    ...
) -> str:
    '''MCP 도구: knowledge-base에 학습 내용 저장'''
    file_path = KNOWLEDGE_BASE_DIR / domain / filename
    file_path.write_text(content, encoding='utf-8')
    return f"저장 완료: {file_path}"
```

```python
# 하이브리드 사용 예시
# 1. MCP 도구로 데이터 수집
employee_data = mcp_call('get_employee_info', emp_id=123)
salary_rules = mcp_call('get_salary_rules')

# 2. Skills로 비즈니스 로직 해석
# (SKILL.md에서 정의된 계산 규칙 적용)
bonus = calculate_bonus(employee_data, salary_rules)  # Skills에 정의된 함수
tax = calculate_tax(employee_data)  # Skills에 정의된 함수
final_salary = employee_data.base + bonus - tax

return final_salary
```

---

## 실전 팁

- MCP가 필요한 경우: 외부 데이터/시스템이 자주 변하거나, 여러 에이전트가 같은 데이터에 접근해야 할 때
- Skills가 필요한 경우: 복잡한 비즈니스 로직, 판단 규칙, 절차를 에이전트가 알아야 할 때
- 둘 다 필요한 경우: 실제 대부분의 자동화 시스템. MCP로 데이터 수집 → Skills로 해석
- 선택 기준: '외부 시스템과 통신하는가?' → MCP / '복잡한 로직인가?' → Skills
- 당신의 learning_mcp.py는 순수 MCP 구현이지만, 이를 Skills와 함께 사용하면 '자동 학습 정리 시스템'이 완성됨

---

## 참고 링크

- [VS Code MCP 공식 문서](https://github.com/modelcontextprotocol)
- [GitHub Copilot Skills 가이드](https://docs.github.com/en/copilot/customizing-copilot)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-03 06:24 | 초기 작성 |

---

## 다음 단계

1. 현재 learning_mcp.py 서버를 Codespace에 배포하고 실제 에이전트와 통신하기 / 2. Knowledge Base 구조를 Skills와 통합하여 자동 학습 정리 워크플로우 완성하기 / 3. MCP + Skills 하이브리드 예제로 실제 프로젝트 자동화 시스템 구축 (예: 일일 요약 자동 생성, 학습 내용 자동 분류)
