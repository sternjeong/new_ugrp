"""Compare crawled research pages with what reviewers pasted by hand.

For each professor that has both a verified review (data/curation/advisors.jsonl, intro_text)
and a crawl record (.local/crawl/research_pages.jsonl from tools/crawl_research_pages.cjs):

- coverage: share of pasted lines (30+ characters) that also appear in the crawled text
- extra: crawled characters that the reviewer did not paste (other text the crawler took)
- areas: whether the crawler's research areas (sub-menu labels) match the reviewer's research_areas

    python3 tools/compare_crawl.py
    python3 tools/compare_crawl.py --crawl .local/crawl/research_pages.jsonl --show-missing
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_LINE = 30


def norm(text: str) -> str:
    return re.sub(r'[\W_]+', '', (text or '').lower())


def lines(text: str) -> list[str]:
    return [line.strip() for line in (text or '').split('\n') if len(norm(line)) >= MIN_LINE]


def crawled_text(rec: dict) -> str:
    return '\n'.join([rec.get('home') or '', rec.get('overview') or '']
                     + [a['text'] for a in rec.get('areas', [])] + [t['text'] for t in rec.get('tabs', [])])


def crawled_areas(rec: dict) -> list[str]:
    if rec.get('areas'):
        return [a['name'] for a in rec['areas']]
    return [t['label'] for t in rec.get('tabs', [])] if rec.get('area_source') == 'tabs' else []


def merge(recs: list[dict]) -> dict:
    """One professor may have several sites (joint lab + personal page): compare against all of them."""
    order = ['ok', 'no_research_menu', 'empty', 'private', 'error']
    return {
        'status': min((r['status'] for r in recs), key=order.index),
        'home': '\n'.join(r.get('home') or '' for r in recs),
        'overview': '\n'.join(r.get('overview') or '' for r in recs),
        'areas': [a for r in recs for a in r.get('areas', [])],
        'tabs': [t for r in recs for t in r.get('tabs', [])],
        'area_source': next((r.get('area_source') for r in recs if r.get('area_source')), None),
    }


def compare(review: dict, rec: dict) -> dict:
    pasted = lines(review.get('intro_text'))
    crawled = crawled_text(rec)
    c = norm(crawled)
    hit = [line for line in pasted if norm(line)[:80] in c]
    p = norm(review.get('intro_text'))
    extra = [line for line in lines(crawled) if norm(line)[:80] not in p]
    mine = {norm(a) for a in review.get('research_areas') or []}
    theirs = {norm(a) for a in crawled_areas(rec)}
    return {
        'status': rec['status'],
        'coverage': len(hit) / len(pasted) if pasted else None,
        'pasted_chars': sum(len(line) for line in pasted),
        'crawled_chars': len(crawled),
        'extra_chars': sum(len(line) for line in extra),
        'areas_same': (mine == theirs) if mine else None,
        'areas_reviewer': review.get('research_areas') or [],
        'areas_crawler': crawled_areas(rec),
        'missing': [line for line in pasted if line not in hit],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--advisors', type=Path, default=ROOT / 'data/curation/advisors.jsonl')
    ap.add_argument('--crawl', type=Path, default=ROOT / '.local/crawl/research_pages.jsonl')
    ap.add_argument('--show-missing', action='store_true', help='크롤러가 놓친 붙여넣기 줄을 보여준다')
    args = ap.parse_args()

    reviews = {r['advisor_id']: r for r in map(json.loads, args.advisors.read_text().splitlines()) if r.get('intro_text')}
    by_advisor: dict[str, list[dict]] = {}
    for r in map(json.loads, args.crawl.read_text().splitlines()):
        for aid in r.get('advisor_ids') or [r.get('advisor_id')]:   # site records (v2) or professor records (v1)
            by_advisor.setdefault(aid, []).append(r)
    crawls = {aid: merge(rs) for aid, rs in by_advisor.items()}
    names = {e['advisor_id']: e['display_name'] for e in json.loads((ROOT / 'data/curation/queue.json').read_text())['entries']}
    both = [a for a in reviews if a in crawls]
    print(f'검토 {len(reviews)}명 · 크롤링 {len(crawls)}곳 · 비교 가능 {len(both)}명\n')
    print(f'{"교수":<28} {"크롤링 상태":<17} {"포함률":>6} {"붙여넣기":>8} {"크롤링":>8} {"추가":>7}  분야 일치')
    results = []
    for aid in sorted(both, key=lambda a: names.get(a, a)):
        r = compare(reviews[aid], crawls[aid])
        results.append(r)
        cov = '-' if r['coverage'] is None else f'{r["coverage"]:.0%}'
        same = {True: '같음', False: '다름', None: '-'}[r['areas_same']]
        print(f'{names.get(aid, aid)[:28]:<28} {r["status"]:<17} {cov:>6} {r["pasted_chars"]:>8} {r["crawled_chars"]:>8} {r["extra_chars"]:>7}  {same}')
        if r['areas_same'] is False:
            print(f'    검토자: {r["areas_reviewer"]}\n    크롤러: {r["areas_crawler"]}')
        if args.show_missing:
            for line in r['missing'][:8]:
                print('    놓침:', line[:100])
    scored = [r['coverage'] for r in results if r['coverage'] is not None]
    if scored:
        good = sum(c >= 0.9 for c in scored)
        print(f'\n포함률 90% 이상 {good}/{len(scored)}명 · 평균 {sum(scored) / len(scored):.0%}')


if __name__ == '__main__':
    main()
