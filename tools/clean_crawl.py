"""Turn a research-page crawl into per-professor drafts for the review page (rule-based, no LLM).

Reads the crawl snapshot (one line per site, tools/crawl_research_pages.cjs) and the review queue,
and writes, per professor (advisor_id):

- blocks: cleaned text pieces with their source (home page, research page, research area, tab),
  label, page URL and a default keep/skip choice
- area_candidates: research area names from sub-menus or tabs, without non-area items (C-05)
- group: good / partial / failed / nolink, from the site classification in the plan (3.8, C-19)
- sites: crawl status per site, image-heavy flag and image alt texts (B-05)

Cleaning rules (case numbers: data/curation/CASES.md):
- short lines (<= 40 characters) found on 4 or more different sites are site chrome
  (menus, slider buttons, "Contact Us", page numbers) and are removed
- known chrome phrases, bare numbers and "1 / 2" style counters are removed
- blocks under 40 characters after cleaning are dropped; identical blocks are kept once

    python3 tools/clean_crawl.py
    python3 tools/clean_crawl.py --crawl data/curation/crawl/2026-10-16-research_pages.jsonl --out .local/curation/prefill.json
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CRAWL = ROOT / 'data/curation/crawl/2026-10-16-research_pages.jsonl'
DEFAULT_OUT = ROOT / '.local/curation/prefill.json'

SHARED_LINE_MAX = 40
SHARED_LINE_SITES = 4
MIN_BLOCK = 40
GOOD_TEXT = 800     # a one-page research page with this much text is usually complete (C-19)
THIN_TEXT = 200

CHROME = re.compile(
    r'^(본문 바로가기|주메뉴 바로가기|메인 콘텐츠로 건너뛰기|skip to( main)? content|skip to navigation|top of page|bottom of page|'
    r'search this site|embedded files|report abuse|page updated|google sites|홈으로|home|more|more\s*>+|자세히 보기|read more|'
    r'login|logout|sitemap|site map|copyright.*|all rights reserved.*|ⓒ.*|©.*|페이지 (url 복사|프린트) 하기|'
    r'(이전|다음) 슬라이드|팝업레이어 알림.*|닫기|검색어|검색|watch on|previous|next|개인정보처리방침)$', re.I)
COUNTER = re.compile(r'^(\d{1,3}|\d+\s*/\s*\d+|[<>|·•\-–—_=*#\s]+)$')
NOT_AREA = re.compile(
    r'^(researchers?|members?|people|students?|alumni|staffs?|professors?|pi|news|notice|board|gallery|photos?|contact( us)?|'
    r'videos?|tutorial.*|publications?|patents?|equipments?|facilit(y|ies)|instruments?( in the lab)?|resources?|awards?|honors?|'
    r'grants?( / contracts)?|scholarships?|books?|reports?|theses|thesis|overview|research|research areas?|others?|'
    r'구성원|연구원|교수|학생|졸업생|공지.*|게시판|갤러리|사진|연락처|논문|학위 논문|국제 저널|국제 학회|국내 저널|국내 학회|보고서|책|특허|장비|수상)$',
    re.I)


def site_lines(rec: dict) -> set[str]:
    texts = [rec.get('home') or '', rec.get('overview') or ''] + [a['text'] for a in rec.get('areas', [])] + [t['text'] for t in rec.get('tabs', [])]
    return {line.strip() for t in texts for line in t.split('\n') if line.strip()}


def cleaner(records: list[dict]):
    seen_on = Counter()
    for rec in records:
        seen_on.update(site_lines(rec))
    shared = {line for line, n in seen_on.items() if n >= SHARED_LINE_SITES and len(line) <= SHARED_LINE_MAX}

    def clean(text: str) -> str:
        out = []
        for line in (text or '').split('\n'):
            line = re.sub(r'[​ ﻿]', ' ', line).strip()
            if not line or line in shared or CHROME.match(line) or COUNTER.match(line):
                continue
            if out and out[-1] == line:
                continue
            out.append(line)
        return '\n'.join(out)
    return clean, len(shared)


def classify(rec: dict) -> str:
    """Site class from the plan's table (3.8): A/B/C1 good, C2/C3/D/F partial, others failed."""
    status = rec['status']
    if status == 'no_research_menu':
        return 'F'
    if status != 'ok':
        return 'X'
    if rec.get('area_source') == 'submenu':
        return 'A'
    if rec.get('area_source') == 'tabs':
        return 'B'
    norm = lambda u: (u or '').split('#')[0].rstrip('/')
    if not rec.get('research_url') or norm(rec['research_url']) == norm(rec.get('final_url')):
        return 'D'
    n = len(rec.get('overview') or '')
    return 'C1' if n >= GOOD_TEXT else 'C2' if n >= THIN_TEXT else 'C3'


def build(crawl: Path) -> dict:
    records = [json.loads(line) for line in crawl.read_text(encoding='utf-8').splitlines() if line.strip()]
    clean, n_shared = cleaner(records)
    queue = json.loads((ROOT / 'data/curation/queue.json').read_text(encoding='utf-8'))['entries']
    by_advisor: dict[str, list[dict]] = {}
    for rec in records:
        for aid in rec.get('advisor_ids') or []:
            by_advisor.setdefault(aid, []).append(rec)

    out = {}
    for e in queue:
        recs = by_advisor.get(e['advisor_id'], [])
        blocks, seen_text, areas = [], set(), []
        for si, rec in enumerate(recs):
            kind = classify(rec)
            research_text = len(rec.get('overview') or '') + sum(len(a['text']) for a in rec.get('areas', [])) + sum(len(t['text']) for t in rec.get('tabs', []))
            pieces = [('home', '홈 화면', rec.get('final_url') or rec['url'], rec.get('home'))]
            pieces.append(('research', '연구 페이지', rec.get('research_url'), rec.get('overview')))
            pieces += [('area', a['name'], a['url'], a['text']) for a in rec.get('areas', [])]
            pieces += [('tab', t['label'], t['page'], t['text']) for t in rec.get('tabs', [])]
            for bi, (source, label, url, text) in enumerate(pieces):
                text = clean(text)
                if len(text) < MIN_BLOCK or text in seen_text:
                    continue
                seen_text.add(text)
                if source in ('area', 'tab'):
                    keep = not NOT_AREA.match(label.strip())
                elif source == 'research':
                    keep = True
                else:   # home: only when the site gave little research text (C-14)
                    keep = research_text < GOOD_TEXT
                blocks.append({'id': f's{si}b{bi}', 'source': source, 'label': label, 'url': url, 'text': text, 'keep': keep})
            names = [a['name'] for a in rec.get('areas', [])] if rec.get('area_source') == 'submenu' else \
                    [t['label'] for t in rec.get('tabs', [])] if rec.get('area_source') == 'tabs' else []
            areas += [n.strip() for n in names if n.strip() and not NOT_AREA.match(n.strip()) and n.strip() not in areas]
        kinds = [classify(r) for r in recs]
        group = ('nolink' if not e['links'] and not recs else
                 'good' if any(k in ('A', 'B', 'C1') for k in kinds) else
                 'partial' if any(k in ('C2', 'C3', 'D', 'F') for k in kinds) else 'failed')
        out[e['advisor_id']] = {
            'group': group,
            'sites': [{'url': r['url'], 'final_url': r.get('final_url'), 'status': r['status'], 'class': classify(r),
                       'error': r.get('error'), 'image_heavy': bool(r.get('image_heavy')), 'image_alts': (r.get('image_alts') or [])[:10]}
                      for r in recs],
            'area_candidates': areas,
            'blocks': blocks,
        }
    groups = Counter(v['group'] for v in out.values())
    return {'crawl': str(crawl.relative_to(ROOT)) if crawl.is_relative_to(ROOT) else str(crawl),
            'shared_lines_removed': n_shared, 'groups': dict(groups), 'advisors': out}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--crawl', type=Path, default=DEFAULT_CRAWL)
    ap.add_argument('--out', type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    result = build(args.crawl.resolve())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
    blocks = sum(len(v['blocks']) for v in result['advisors'].values())
    print(f'교수 {len(result["advisors"])}명 · 덩어리 {blocks}개 · 공통 잡음 줄 {result["shared_lines_removed"]}종 제거 → {args.out}')
    print('묶음:', result['groups'])


if __name__ == '__main__':
    main()
