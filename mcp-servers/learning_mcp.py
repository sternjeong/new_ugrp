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


def _find_similar(title: str, domain: str, threshold: int = 6) -> list[dict]:
    """제목 키워드로 유사한 기존 노트를 검색. threshold 이상의 점수만 반환."""
    keywords = [k.lower() for k in re.split(r"[\s\-—–()\[\]/]+", title) if len(k) > 1]
    if not keywords:
        return []

    domains_to_search = [domain] if domain in VALID_DOMAINS else VALID_DOMAINS
    results = []

    for d in domains_to_search:
        domain_path = KNOWLEDGE_BASE_DIR / d
        if not domain_path.exists():
            continue
        for md_file in domain_path.glob("*.md"):
            if md_file.name == "index.md":
                continue
            raw = md_file.read_text(encoding="utf-8")
            title_m = re.search(r"^# (.+)", raw, re.MULTILINE)
            existing_title = title_m.group(1).strip() if title_m else md_file.stem
            lower = raw.lower()

            score = 0
            for kw in keywords:
                if kw in existing_title.lower():
                    score += 4
                if kw in lower:
                    score += 1

            if score >= threshold:
                results.append({
                    "title": existing_title,
                    "filename": md_file.stem,
                    "domain": d,
                    "score": score,
                })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:3]  # 최대 3건만 반환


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
    key_terms: list[dict] = [],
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
        key_terms: [비전공자 맞춤] 핵심 용어 설명 목록. 각 항목은 {"term": "...", "explanation": "..."}. 각 용어는 50-100자로 간결하게 설명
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
        file_path = KNOWLEDGE_BASE_DIR / domain / filename

        # 새 파일을 만들려는 경우에만 유사 노트 사전 검사
        if not file_path.exists():
            similar = _find_similar(title, domain)
            if similar:
                lines = [
                    f"⚠️ '{title}'와 유사한 기존 노트가 발견되었습니다. 중복 생성을 방지하기 위해 저장을 중단합니다.\n",
                    "아래 중 하나를 선택하세요:\n",
                ]
                for i, s in enumerate(similar, 1):
                    lines.append(f"{i}. **{s['title']}** (관련도: {s['score']}점)")
                    lines.append(f"   → 업데이트하려면: filename=\"{s['filename']}\" 파라미터 추가")
                    lines.append("")
                lines.append("새 노트로 저장하려면: filename=\"원하는-파일명\" 파라미터를 명시적으로 지정하세요.")
                return "\n".join(lines)
    else:
        if not filename.endswith(".md"):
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

    terms_section = (
        "\n".join(f"- **{term.get('term', '')}**: {term.get('explanation', '')}" for term in key_terms)
        if key_terms
        else "(없음)"
    )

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

## 핵심 용어

{terms_section}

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


@mcp.tool()
def search_learnings(query: str, domain: str = "") -> str:
    """키워드로 knowledge-base 전체를 검색하여 관련 학습 노트를 반환합니다.

    새 노트를 저장하기 전에 반드시 이 툴로 유사한 내용이 있는지 먼저 확인하세요.
    검색 결과가 있으면 새 파일 생성 대신 기존 파일 업데이트를 우선 고려하세요.

    Args:
        query: 검색 키워드 (공백으로 구분하여 여러 키워드 입력 가능)
        domain: 특정 도메인만 검색 (미입력 시 전체 검색). ai-agent | backend | frontend | devops
    """
    _ensure_dirs()

    keywords = [k.lower() for k in query.split() if len(k.strip()) > 1]
    if not keywords:
        return "검색어를 입력해주세요. (2자 이상)"

    domains_to_search = [domain] if domain in VALID_DOMAINS else VALID_DOMAINS
    results = []

    for d in domains_to_search:
        domain_path = KNOWLEDGE_BASE_DIR / d
        if not domain_path.exists():
            continue

        for md_file in sorted(domain_path.glob("*.md")):
            if md_file.name == "index.md":
                continue

            raw = md_file.read_text(encoding="utf-8")
            lower = raw.lower()

            # 섹션별 텍스트 추출
            title_m = re.search(r"^# (.+)", raw, re.MULTILINE)
            situation_m = re.search(r"## 문제 상황\n\n(.*?)\n\n---", raw, re.DOTALL)
            concepts_m = re.search(r"## 배운 내용\n\n(.*?)\n\n---", raw, re.DOTALL)
            terms_m = re.search(r"## 핵심 용어\n\n(.*?)\n\n---", raw, re.DOTALL)

            title = title_m.group(1).strip() if title_m else md_file.stem
            situation = situation_m.group(1).strip() if situation_m else ""
            concepts = concepts_m.group(1).strip() if concepts_m else ""
            terms = terms_m.group(1).strip() if terms_m else ""

            score = 0
            matched: set[str] = set()

            for kw in keywords:
                # 제목 매치: 가중치 4
                if kw in title.lower():
                    score += 4
                    matched.add(kw)
                # 문제 상황 매치: 가중치 3
                if kw in situation.lower():
                    score += 3
                    matched.add(kw)
                # 배운 내용 / 핵심 용어 매치: 가중치 2
                if kw in concepts.lower() or kw in terms.lower():
                    score += 2
                    matched.add(kw)
                # 전체 내용 매치: 가중치 1
                if kw in lower:
                    score += 1
                    matched.add(kw)

            if score == 0:
                continue

            snippet = (situation[:120] + "...") if len(situation) > 120 else situation

            results.append({
                "domain": d,
                "filename": md_file.stem,
                "title": title,
                "score": score,
                "matched": sorted(matched),
                "snippet": snippet,
            })

    if not results:
        return (
            f"'{query}' 관련 학습 노트가 없습니다.\n"
            "→ save_learning 툴로 새 노트를 작성하세요."
        )

    results.sort(key=lambda x: x["score"], reverse=True)

    stars = lambda s: "★" * min(s // 2, 5) + "☆" * max(0, 5 - s // 2)
    lines = [f"# '{query}' 검색 결과 — {len(results)}건\n"]

    for i, r in enumerate(results, 1):
        lines.append(f"## {i}. {r['title']}")
        lines.append(f"- **경로**: knowledge-base/{r['domain']}/{r['filename']}.md")
        lines.append(f"- **매칭 키워드**: {', '.join(r['matched'])}")
        lines.append(f"- **관련도**: {stars(r['score'])} ({r['score']}점)")
        if r["snippet"]:
            lines.append(f"- **문제 상황 요약**: {r['snippet']}")
        lines.append("")

    lines += [
        "---",
        "유사한 노트가 있다면 save_learning의 filename 파라미터로 해당 파일명을 지정하여 업데이트하세요.",
    ]

    return "\n".join(lines)


# ──────────────────────────────────────────────
# Daily Work Summary
# Migrated from .github/skills/daily-work-summary/SKILL.md
# ──────────────────────────────────────────────

DAILY_LOGS_DIR = Path(__file__).parent.parent / "docs" / "daily-logs"


def _ensure_daily_logs_dir():
    DAILY_LOGS_DIR.mkdir(parents=True, exist_ok=True)
    index_path = DAILY_LOGS_DIR / "index.md"
    if not index_path.exists():
        index_path.write_text("# Daily Logs Index\n\n", encoding="utf-8")


def _scan_knowledge_for_date(target_date: str) -> dict[str, list[dict]]:
    """knowledge-base에서 target_date에 작성/수정된 파일을 스캔하여 도메인별로 반환."""
    results: dict[str, list[dict]] = {}

    for domain in VALID_DOMAINS:
        domain_path = KNOWLEDGE_BASE_DIR / domain
        if not domain_path.exists():
            continue

        for md_file in sorted(domain_path.glob("*.md")):
            content = md_file.read_text(encoding="utf-8")

            modified_m = re.search(r"\*\*최근 수정\*\*: (\d{4}-\d{2}-\d{2})", content)
            created_m = re.search(r"\*\*작성일\*\*: (\d{4}-\d{2}-\d{2})", content)

            is_target = (modified_m and modified_m.group(1) == target_date) or \
                        (created_m and created_m.group(1) == target_date)
            if not is_target:
                continue

            title_m = re.search(r"^# (.+)", content, re.MULTILINE)
            version_m = re.search(r"\*\*버전\*\*: (v\d+)", content)
            situation_m = re.search(r"## 문제 상황\n\n(.+)", content)

            title = title_m.group(1) if title_m else md_file.stem
            version = version_m.group(1) if version_m else "v1"
            brief = (situation_m.group(1)[:50] + "...") if situation_m else ""

            created_date = created_m.group(1) if created_m else ""
            status = "신규" if (created_date == target_date and version == "v1") else version

            results.setdefault(domain, []).append({
                "title": title,
                "filename": md_file.stem,
                "version": version,
                "status": status,
                "brief": brief,
            })

    return results


def _parse_existing_daily_log(content: str) -> dict:
    """기존 일일 로그에서 수동 입력 섹션을 추출하여 반환."""

    def extract_section(header: str) -> str:
        m = re.search(rf"## {header}\n\n(.*?)(?:\n\n---|\Z)", content, re.DOTALL)
        if not m:
            return ""
        text = m.group(1).strip()
        return "" if text in ("(없음)", "") else text

    # 프로젝트 진행도: "**현재 단계**: stage (percent)"
    stage, percent = "", ""
    progress_m = re.search(r"\*\*현재 단계\*\*: (.+?)(?:\s+\((.+?)\))?\s*$", content, re.MULTILINE)
    if progress_m:
        raw_stage = progress_m.group(1).strip()
        if raw_stage != "(미입력)":
            stage = raw_stage
        if progress_m.group(2):
            percent = progress_m.group(2).strip()

    # 내일 계획: 번호 목록 → 문자열 리스트
    plans: list[str] = []
    plans_m = re.search(r"## 내일 계획\n\n(.*?)(?:\n\n---|\Z)", content, re.DOTALL)
    if plans_m:
        raw = plans_m.group(1).strip()
        if raw != "1. (미정)":
            plans = re.findall(r"^\d+\. (.+)$", raw, re.MULTILINE)

    return {
        "project_stage": stage,
        "progress_percent": percent,
        "key_learnings": extract_section("배운 핵심 내용"),
        "unresolved_issues": extract_section("해결되지 않은 이슈"),
        "tomorrow_plans": plans,
        "notes": extract_section("메모"),
    }


@mcp.tool()
def generate_daily_summary(
    project_stage: str = "",
    progress_percent: str = "",
    key_learnings: str = "",
    unresolved_issues: str = "",
    tomorrow_plans: list[str] = [],
    notes: str = "",
    date: str = "",
) -> str:
    """knowledge-base를 자동 스캔하여 일일 작업 요약을 생성하고 저장합니다.

    Args:
        project_stage: 현재 프로젝트 단계 (예: "백엔드 API 구현 중")
        progress_percent: 진행률 (예: "45%")
        key_learnings: 오늘의 핵심 배움 (자유 서술)
        unresolved_issues: 해결되지 않은 이슈 (없으면 생략)
        tomorrow_plans: 내일 계획 문자열 목록
        notes: 기타 메모
        date: 대상 날짜 (YYYY-MM-DD, 미입력 시 오늘)
    """
    _ensure_daily_logs_dir()

    target_date = date or datetime.now().strftime("%Y-%m-%d")
    now_time = datetime.now().strftime("%H:%M")
    file_path = DAILY_LOGS_DIR / f"{target_date}.md"

    # 기존 파일이 있으면 수동 입력 섹션을 파싱하여 빈 파라미터에 보존
    if file_path.exists():
        existing_data = _parse_existing_daily_log(file_path.read_text(encoding="utf-8"))
        project_stage = project_stage or existing_data["project_stage"]
        progress_percent = progress_percent or existing_data["progress_percent"]
        key_learnings = key_learnings or existing_data["key_learnings"]
        unresolved_issues = unresolved_issues or existing_data["unresolved_issues"]
        tomorrow_plans = tomorrow_plans or existing_data["tomorrow_plans"]
        notes = notes or existing_data["notes"]

    scanned = _scan_knowledge_for_date(target_date)
    total_count = sum(len(items) for items in scanned.values())

    # 오늘의 학습 내용 섹션
    if scanned:
        sections = []
        for domain, items in scanned.items():
            lines = [f"### {domain}\n"]
            lines += [f"- **{item['title']}** — {item['brief']}" for item in items]
            sections.append("\n".join(lines))
        learning_content = "\n\n".join(sections)
    else:
        learning_content = "오늘 knowledge-base에 추가/수정된 항목이 없습니다."

    # 지식베이스 업데이트 요약 테이블
    table_rows = []
    for domain, items in scanned.items():
        for item in items:
            table_rows.append(f"| {item['filename']} | {domain} | {item['status']} | {item['version']} |")
    kb_table = (
        "| 파일명 | 도메인 | 상태 | 버전 |\n|--------|--------|------|------|\n"
        + ("\n".join(table_rows) if table_rows else "| (없음) | - | - | - |")
    )

    # 진행도
    if project_stage:
        progress_line = f"**현재 단계**: {project_stage}" + (f" ({progress_percent})" if progress_percent else "")
    else:
        progress_line = "**현재 단계**: (미입력)"

    # 내일 계획
    plans_text = (
        "\n".join(f"{i+1}. {plan}" for i, plan in enumerate(tomorrow_plans))
        if tomorrow_plans else "1. (미정)"
    )

    content = f"""# {target_date}

생성 시간: {now_time}

---

## 오늘의 학습 내용

knowledge-base에 오늘 추가/수정된 항목들:

{learning_content}

---

## 프로젝트 진행도

{progress_line}

---

## 오늘 지식 베이스 업데이트 요약

다음 파일들이 오늘 작성/수정됨:

{kb_table}

---

## 배운 핵심 내용

{key_learnings if key_learnings else "(없음)"}

---

## 해결되지 않은 이슈

{unresolved_issues if unresolved_issues else "(없음)"}

---

## 내일 계획

{plans_text}

---

## 메모

{notes if notes else "(없음)"}
"""

    file_path.write_text(content, encoding="utf-8")

    return (
        f"'{target_date}' 일일 작업 요약 저장 완료\n"
        f"경로: docs/daily-logs/{target_date}.md\n"
        f"스캔된 학습 노트: {total_count}개"
    )


@mcp.tool()
def get_daily_summary(date: str = "") -> str:
    """특정 날짜의 일일 작업 요약을 읽어옵니다.

    Args:
        date: 날짜 (YYYY-MM-DD, 미입력 시 오늘)
    """
    target_date = date or datetime.now().strftime("%Y-%m-%d")
    file_path = DAILY_LOGS_DIR / f"{target_date}.md"

    if not file_path.exists():
        return f"'{target_date}' 날짜의 작업 요약이 없습니다. generate_daily_summary 툴로 생성하세요."

    return file_path.read_text(encoding="utf-8")


@mcp.tool()
def list_daily_summaries() -> str:
    """저장된 모든 일일 작업 요약 목록을 반환합니다 (최신순)."""
    _ensure_daily_logs_dir()

    files = sorted(
        DAILY_LOGS_DIR.glob("[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].md"),
        reverse=True,
    )

    if not files:
        return "저장된 일일 작업 요약이 없습니다."

    lines = ["# 일일 작업 요약 목록\n"]
    lines += [f"- {f.stem}" for f in files]
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
