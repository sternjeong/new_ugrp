"""Build data/curation/queue.json: the review queue for the lab-data curation page.

One entry per record in data/final_labs.jsonl (professor or unmatched lab). Each entry carries
the link candidates already known, problem flags, a short excerpt of the crawled intro, and
OpenAlex author candidates (existing author ids, or a POSTECH name search for professors
without one) so a person can confirm them. See docs/plans/2026-10-15-data-curation.md.

    python3 tools/build_curation_queue.py                       # queue only
    python3 tools/build_curation_queue.py --page .local/curation_review.html   # also build the page
    python3 tools/build_curation_queue.py --offline             # skip OpenAlex (no candidates)

OpenAlex responses are cached in .local/openalex_cache/ so re-runs do not repeat requests.
OpenAlex needs a free API key for more than a small shared daily budget: set OPENALEX_API_KEY.
If the budget runs out mid-run, the queue is still written from the cache and marked incomplete.
Professor e-mail addresses are not copied into the queue (data README G-06).
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from romanize import SURNAME_VARIANTS, match_score, romanize_syllable  # noqa: E402
from normalize import department  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LABS = ROOT / 'data/final_labs.jsonl'
OUT = ROOT / 'data/curation/queue.json'
TEMPLATE = ROOT / 'tools/curation_review.html'
DUPS = ROOT / 'data/curation/duplicates.json'
CACHE = ROOT / '.local/openalex_cache'
OPENALEX = 'https://api.openalex.org'
POSTECH_ROR = '04xysgw12'

# Known problem cases from the 2026-10-15 diagnosis, always in the pilot set.
PILOT_FIXED = ['안지환', '박수진', '한세광', '이근배', '김형훈', '오용근', '심지훈', '고용송']
PILOT_SIZE = 20
PILOT_SEED = 2026

WEAK_MATCH = {'name_in_site_weak', 'site_llm_en_romanized', 'site_llm_not_in_researcher_db', 'subpath_of_lab_site'}
MENU_RE = re.compile(r'본문 바로가기|메인 콘텐츠로 건너뛰기|Skip to|top of page|LOGIN|SITEMAP|홈으로|Search this site')


def key_for(advisor_id: str) -> str:
    """Store-safe document id: hex ids as they are, others hashed."""
    if re.fullmatch(r'[0-9a-f]{32}', advisor_id):
        return advisor_id
    return 'x' + hashlib.sha1(advisor_id.encode()).hexdigest()[:20]


def flags_for(r: dict, shared: list[str]) -> list[str]:
    prof = r['professor']
    flags = []
    if r['advisor_id'].startswith('lab:'):
        flags.append('교수 미확인')
    elif r['advisor_id'].startswith('name:'):
        flags.append('연구자 DB에 없음(퇴임·이직 확인)')
    if not r['urls']:
        flags.append('사이트 없음')
    if any(u['status'] != 'ok' for u in r['urls']):
        flags.append('접근 실패 링크')
    if prof and set(prof['match']) & WEAK_MATCH:
        flags.append('교수–사이트 연결 근거 약함')
    if shared:
        flags.append('다른 교수와 같은 링크')
    intro = r['research_intro'] or ''
    if not intro:
        flags.append('연구소개 없음')
    else:
        if MENU_RE.search(intro[:400]):
            flags.append('연구소개에 메뉴 문구')
        if len(intro) < 300:
            flags.append('연구소개 짧음')
    if prof and not r['representative_papers']:
        flags.append('대표 논문 없음')
    return flags


def excerpt(text: str | None, n: int = 280) -> str:
    if not text:
        return ''
    t = re.sub(r'\s+', ' ', text).strip()
    return t[:n] + ('…' if len(t) > n else '')


# ---------------------------------------------------------------- OpenAlex
_network = {'on': True, 'misses': 0}


def get_json(path: str, params: dict) -> dict | None:
    """OpenAlex GET with an on-disk cache. The API key (OPENALEX_API_KEY) is not part of the cache key.
    After a 429 (daily budget spent) the run continues from the cache only."""
    url = f'{OPENALEX}/{path}?{urllib.parse.urlencode(params)}'
    cache = CACHE / (hashlib.sha1(url.encode()).hexdigest() + '.json')
    if cache.exists():
        return json.loads(cache.read_text())
    if not _network['on']:
        _network['misses'] += 1
        return None
    key = os.environ.get('OPENALEX_API_KEY')
    req = urllib.request.Request(url + (f'&api_key={key}' if key else ''),
                                 headers={'User-Agent': 'curri-curation/1.0 (POSTECH UGRP)'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
            CACHE.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(data))
            time.sleep(0.12)
            return data
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print('  OpenAlex 사용량 한도에 걸려 이후는 캐시만 씁니다. OPENALEX_API_KEY를 설정하거나 '
                      '한도가 풀린 뒤(UTC 자정) 다시 실행하세요.', file=sys.stderr)
                _network['on'] = False
                _network['misses'] += 1
                return None
            print(f'  OpenAlex 오류 {e.code}, 재시도 {attempt + 1}', file=sys.stderr)
        except Exception as e:  # timeouts, connection resets
            print(f'  OpenAlex 재시도 {attempt + 1}: {e}', file=sys.stderr)
        time.sleep(2 * (attempt + 1))
    _network['misses'] += 1
    return None


def short_id(openalex_id: str) -> str:
    return openalex_id.rsplit('/', 1)[-1]


def author_summary(a: dict) -> dict:
    insts = [i.get('display_name') for i in (a.get('last_known_institutions') or []) if i.get('display_name')]
    topics = [t.get('display_name') for t in (a.get('topics') or [])[:3]]
    return {
        'id': short_id(a['id']),
        'display_name': a.get('display_name') or '',
        'institutions': insts[:2],
        'works_count': a.get('works_count') or 0,
        'topics': topics,
    }


def authors_by_ids(ids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        data = get_json('authors', {'filter': 'openalex:' + '|'.join(chunk), 'per_page': 50,
                                    'select': 'id,display_name,works_count,last_known_institutions,topics'})
        for a in (data or {}).get('results', []):
            out[short_id(a['id'])] = author_summary(a)
    return out


def recent_works(author_id: str) -> list[dict]:
    data = get_json('works', {'filter': f'author.id:{author_id},type:article|review|preprint',
                              'sort': 'publication_date:desc', 'per_page': 3,
                              'select': 'title,publication_year'})
    return [{'title': w.get('title') or '', 'year': w.get('publication_year')}
            for w in (data or {}).get('results', [])]


def search_postech_authors(name_ko: str, name_en: str | None) -> list[dict]:
    """POSTECH-affiliated authors whose name matches the professor's name (score >= 0.85)."""
    # OpenAlex name search matches the spelling exactly (Hyounghun finds him, Hyeonghun does not),
    # so try the common spellings of the given name with each surname spelling.
    select = 'id,display_name,works_count,last_known_institutions,topics'
    queries = [name_en] if name_en else []
    if not re.search(r'[가-힣]', name_ko):   # registered under a Latin name (Soo Y. Chang, LIQIRUI)
        queries.append(name_ko)
    else:
        surnames = sorted(SURNAME_VARIANTS.get(name_ko[0], {romanize_syllable(name_ko[0])}))[:4]
        for given in given_name_spellings(name_ko[1:]):
            queries += [f'{given} {s}' for s in surnames]
    found: dict[str, dict] = {}
    for q in queries:
        data = get_json('authors', {'search': q, 'filter': f'affiliations.institution.ror:{POSTECH_ROR}',
                                    'per_page': 10, 'select': select})
        for a in (data or {}).get('results', []):
            shown = a.get('display_name') or ''
            score = 1.0 if name_en and shown.lower() == name_en.lower() else match_score(name_ko, shown)
            if score >= 0.85 and (a.get('works_count') or 0) >= 3:
                found[short_id(a['id'])] = author_summary(a)
    return sorted(found.values(), key=lambda a: -a['works_count'])[:4]


SYLLABLE_SWAPS = [('yeo', 'yeo', 'you', 'yo'), ('eo', 'eo', 'u', 'o'), ('eu', 'eu', 'u'), ('u', 'u', 'oo'),
                  ('ae', 'ae'), ('i', 'i', 'ee'), ('e', 'e', 'ei')]
INITIAL_SWAPS = {'g': 'k', 'd': 't', 'b': 'p', 'j': 'ch'}


def syllable_spellings(ch: str) -> list[str]:
    base = romanize_syllable(ch)
    out = [base]
    for pat, *alts in SYLLABLE_SWAPS:
        if pat in base:
            out = [s.replace(pat, alt, 1) for s in out for alt in alts]
            break
    if base[0] in INITIAL_SWAPS and len(base) > 1:
        out += [INITIAL_SWAPS[base[0]] + s[1:] for s in out]
    if base.startswith('s') and base[1:2] == 'i':
        out += ['sh' + s[1:] for s in out]
    return list(dict.fromkeys(out))[:4]


def given_name_spellings(given_ko: str) -> list[str]:
    """Common romanized spellings of a 1-2 syllable given name, joined and spaced (at most 12)."""
    parts = [syllable_spellings(c) for c in given_ko]
    combos = ['']
    for options in parts:
        combos = [c + o for c in combos for o in options]
    spaced = []
    if len(parts) == 2:
        spaced = [a + ' ' + b for a in parts[0] for b in parts[1]]
    return list(dict.fromkeys(combos[:8] + spaced[:4]))


# ---------------------------------------------------------------- build
def pick_pilot(entries: list[dict]) -> set[str]:
    chosen = [e['key'] for e in entries if e['name'] in PILOT_FIXED]
    rng = random.Random(PILOT_SEED)
    by_dept = defaultdict(list)
    for e in entries:
        if e['key'] not in chosen and e['kind'] == 'professor':
            by_dept[e['departments'][0]].append(e['key'])
    depts = sorted(by_dept)
    rng.shuffle(depts)
    for d in depts:
        if len(chosen) >= PILOT_SIZE:
            break
        chosen.append(rng.choice(by_dept[d]))
    return set(chosen)


def build(offline: bool) -> dict:
    recs = [json.loads(line) for line in LABS.open(encoding='utf-8')]
    url_owners = defaultdict(list)
    for r in recs:
        for u in r['urls']:
            url_owners[u['url'].rstrip('/').split('://')[-1].lower()].append(r['display_name'])

    entries = []
    for r in recs:
        prof = r['professor']
        shared = sorted({n for u in r['urls'] for n in url_owners[u['url'].rstrip('/').split('://')[-1].lower()]
                         if n != r['display_name']})
        kind = 'lab_only' if r['advisor_id'].startswith('lab:') else (
            'name_only' if r['advisor_id'].startswith('name:') else 'professor')
        entries.append({
            'key': key_for(r['advisor_id']),
            'advisor_id': r['advisor_id'],
            'kind': kind,
            'display_name': r['display_name'],
            'name': (prof or {}).get('name') or '',
            'name_en': (prof or {}).get('name_en') or '',
            'position': (prof or {}).get('position') or '',
            'departments': [department(d) for d in r['departments']],  # official names (CASES A-14)
            'lab_name': r['lab_name'] or '',
            'lab_name_en': r['lab_name_en'] or '',
            'links': [{'url': u['url'], 'status': u['status'], 'reason': u['review_reason'] or ''} for u in r['urls']],
            'match': (prof or {}).get('match') or [],
            'shared_with': shared,
            'flags': flags_for(r, shared),
            'intro_excerpt': excerpt(r['research_intro']),
            'db_papers': len(r['professor_papers']),
            'openalex': [],
            '_author_ids': (r['selection_meta'] or {}).get('openalex_author_ids') or [],
        })

    pilot = pick_pilot(entries)
    for e in entries:
        e['pilot'] = e['key'] in pilot

    if not offline:
        if not os.environ.get('OPENALEX_API_KEY'):
            print('OPENALEX_API_KEY가 없어 공용 일일 한도로 조회합니다. 설정 방법: docs/DEVELOPMENT.md "연구실 데이터 정제"',
                  file=sys.stderr)
        all_ids = sorted({short_id(i) for e in entries for i in e['_author_ids']})
        print(f'OpenAlex 저자 {len(all_ids)}명 조회')
        info = authors_by_ids(all_ids)
        # Pilot first, so a run cut short by the daily limit still covers the pilot set.
        for n, e in enumerate(sorted(entries, key=lambda e: not e['pilot']), 1):
            if e['_author_ids']:
                cands = [dict(info[short_id(i)], source='기존 선정') for i in e['_author_ids'] if short_id(i) in info]
            elif e['kind'] != 'lab_only' and e['name']:
                cands = [dict(a, source='이름 검색') for a in search_postech_authors(e['name'], e['name_en'] or None)]
            else:
                cands = []
            for c in cands:
                c['recent'] = recent_works(c['id'])
            e['openalex'] = cands
            if n % 50 == 0:
                print(f'  {n}/{len(entries)}')
    for e in entries:
        del e['_author_ids']
    if _network['misses']:
        print(f'OpenAlex 응답이 없는 요청 {_network["misses"]}건: 해당 후보 정보가 비어 있습니다.', file=sys.stderr)

    entries.sort(key=lambda e: (not e['pilot'], e['departments'][0], e['display_name']))
    return {
        'openalex_complete': not _network['misses'],
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': 'data/final_labs.jsonl',
        'count': len(entries),
        'flag_counts': dict(Counter(f for e in entries for f in e['flags']).most_common()),
        'entries': entries,
    }


def build_page(queue: dict, out: Path, prefill: Path | None = None, reviews: Path | None = None) -> None:
    """Inline the queue into the page; with a prefill file (tools/clean_crawl.py), attach each
    professor's crawl draft as entry['crawl']. With a reviews file (advisors.jsonl), inline the saved
    reviews so local mode starts from them (newer reviews in the browser are kept)."""
    if prefill and prefill.exists():
        drafts = json.loads(prefill.read_text(encoding='utf-8'))['advisors']
        queue = {**queue, 'entries': [{**e, 'crawl': drafts.get(e['advisor_id'])} for e in queue['entries']]}
        print(f'크롤링 초안 포함: {prefill}')
    payload = json.dumps(queue, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = TEMPLATE.read_text(encoding='utf-8').replace('/*__QUEUE__*/null', payload, 1)
    if reviews and reviews.exists():
        rows = [json.loads(l) for l in reviews.read_text(encoding='utf-8').splitlines() if l.strip()]
        seed = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        html = html.replace('/*__SEED__*/null', seed, 1)
        print(f'검토 기록 포함: {reviews} ({len(rows)}명)')
    if DUPS.exists():   # same lab entered twice; the page compares and merges them (사례집 A-10)
        groups = json.loads(DUPS.read_text(encoding='utf-8'))
        html = html.replace('/*__DUPS__*/null', json.dumps(groups, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'), 1)
        print(f'같은 연구실 묶음 포함: {len(groups["groups"])}개')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding='utf-8')
    print(f'검증 페이지 → {out} ({out.stat().st_size // 1024} KB)')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--offline', action='store_true', help='OpenAlex를 조회하지 않는다')
    ap.add_argument('--page', type=Path, help='검증 페이지 HTML을 만들 경로')
    ap.add_argument('--prefill', type=Path, default=ROOT / '.local/curation/prefill.json',
                    help='tools/clean_crawl.py가 만든 크롤링 초안(있으면 페이지에 넣는다)')
    ap.add_argument('--reviews', type=Path, default=ROOT / 'data/curation/advisors.jsonl',
                    help='검토 기록(있으면 페이지에 넣어 로컬 모드가 이 기록에서 시작한다)')
    args = ap.parse_args()
    queue = build(args.offline)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(queue, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'대기열 {queue["count"]}건 → {OUT.relative_to(ROOT)}')
    print('플래그:', queue['flag_counts'])
    if args.page:
        build_page(queue, args.page, args.prefill, args.reviews)


if __name__ == '__main__':
    main()
