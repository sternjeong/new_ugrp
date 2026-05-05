#!/usr/bin/env python3
"""
plan_sync_server.py — dev_plan.md 변경 시 분할 파일 자동 갱신 MCP 서버

Tools:
  sync_plan      — dev_plan.md를 파싱해 plan_*.md 파일 재생성
  plan_status    — 분할 파일과 원본의 동기화 상태 확인
  get_plan_index — 분할 파일 목록과 각 섹션 설명 반환
"""
import asyncio
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

# ── 경로 설정 ────────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent   # mcp-servers/ → 프로젝트 루트
PLAN_SRC = ROOT / "docs/plans/dev_plan.md"
PLANS_DIR = ROOT / "docs/plans"

SPLIT_CONFIG = [
    {
        "filename": "plan_overview.md",
        "title": "제품 비전 · 차별화 · KPIs",
        "description": "§1 비전, §8 KPIs, §9 차별화 포인트",
        "sections": [(30, 47), (1488, 1516)],
        "header": "plan_overview.md — 제품 비전 · 차별화 · KPIs",
        "source_ref": "§1 §8 §9",
    },
    {
        "filename": "plan_fdv.md",
        "title": "욕망 분해 프레임워크 이론",
        "description": "§2 FDV 이론 (Maslow·RIASEC·SDT·Career Anchors·UCP)",
        "sections": [(49, 386)],
        "header": "plan_fdv.md — 욕망 분해 프레임워크 이론",
        "source_ref": "§2",
    },
    {
        "filename": "plan_pipeline.md",
        "title": "시스템 파이프라인 · Phase 상세 설계",
        "description": "§3 파이프라인 다이어그램, §4 Phase 1~4 상세",
        "sections": [(387, 1257)],
        "header": "plan_pipeline.md — 시스템 파이프라인 · Phase 상세 설계",
        "source_ref": "§3 §4",
    },
    {
        "filename": "plan_architecture.md",
        "title": "Explainability 원칙 · 기술 아키텍처",
        "description": "§5 Explainability 4레벨, §6 기술 스택 및 LLM 레이어",
        "sections": [(1258, 1414)],
        "header": "plan_architecture.md — Explainability 원칙 · 기술 아키텍처",
        "source_ref": "§5 §6",
    },
    {
        "filename": "plan_roadmap.md",
        "title": "Open Questions · 개발 로드맵",
        "description": "§7 미결 사항 및 Phase A~E 로드맵",
        "sections": [(1415, 1486)],
        "header": "plan_roadmap.md — Open Questions · 개발 로드맵",
        "source_ref": "§7",
    },
]


def _sync_now() -> dict:
    """dev_plan.md를 읽어 분할 파일들을 재생성한다."""
    if not PLAN_SRC.exists():
        return {"success": False, "error": f"원본 파일 없음: {PLAN_SRC}"}

    lines = PLAN_SRC.read_text(encoding="utf-8").splitlines(keepends=True)
    total = len(lines)
    results = []

    for cfg in SPLIT_CONFIG:
        out_path = PLANS_DIR / cfg["filename"]
        chunks = []
        chunks.append(f"<!-- {cfg['header']} -->\n")
        chunks.append(f"<!-- 원본: docs/plans/dev_plan.md {cfg['source_ref']} -->\n")
        chunks.append("<!-- plan_sync MCP 서버가 dev_plan.md 변경 시 자동 갱신합니다 -->\n")
        chunks.append("\n")

        for start, end in cfg["sections"]:
            s = max(0, start - 1)
            e = min(total, end)
            chunks.extend(lines[s:e])
            if not chunks[-1].endswith("\n"):
                chunks.append("\n")

        content = "".join(chunks)
        out_path.write_text(content, encoding="utf-8")
        results.append(f"✅ {cfg['filename']} ({len(content):,} bytes)")

    return {"success": True, "synced": results, "source_mtime": PLAN_SRC.stat().st_mtime}


def _status() -> dict:
    """원본과 분할 파일의 mtime을 비교해 동기화 상태를 반환한다."""
    if not PLAN_SRC.exists():
        return {"error": f"원본 파일 없음: {PLAN_SRC}"}

    src_mtime = PLAN_SRC.stat().st_mtime
    status_lines = []
    all_synced = True

    for cfg in SPLIT_CONFIG:
        out_path = PLANS_DIR / cfg["filename"]
        if not out_path.exists():
            status_lines.append(f"❌ {cfg['filename']} — 파일 없음 (sync 필요)")
            all_synced = False
            continue

        out_mtime = out_path.stat().st_mtime
        lag = src_mtime - out_mtime
        if lag > 2:
            status_lines.append(
                f"⚠️  {cfg['filename']} — {lag:.0f}초 뒤처짐 (sync 필요)"
            )
            all_synced = False
        else:
            size = out_path.stat().st_size
            status_lines.append(f"✅ {cfg['filename']} — 최신 ({size:,} bytes)")

    return {
        "all_synced": all_synced,
        "source": str(PLAN_SRC),
        "files": status_lines,
    }


def _index() -> list[dict]:
    return [
        {
            "file": cfg["filename"],
            "title": cfg["title"],
            "description": cfg["description"],
            "path": str(PLANS_DIR / cfg["filename"]),
        }
        for cfg in SPLIT_CONFIG
    ]


# ── MCP 서버 ─────────────────────────────────────────────────────────────────
server = Server("plan-sync")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="sync_plan",
            description=(
                "dev_plan.md를 파싱해 plan_overview / plan_fdv / plan_pipeline / "
                "plan_architecture / plan_roadmap 파일을 재생성합니다. "
                "dev_plan.md를 수정한 직후 호출하세요."
            ),
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        Tool(
            name="plan_status",
            description=(
                "분할 파일들이 dev_plan.md 원본과 동기화돼 있는지 확인합니다. "
                "⚠️가 표시되면 sync_plan을 호출하세요."
            ),
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        Tool(
            name="get_plan_index",
            description=(
                "분할된 plan_*.md 파일 목록과 각 파일이 담당하는 섹션을 반환합니다. "
                "어떤 파일을 @file로 참조해야 할지 판단할 때 사용하세요."
            ),
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "sync_plan":
        result = _sync_now()
        if result["success"]:
            lines = ["✅ dev_plan.md → 분할 파일 동기화 완료\n"] + result["synced"]
        else:
            lines = [f"❌ 동기화 실패: {result['error']}"]
        return [TextContent(type="text", text="\n".join(lines))]

    if name == "plan_status":
        s = _status()
        if "error" in s:
            return [TextContent(type="text", text=f"❌ {s['error']}")]
        icon = "✅" if s["all_synced"] else "⚠️"
        lines = [f"{icon} 동기화 상태 — {s['source']}", ""] + s["files"]
        return [TextContent(type="text", text="\n".join(lines))]

    if name == "get_plan_index":
        items = _index()
        lines = ["📋 plan_*.md 분할 파일 인덱스\n"]
        for item in items:
            lines.append(f"**{item['file']}** — {item['title']}")
            lines.append(f"  {item['description']}")
            lines.append(f"  경로: {item['path']}\n")
        return [TextContent(type="text", text="\n".join(lines))]

    return [TextContent(type="text", text=f"알 수 없는 도구: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
