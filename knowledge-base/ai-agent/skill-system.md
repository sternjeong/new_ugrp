## Skill 시스템과 SKILL.md의 역할

**도메인**: ai-agent
**작성일**: 2026-05-01 현재 시간
**최근 수정**: 2026-05-01 현재 시간
**버전**: v1

---

## 문제 상황

Copilot의 Skill 시스템을 구축할 때, 어떻게 구조화하고 관리할 것인가?

---

## 배운 내용

| 개념 | 설명 |
|------|------|
| SKILL.md | Copilot이 Skill을 인식하고 로드하는 핵심 설정 파일 |
| 자동 발견 | .github/skills/ 폴더를 Copilot이 자동으로 스캔 |
| 번들 자산 | SKILL.md와 같은 폴더의 모든 .md 파일 자동 로드 |
| 메타데이터 | 작성/수정일시, 버전으로 반복 학습 추적 |
| 컨텍스트 학습 | 대화 기반 자동 호출로 자연스러운 정리 |

---

## 상세 설명

### SKILL.md의 구조와 역할

SKILL.md는 단순한 문서가 아니라 Copilot의 Skill 레지스트리 항목입니다.

```yaml
---
name: learning-summarizer           # 폴더명과 일치해야 함
description: "..."                  # 발견 메커니즘의 핵심
category: "Learning & Documentation"
---
```

**작동 방식:**

1. Copilot이 프로젝트 열기 → `.github/skills/` 스캔
2. 각 하위 폴더에서 `SKILL.md` 발견
3. `name` 필드로 Skill 등록 (예: learning-summarizer)
4. `description` 필드로 자동 추천 로직 작동
5. 호출 시 같은 폴더의 모든 자산(.md) 로드

### 번들 자산 시스템

```
.github/skills/learning-summarizer/
├── SKILL.md                    ← 필수: 설정 파일
├── summarization-template.md   ← 자동 로드
└── key-concepts.md            ← 자동 로드
```

**의미:**
- SKILL.md만 있어도 작동
- 추가 .md는 Agent이 참고 자료로 사용
- Agent가 Skill 실행 시 이들 파일도 컨텍스트에 포함

### 자동 컨텍스트 학습 방식

**이전 (형식적):**
```
/learning-summarizer "Skill 구조" #ai-agent "설명..."
```

**현재 (자연스러운):**
```
/learning-summarizer 지금 배운 Skill.md 사용법 핵심을 정리해줄래
```

**작동:**
- 대화 이력 자동 분석
- 핵심 개념 추출
- 도메인 자동 분류
- 기존 파일 있으면 업데이트 (v1 → v2)

---

## 코드 예제

### SKILL.md 최소 구조

```yaml
---
name: my-skill
description: "짧고 명확한 설명. Use when: 구체적 사용 시나리오"
category: "Category"
---

# My Skill

간단한 설명.

## 사용법

```
명시적 호출 방식
```

## 참고

[자산1](./template.md)
```

### 폴더 구조 확인

```bash
.github/skills/
├── learning-summarizer/
│   ├── SKILL.md              # Copilot의 인식 대상
│   ├── summarization-template.md  # 참고 자료
│   └── key-concepts.md       # 참고 자료
└── daily-work-summary/
    ├── SKILL.md
    └── work-summary-template.md
```

---

## 실전 팁

- **name과 폴더명 일치**: 필수. 안 맞으면 인식 안 됨
- **description이 핵심**: LLM이 이 텍스트로 Skill을 찾음
- **자산도 함께 최적화**: template, guide 등은 간결하게
- **메타데이터 자동화**: 버전/날짜로 반복 학습 추적

---

## 참고 링크

- [Copilot Skill 공식 문서](https://github.com/features/copilot)
- [Agent Customization 기본](./agent-customization.md)

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
| v1 | 2026-05-01 | 초기 작성 - Skill 시스템 핵심 정리 |

---

## 연관 학습

- agent-customization.md
- skill-폴더-구조.md
- prompt-설계.md
