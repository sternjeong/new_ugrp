#!/usr/bin/env python3
"""
Learning Summarizer MCP Server
Migrated from .github/skills/learning-summarizer/SKILL.md

Provides tools to save, list, and retrieve structured learning notes
in a local knowledge-base directory.
"""

from mcp.server.fastmcp import FastMCP
from pathlib import Path
from datetime import datetime
import re

mcp = FastMCP("learning-summarizer")

KNOWLEDGE_BASE_DIR = Path(__file__).parent.parent / "knowledge-base"
VALID_DOMAINS = ["ai-agent", "backend", "frontend", "devops"]


def _ensure_dirs():
    for domain in VALID_DOMAINS:
        (KNOWLEDGE_BASE_DIR / domain).mkdir(parents=True, exist_ok=True)
    index_path = KNOWLEDGE_BASE_DIR / "index.md"
    if not index_path.exists():
        index_path.write_text("# Knowledge Base Index\n\n", encoding="utf-8")


def _title_to_filename(title: str) -> str:
    name = title.lower()
    name = re.sub(r"[^\w\s가-힣-]", "", name)
    name = re.sub(r"\s+", "-", name.strip())
    return f"{name}.md"


def _extract_version(content: str) -> int:
    m = re.search(r"\*\*버전\*\*: v(\d+)", content)
    return int(m.group(1)) if m else 0


def _extract_created_date(content: str) -> str:
    m = re.search(r"\*\*작성일\*\*: (.+)", content)
    return m.group(1).strip() if m else datetime.now().strftime("%Y-%m-%d %H:%M")


def _extract_history(content: str) -> list[tuple[str, str, str]]:
    history: list[tuple[str, str, str]] = []
    m = re.search(r"## 수정 이력\n\n\|.+\|\n\|.+\|\n((?:\|.+\|\n?)+)", content)
    if not m:
        return history
    for row in m.group(1).strip().splitlines():
        parts = [p.strip() for p in row.split("|") if p.strip()]
        if len(parts) == 3:
            history.append((parts[0], parts[1], parts[2]))
    return history


@mcp.tool()
def save_learning(
    title: str,
    domain: str,
    problem_situation: str,
    learned_content: list[dict],
    detailed_explanation: str,
    code_examples: list[str] = [],
    practical_tips: list[str] = [],
    reference_links: list[dict] = [],
    next_steps: str = "",
    filename: str = "",
    change_summary: str = "내용 업데이트",
) -> str:
    """학습 내용을 knowledge-base에 저장하거나 업데이트합니다.

    Args:
        title: 학습 주제 제목
        domain: 도메인 분류 — ai-agent | backend | frontend | devops
        problem_situation: 마주친 문제 상황 (2-3문단)
        learned_content: 핵심 개념 목록. 각 항목은 {"concept": "...", "description": "..."}
        detailed_explanation: 원리 및 상세 설명 (2-4문단)
        code_examples: 코드 예제 목록 (각 항목은 코드 블록 본문)
        practical_tips: 실전 팁 문자열 목록
        reference_links: 참고 링크 목록. 각 항목은 {"text": "...", "url": "..."}
        next_steps: 다음 학습 단계 설명
        filename: 저장 파일명 (.md 포함/미포함 모두 가능, 미입력 시 제목에서 자동 생성)
        change_summary: 기존 파일 업데이트 시 수정 내용 한 줄 요약
    """
    _ensure_dirs()

    if domain not in VALID_DOMAINS:
        return f"오류: 유효하지 않은 도메인 '{domain}'. 허용값: {', '.join(VALID_DOMAINS)}"

    if not filename:
        filename = _title_to_filename(title)
    elif not filename.endswith(".md"):
        filename += ".md"

    file_path = KNOWLEDGE_BASE_DIR / domain / filename
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    if file_path.exists():
        existing = file_path.read_text(encoding="utf-8")
        version = _extract_version(existing) + 1
        created_date = _extract_created_date(existing)
        history = _extract_history(existing)
        action = "업데이트"
    else:
        version = 1
        created_date = now
        history = []
        action = "생성"

    history.append((f"v{version}", now, "초기 작성" if version == 1 else change_summary))

    # --- 섹션 빌드 ---

    concepts_rows = "\n".join(
        f"| {item.get('concept', '')} | {item.get('description', '')} |"
        for item in learned_content
    )
    concepts_table = f"| 개념 | 설명 |\n|------|------|\n{concepts_rows}"

    code_section = (
        "\n\n".join(f"```python\n{code}\n```" for code in code_examples)
        if code_examples
        else "(없음)"
    )

    tips_section = (
        "\n".join(f"- {tip}" for tip in practical_tips) if practical_tips else "- (없음)"
    )

    links_section = (
        "\n".join(
            f"- [{link.get('text', '')}]({link.get('url', '')})" for link in reference_links
        )
        if reference_links
        else "- (없음)"
    )

    history_rows = "\n".join(f"| {v} | {d} | {s} |" for v, d, s in history)

    content = f"""# {title}

**도메인**: {domain}
**작성일**: {created_date}
**최근 수정**: {now}
**버전**: v{version}

---

## 문제 상황

{problem_situation}

---

## 배운 내용

{concepts_table}

---

## 상세 설명

{detailed_explanation}

---

## 코드 예제

{code_section}

---

## 실전 팁

{tips_section}

---

## 참고 링크

{links_section}

---

## 수정 이력

| 버전 | 날짜 | 수정 내용 |
|------|------|---------|
{history_rows}

---

## 다음 단계

{next_steps if next_steps else "(없음)"}
"""

    file_path.write_text(content, encoding="utf-8")
    return (
        f"'{title}' 학습 노트 {action} 완료\n"
        f"경로: knowledge-base/{domain}/{filename}\n"
        f"버전: v{version}"
    )


@mcp.tool()
def list_learnings(domain: str = "") -> str:
    """저장된 학습 노트 목록을 조회합니다.

    Args:
        domain: 특정 도메인만 조회 (미입력 시 전체 조회). ai-agent | backend | frontend | devops
    """
    _ensure_dirs()

    domains_to_check = [domain] if domain in VALID_DOMAINS else VALID_DOMAINS
    lines = ["# 저장된 학습 노트\n"]
    found_any = False

    for d in domains_to_check:
        files = sorted((KNOWLEDGE_BASE_DIR / d).glob("*.md"))
        if files:
            found_any = True
            lines.append(f"## {d}/")
            for f in files:
                lines.append(f"  - {f.stem}")
            lines.append("")

    return "\n".join(lines) if found_any else "저장된 학습 노트가 없습니다."


@mcp.tool()
def get_learning(domain: str, filename: str) -> str:
    """특정 학습 노트의 내용을 읽어옵니다.

    Args:
        domain: 도메인 분류 (ai-agent | backend | frontend | devops)
        filename: 파일명 (.md 확장자 포함 또는 미포함)
    """
    if not filename.endswith(".md"):
        filename += ".md"

    file_path = KNOWLEDGE_BASE_DIR / domain / filename

    if not file_path.exists():
        return f"파일을 찾을 수 없습니다: knowledge-base/{domain}/{filename}"

    return file_path.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run()
