"""Check each confirmed OpenAlex profile against the professor's own paper list (data/curation/CASES.md D-11).

The university researcher search (POSTECH 연구자 검색) lists every professor's papers; the crawl kept them in
data/final_labs.jsonl as `professor_papers` (data README 4.6). That list is kept by the school, not built by
OpenAlex, so it is an independent answer to "whose papers are these". For every verified record this

  1. matches the English titles of the list against all works of each OpenAlex profile on the record
     (titles compared as lowercase letters and digits only: the list drops hyphens, `AvianInspired`),
  2. when no profile is confirmed, or the profiles cover little of the list, searches OpenAlex for unmatched
     titles and collects the authors with the professor's name on those works (profiles that were missed:
     split profiles D-04, the wrong profile picked D-09, records with no profile),
  3. gives each profile a verdict and suggests what to remove or add. `--apply` writes the suggestions to
     data/curation/lab_overrides.json (`openalex_author_ids`, with the numbers as the reason); the review records
     stay as they were saved. Records the rules cannot settle are listed under `review` for a person.

    python3 tools/match_openalex_papers.py            # writes data/curation/openalex_paper_match.json
    python3 tools/match_openalex_papers.py --offline  # cache only
    python3 tools/match_openalex_papers.py --apply    # also write the remove/add suggestions to lab_overrides.json

Responses are cached in .local/openalex_cache/ (shared with build_curation_queue.py). Set OPENALEX_API_KEY.
"""
import argparse
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_curation_queue as q  # noqa: E402
import normalize as n  # noqa: E402
from check_openalex_profiles import name_matches  # noqa: E402
from romanize import match_score  # noqa: E402

ROOT = q.ROOT
LABS = ROOT / 'data/final_labs.jsonl'
REVIEWS = ROOT / 'data/curation/advisors.jsonl'
OUT = ROOT / 'data/curation/openalex_paper_match.json'

MIN_KEY = 20          # shorter titles ("Editorial", "Preface") match too many unrelated works
CONFIRM_HITS = 3      # list papers found in a profile that confirm it, or
CONFIRM_SHARE = 0.2   # this share of a short list
LOW_COVERAGE = 0.25   # below this share of the list, look for profiles that were missed
SEARCH_TITLES = 8     # unmatched titles searched per record (newest first)
ADD_HITS = 5          # a found profile is suggested when it holds at least this many list papers
FRAGMENT_WORKS = 10   # a weak profile with the professor's name is a split piece (D-04) when this small, or when
FRAGMENT_SHARE = 0.1  # this share of its works is on the list; a big one with a paper or two is a namesake (이병주)
SAME_NAME = 0.9       # name score for adding or keeping a profile; co-authors' profiles also hold the list papers
                      # and some score 0.85 (김석 ~ "Seungbeom Kim", 김종환 ~ "Jun-Ho Kim"), the right ones 0.91+


def key(title: str | None) -> str:
    return re.sub(r'[^a-z0-9]', '', re.sub(r'<[^>]+>', '', title or '').lower())


def english(title: str | None) -> bool:
    return len(re.findall(r'[A-Za-z]{2,}', title or '')) >= 4


def db_titles(src: dict) -> dict[str, dict]:
    """The professor's list: English titles only (OpenAlex rarely has the Korean journals), one per title."""
    out = {}
    for p in src.get('professor_papers') or []:
        k = key(p.get('title'))
        if english(p.get('title')) and len(k) >= MIN_KEY and k not in out:
            out[k] = {'title': p['title'], 'year': p.get('year') if 1950 <= (p.get('year') or 0) <= 2026 else None}
    return out


def profile(author_id: str) -> dict | None:
    a = q.get_json(f'authors/{author_id}', {'select': 'id,display_name,works_count'})
    if not a:
        return None
    works, page = [], 1
    while len(works) < min(a.get('works_count') or 0, 10000):
        data = q.get_json('works', {'filter': f'author.id:{author_id}', 'per_page': 200, 'page': page,
                                    'select': 'id,title,publication_year'})
        batch = (data or {}).get('results') or []
        if not batch:
            break
        works += batch
        page += 1
    return {'id': author_id, 'display_name': a.get('display_name') or '', 'works_count': a.get('works_count') or 0,
            'keys': {key(w.get('title')) for w in works}}


def verdict(hits: int, works: int, listed: int) -> str:
    if works == 0:
        return 'empty'
    if hits >= CONFIRM_HITS or (hits and hits >= CONFIRM_SHARE * listed):
        return 'confirmed'
    if hits:
        return 'weak'
    return 'no_match' if listed >= 5 else 'unverifiable'


def search_authors(titles: list[dict], name_ko: str, name_en: str) -> Counter:
    """Authors with the professor's name on OpenAlex works whose title is exactly a list title."""
    found = Counter()
    for t in titles:
        words = ' '.join(re.sub(r'[^\w\s]', ' ', t['title']).split()[:15])
        data = q.get_json('works', {'filter': f'title.search:{words}', 'per_page': 5,
                                    'select': 'id,title,authorships'})
        for w in (data or {}).get('results') or []:
            if key(w.get('title')) != key(t['title']):
                continue
            for au in w.get('authorships') or []:
                a = au.get('author') or {}
                if a.get('id') and name_matches(name_ko, name_en, a.get('display_name') or ''):
                    found[q.short_id(a['id'])] += 1
                    break
    return found


def clean_name(shown: str) -> str:
    tokens = (shown or '').split()
    half = len(tokens) // 2
    if half and tokens[:half] == tokens[half:]:  # the name twice: "Haewook Han Haewook Han"
        tokens = tokens[:half]
    return ' '.join(tokens)


def flat(name: str) -> str:
    return re.sub(r'[^a-z]', '', clean_name(name).lower())


def same_name(name_ko: str, name_en: str, shown: str, hits: int = 0, listed: int = 0) -> bool:
    """The profile carries the professor's own name, not a co-author's. A spelling the romanizer does not know
    (이기택 ~ "Kitack Lee", D-02) still counts when the profile holds a large share of the list."""
    words = lambda x: sorted(re.sub(r'[^a-z ]', '', re.sub(r'[-‐]', '', (x or '').lower())).split())
    shown = clean_name(shown)
    if not shown:
        return False
    if name_en and (flat(shown) == flat(name_en) or words(shown) == words(name_en)):
        return True
    score = match_score(name_ko, shown)
    return score >= SAME_NAME or (score >= 0.7 and hits >= ADD_HITS and hits >= 0.3 * listed)


def fragment(p: dict) -> bool:
    return p['same_name'] and (p['works_count'] <= FRAGMENT_WORKS or p['hits'] >= FRAGMENT_SHARE * p['works_count'])


def check(src: dict, r: dict, ids: list[str]) -> dict:
    prof = src.get('professor') or {}
    name_ko = prof.get('name') or r.get('pi_name_ko') or ''
    name_en = prof.get('name_en') or r.get('pi_name_en') or ''
    listed = db_titles(src)
    out = {'advisor_id': r['advisor_id'], 'name': name_ko, 'listed': len(listed), 'author_ids': ids,
           'profiles': [], 'coverage': None, 'candidates': [], 'remove': [], 'add': [], 'review': []}
    seen = set()
    for i in ids:
        p = profile(i)
        if not p:
            out['review'].append(f'{i}: OpenAlex에서 프로필을 불러오지 못함')
            continue
        hit = p['keys'] & set(listed)
        seen |= hit
        out['profiles'].append({'id': i, 'display_name': p['display_name'], 'works_count': p['works_count'],
                                'hits': len(hit), 'own_share': round(len(hit) / p['works_count'], 2) if p['works_count'] else None,
                                'verdict': verdict(len(hit), p['works_count'], len(listed))})
    out['coverage'] = round(len(seen) / len(listed), 2) if listed else None
    verdicts = [p['verdict'] for p in out['profiles']]
    if listed and ('confirmed' not in verdicts or out['coverage'] < LOW_COVERAGE):
        unmatched = sorted((v for k, v in listed.items() if k not in seen), key=lambda v: -(v['year'] or 0))
        for cid, votes in search_authors(unmatched[:SEARCH_TITLES], name_ko, name_en).most_common(3):
            if cid in ids:
                continue
            p = profile(cid)
            if p:
                hit = len(p['keys'] & set(listed))
                out['candidates'].append({'id': cid, 'display_name': p['display_name'], 'works_count': p['works_count'],
                                          'votes': votes, 'hits': hit})
    best = max((p['hits'] for p in out['profiles']), default=0)
    for c in out['candidates']:
        c['same_name'] = same_name(name_ko, name_en, c['display_name'], c['hits'], len(listed))
        if c['hits'] >= ADD_HITS and c['hits'] >= 2 * best and c['same_name']:
            out['add'].append(c['id'])
        elif c['hits'] >= CONFIRM_HITS and c['same_name']:
            out['review'].append(f"{c['id']} ({c['display_name']}): 목록 논문 {c['hits']}편이 있는 프로필이 기록에 없음")
        elif c['hits'] >= ADD_HITS:
            out['review'].append(f"{c['id']} ({c['display_name']}): 목록 논문 {c['hits']}편이 있지만 이름 표기가 달라 "
                                 f"공저자 프로필일 수 있음(D-02 표기 변형이면 추가)")
    confirmed_after = 'confirmed' in verdicts or bool(out['add'])
    # the spelling on a profile the list confirmed is the professor's, even if the romanizer misses it (한해욱 Haewook)
    for p in out['profiles']:
        p['same_name'] = same_name(name_ko, name_en, p['display_name'], p['hits'], len(listed))
    known = {flat(p['display_name']) for p in out['profiles']
             if p['verdict'] == 'confirmed' and (p['same_name'] or p['hits'] >= 0.3 * len(listed))}
    known |= {flat(c['display_name']) for c in out['candidates'] if c['id'] in out['add']}
    for p in out['profiles']:
        p['same_name'] = p['same_name'] or flat(p['display_name']) in known
    best_own = max([p['hits'] for p in out['profiles'] if p['same_name']]
                   + [c['hits'] for c in out['candidates'] if c['id'] in out['add']], default=0)
    for p in out['profiles']:
        if not p['same_name'] and p['hits'] < best_own and p['verdict'] != 'empty':
            # another person's profile that shares co-authored papers; a profile with the professor's name holds
            # more of the list (송재용 ~ "Jinhee Song" 3, "Jae Yong Song" 12)
            out['remove'].append(p['id'])
        elif p['verdict'] == 'empty':
            out['remove'].append(p['id'])  # no works: nothing to lose (D-10)
        elif confirmed_after and (p['verdict'] == 'no_match' or (p['verdict'] == 'weak' and not fragment(p))):
            # another profile holds the list; this one has none of it, or is an initials profile ("J. H. Seo")
            # that only shares a co-authored paper (이병주, 송재용, 김종환 cases)
            out['remove'].append(p['id'])
        elif not confirmed_after and p['verdict'] in ('no_match', 'weak'):
            out['review'].append(f"{p['id']} ({p['display_name']}): 목록 {len(listed)}편 중 {p['hits']}편만 있음")
        # a weak profile with the professor's name next to a confirmed one is a small split piece (D-04): kept
    return out


def apply(todo: list[dict], overrides: dict) -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    for x in todo:
        keep = [i for i in x['author_ids'] if i not in x['remove']] + x['add']
        said = []
        for p in x['profiles']:
            if p['id'] in x['remove']:
                said.append(f"{p['id']}({p['display_name']}, {p['works_count']}편 중 목록 논문 {p['hits']}편) 뺌")
        for c in x['candidates']:
            if c['id'] in x['add']:
                said.append(f"{c['id']}({c['display_name']}, {c['works_count']}편 중 목록 논문 {c['hits']}편) 더함")
        entry = overrides.setdefault(x['advisor_id'], {})
        entry['openalex_author_ids'] = keep
        why = ', '.join(said)
        entry['openalex_why'] = (entry['openalex_why'] + '; 다시 대조: ' + why if entry.get('openalex_why') else
                                 f"학교 연구자 검색 논문 목록 {x['listed']}편과 제목 대조(사례집 D-11): " + why)
        entry['openalex_source'] = 'data/curation/openalex_paper_match.json'
        entry.setdefault('decided', today)
    n.OVERRIDES.write_text(json.dumps(overrides, ensure_ascii=False, indent=1) + '\n')
    print(f'  {len(todo)}개 기록의 OpenAlex 프로필을 {n.OVERRIDES.relative_to(ROOT)}에 적었어요')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offline', action='store_true', help='cache only, no OpenAlex requests')
    ap.add_argument('--out', type=Path, default=OUT)
    ap.add_argument('--apply', action='store_true', help='write the suggestions to data/curation/lab_overrides.json')
    args = ap.parse_args()
    if args.offline:
        q._network['on'] = False
    src = {json.loads(line)['advisor_id']: json.loads(line) for line in LABS.open()}
    overrides = n.load_overrides()
    reviews = [r for r in (json.loads(line) for line in REVIEWS.open()) if r['status'] == 'verified']
    # one OpenAlex round trip takes about a second; six records at a time stays under the API's 10 requests/s
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda r: check(src[r['advisor_id']], r, n.openalex_ids(r, overrides.get(r['advisor_id'], {}))),
                             reviews))
    count = Counter(p['verdict'] for x in rows for p in x['profiles'])
    out = {
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': 'data/curation/advisors.jsonl (status verified) + lab_overrides.json, '
                  'data/final_labs.jsonl professor_papers',
        'thresholds': {'min_key': MIN_KEY, 'confirm_hits': CONFIRM_HITS, 'confirm_share': CONFIRM_SHARE,
                       'low_coverage': LOW_COVERAGE, 'search_titles': SEARCH_TITLES, 'add_hits': ADD_HITS,
                       'same_name': SAME_NAME, 'fragment_works': FRAGMENT_WORKS,
                       'fragment_share': FRAGMENT_SHARE},
        'verdicts': dict(count),
        'records': rows,
    }
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    todo = [x for x in rows if x['remove'] or x['add']]
    if args.apply and todo:
        apply(todo, overrides)
    print(f"기록 {len(rows)}개, 프로필 {sum(count.values())}개: {dict(count)} · 고칠 제안 {len(todo)}개 기록, "
          f"사람 확인 {sum(1 for x in rows if x['review'])}개 기록 → {args.out}")
    if q._network['misses']:
        print(f"  캐시에 없어 건너뛴 요청 {q._network['misses']}개", file=sys.stderr)


if __name__ == '__main__':
    main()
