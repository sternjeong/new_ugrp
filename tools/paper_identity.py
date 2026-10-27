"""Decide for every professor-paper pair whether the paper is the professor's (docs/plans/2026-10-27-paper-identity.md).

The unit is the pair, not the OpenAlex profile (CASES D-16). A profile only brings candidates: its works since 2018,
the works whose titles appear in the research intro, and works found by searching the school list's titles
(D-17: works whose author has no OpenAlex id). Each pair gets one status with the evidence behind it:

  confirmed  school_list  a title on the professor's school list (data README 4.6), the same year (or a one-year
                          gap a Crossref date explains), no contradicting venue or version, and one author on the
                          paper whose name, as the paper's source gives it (`raw_author_name`), is the professor's
                          (or the spelling learned from the list-matched records when the romanizer misses it, D-20)
             orcid        the author's ORCID as the paper's source gives it (`raw_orcid`) is the professor's ORCID,
                          known only when 3+ list-confirmed papers carry it and no other ORCID competes (D-18)
             review       a person checked it (data/curation/paper_identity_reviews.jsonl)
  excluded               the author with the professor's name carries another ORCID than the professor's
  held                   anything else: no evidence (a profile, a POSTECH affiliation or a title in the intro is
                          not evidence), an unclear author, a year, venue or version that does not fit, or an
                          author two labs claim

Only confirmed pairs reach data/papers.jsonl (tools/select_papers.py) and anything built from it. A held pair is
a lack of evidence, not a verdict: labs may end with fewer than 10 papers or none.

Lookups go out only where the cache cannot answer: Crossref dates for one-year gaps, and title searches for labs
short of confirmed papers (no confirmed paper, then none since 2024, then fewer than 10), newest titles first,
stopping when the lab is covered. A lookup that failed is not stored as "nothing found".

    python3 tools/paper_identity.py              # writes data/curation/paper_identity.jsonl
    python3 tools/paper_identity.py --offline    # cache only
    python3 tools/paper_identity.py --check      # fails if the file is not what the inputs give (cache only)
    python3 tools/paper_identity.py --search-budget 500   # at most this many new title searches (default 3000)

Responses are cached in .local/openalex_cache/ and .local/crossref_meta/. Set OPENALEX_API_KEY.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_curation_queue as q  # noqa: E402
from match_openalex_papers import MIN_KEY, english, key  # noqa: E402
from romanize import SURNAME_VARIANTS, canon, match_score, romanize_syllable  # noqa: E402

ROOT = q.ROOT
LABS = ROOT / 'data/labs.jsonl'
SOURCE = ROOT / 'data/final_labs.jsonl'
OUT = ROOT / 'data/curation/paper_identity.jsonl'
REVIEWS = ROOT / 'data/curation/paper_identity_reviews.jsonl'
CROSSREF_META = ROOT / '.local/crossref_meta'

RULES = 'identity-v1'
SINCE, RECENT, TARGET = 2018, 2024, 10
KEEP_TYPES = {'article', 'conference-paper', 'review', 'preprint', 'letter', 'book-chapter'}
SELECT = ('id,doi,title,publication_year,publication_date,type,authorships,abstract_inverted_index,primary_topic,'
          'fwci,cited_by_count,primary_location,is_retracted')
NAME_MIN = 0.8     # romanizer score for "this author has the professor's name" ("Byoungwoo Kang" 0.857, "Taiha Joo" 0.8)
NAME_EXACT = 0.95  # one author this close wins over co-authors with similar names ("Jeong Wook Lee" over "Joongoo Lee")
ORCID_MIN = 3      # list-confirmed papers that must carry the same ORCID before it counts as the professor's
SPELLING_SHARE = 0.8  # share of list-matched records a spelling needs before it counts as the professor's
CITE_KEY = 30
SEARCH_PER_LAB, SEARCH_ROUND = 40, 10  # new title searches per lab, and per round before judging again
VENUE_STOP = set('the of and on in for a an at to proceedings proc international annual amp digest technical part '
                 'edition series volume vol conference conf meeting symposium'.split())
PREPRINT_VENUES = ('arxiv', 'biorxiv', 'medrxiv', 'chemrxiv', 'ssrn', 'research square', 'preprints')
SERIES = ('lecture notes', 'proceedings of spie', 'progress in biomedical optics', 'optics infobase',
          'communications in computer and information science', 'advances in intelligent systems',
          'springer proceedings')
_stats = Counter()


# ---------------------------------------------------------------- names, titles, venues

def flat(name: str | None) -> str:
    return re.sub(r'[^a-z]', '', (name or '').lower())


def name_score(prof: dict, shown: str | None) -> float:
    if not shown:
        return 0.0
    if prof.get('name_en') and flat(shown) == flat(prof['name_en']):
        return 1.0
    ko = prof.get('name_ko') or prof.get('name_en') or ''
    return match_score(ko, shown) if ko else 0.0


def ukey(title: str | None) -> str:
    """Title key that keeps non-Latin letters and symbols (ϵ, α, 한글), for telling apart titles `key` folds together."""
    t = unicodedata.normalize('NFKC', re.sub(r'<[^>]+>', '', title or '')).casefold()
    return ''.join(ch for ch in t if ch.isalnum())


def unicode_clash(a: str | None, b: str | None) -> bool:
    """Both titles carry non-Latin characters and they differ: the ASCII key hides a real difference (D-19)."""
    extra = lambda t: ''.join(ch for ch in ukey(t) if not ('a' <= ch <= 'z' or '0' <= ch <= '9'))
    xa, xb = extra(a), extra(b)
    return bool(xa and xb and xa != xb)


def venue_tokens(name: str | None) -> set[str]:
    plain = unicodedata.normalize('NFKD', name or '').encode('ascii', 'ignore').decode()  # Poincaré -> Poincare
    words = re.findall(r'[a-z]+', plain.lower().replace('&', ' and '))
    return {w for w in words if w not in VENUE_STOP and len(w) > 1}


def same_word(a: str, b: str) -> bool:
    """`statistiques` ~ `statistics`, `bengineering` ~ `engineering` (the list glues `Part B` to the next word)."""
    if min(len(a), len(b)) < 3:
        return a == b
    if a.startswith(b) or b.startswith(a) or (min(len(a), len(b)) >= 4 and (a in b or b in a)):
        return True
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n >= 5


def acronyms(name: str | None) -> set[str]:
    return {a.lower() for a in re.findall(r'\(([A-Za-z]{2,10})\)', name or '')} | \
           {w.lower() for w in re.findall(r'\b[A-Z]{3,8}\b', name or '')}


def venues_agree(a: str | None, b: str | None) -> bool | None:
    """None when either side has no venue (nothing to compare), else whether the names can be the same venue.
    The school list writes `MATERIALS SCIENCE amp ENGINEERING RREPORTS`, `ACS Applied Materials Interfaces`;
    OpenAlex writes series names (`neural information processing systems`) and ISO abbreviations."""
    ta, tb = venue_tokens(a), venue_tokens(b)
    if not ta or not tb or any(s in (x or '').lower() for x in (a, b) for s in SERIES):
        return None  # a book series names no venue: LNCS holds ECCV, MICCAI and ACCV alike
    if acronyms(a) & (acronyms(b) | tb) or acronyms(b) & (acronyms(a) | ta):
        return True
    short, long_ = sorted((ta, tb), key=len)
    hit = sum(1 for w in short if any(same_word(w, v) for v in long_))
    return hit / len(short) >= 0.6


def is_preprint(venue: str | None, kind: str | None, source_type: str | None) -> bool:
    return kind == 'preprint' or source_type == 'repository' or any(p in (venue or '').lower() for p in PREPRINT_VENUES)


def norm_orcid(value: str | None) -> str | None:
    m = re.search(r'(\d{4}-\d{4}-\d{4}-\d{3}[\dX])', value or '')
    return m.group(1) if m else None


def norm_doi(value: str | None) -> str | None:
    return re.sub(r'^https?://(dx\.)?doi\.org/', '', value).lower() if value else None


def school_list(src: dict) -> dict[str, list[dict]]:
    """English titles of the school list, all entries per title (a conference and a journal version share one)."""
    out = defaultdict(list)
    for p in src.get('professor_papers') or []:
        k = key(p.get('title'))
        if english(p.get('title')) and len(k) >= MIN_KEY:
            out[k].append(p)
    return out


# ---------------------------------------------------------------- lookups

def works_since(author_id: str) -> list[dict]:
    """The same requests as tools/select_papers.py, so the cache answers them."""
    out, page = [], 1
    while True:
        data = q.get_json('works', {'filter': f'author.id:{author_id},from_publication_date:{SINCE}-01-01',
                                    'per_page': 100, 'page': page, 'select': SELECT})
        batch = (data or {}).get('results') or []
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def works_by_title(author_id: str) -> dict[str, str]:
    found, page = {}, 1
    while True:
        data = q.get_json('works', {'filter': f'author.id:{author_id}', 'per_page': 200, 'page': page,
                                    'select': 'id,title,publication_year'})
        batch = (data or {}).get('results') or []
        for w in batch:
            found.setdefault(key(w.get('title')), q.short_id(w['id']))
        if len(batch) < 200:
            return found
        page += 1


def works_by_ids(ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), 50):
        data = q.get_json('works', {'filter': 'openalex:' + '|'.join(sorted(ids[i:i + 50])), 'per_page': 50,
                                    'select': SELECT})
        out += (data or {}).get('results') or []
    return out


def title_query(title: str) -> dict:
    words = ' '.join(re.sub(r'[^\w\s]', ' ', title).split()[:15])
    return {'filter': f'title.search:{words}', 'per_page': 5, 'select': SELECT}


def cached(path: str, params: dict) -> bool:
    url = f'{q.OPENALEX}/{path}?{urllib.parse.urlencode(params)}'
    return (q.CACHE / (hashlib.sha1(url.encode()).hexdigest() + '.json')).exists()


def search_title(title: str) -> list[dict] | None:
    """Works with exactly this title. None when the request failed or was not made (offline, no budget)."""
    params = title_query(title)
    if not cached('works', params):
        if not q._network['on'] or _stats['search_budget'] <= 0:
            _stats['search_skipped'] += 1
            return None
        _stats['search_budget'] -= 1
        _stats['search_calls'] += 1
    else:
        _stats['search_cache_hits'] += 1
    data = q.get_json('works', params)
    if data is None:
        return None
    return [w for w in data.get('results') or [] if key(w.get('title')) == key(title)]


def crossref_years(doi: str | None) -> set[int] | None:
    """Years of the publication dates Crossref holds (online, print, issued). None when unknown (offline, failed)."""
    if not doi:
        return set()
    cache = CROSSREF_META / (hashlib.sha1(doi.encode()).hexdigest() + '.json')
    if cache.exists():
        data = json.loads(cache.read_text())
        _stats['crossref_cache_hits'] += 1
    elif not q._network['on']:
        _stats['crossref_skipped'] += 1
        return None
    else:
        req = urllib.request.Request('https://api.crossref.org/works/' + urllib.parse.quote(doi),
                                     headers={'User-Agent': 'curri-curation/1.0 (POSTECH UGRP)'})
        data = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    m = json.loads(resp.read()).get('message') or {}
                data = {f: m.get(f) for f in ('published-online', 'published-print', 'issued', 'published')}
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    data = {}  # Crossref does not know the DOI: an answer, so it is cached
                    break
            except Exception:
                pass
            time.sleep(2 * (attempt + 1))
        _stats['crossref_calls'] += 1
        if data is None:
            return None  # a failed request is not stored as "no dates"
        CROSSREF_META.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data))
        time.sleep(0.05)
    years = set()
    for f in data.values():
        for parts in (f or {}).get('date-parts') or []:
            if parts and parts[0]:
                years.add(int(parts[0]))
    return years


# ---------------------------------------------------------------- judging

def usable(w: dict) -> bool:
    return bool(w.get('title')) and not w.get('is_retracted') and w.get('type') in KEEP_TYPES


def surname_fits(prof: dict, shown: str) -> bool:
    """A token of the name can be the professor's surname: `Choie` for 최, `Kam` for 감 (spellings D-02 lacks)."""
    ko = prof.get('name_ko') or ''
    if not re.search(r'[가-힣]', ko):
        return bool(set(re.findall(r'[a-z]+', ko.lower())) & set(re.findall(r'[a-z]+', shown.lower())))
    forms = {canon(v) for v in SURNAME_VARIANTS.get(ko[0], set()) | {romanize_syllable(ko[0])}}
    return any(canon(t).startswith(f) or f.startswith(canon(t)) for t in re.findall(r'[A-Za-z]{2,}', shown)
               for f in forms if len(f) >= 2)


def learned_spelling(prof: dict, records: list[dict]) -> str | None:
    """(CASES D-20) The professor's own spelling, as the school list shows it: one spelling on 80%+ of 3+ list-matched records,
    with the professor's surname, and no other spelling on half of them ("Kitack Lee" on 55 of 55 for 이기택)."""
    if len(records) < ORCID_MIN:
        return None
    # only for a spelling the romanizer misses: when the name rule already finds the professor on half the records,
    # a frequent co-author with the same surname must not become "the professor"
    if sum(1 for w in records if find_author(prof, w, None)[0] is not None) >= 0.5 * len(records):
        return None
    counts = Counter()
    for w in records:
        counts.update({flat(a.get('raw_author_name')) for a in w.get('authorships') or [] if a.get('raw_author_name')})
    shown = {flat(a.get('raw_author_name')): a.get('raw_author_name') for w in records for a in w.get('authorships') or []}
    fits = [(n, c) for n, c in counts.most_common() if n and surname_fits(prof, shown[n])]
    if not fits:
        return None
    (top, n), others = fits[0], fits[1:]
    if n >= ORCID_MIN and n >= SPELLING_SHARE * len(records) and not any(c >= 0.5 * len(records) for _, c in others):
        return top
    return None


def find_author(prof: dict, w: dict, orcid: str | None, spelling: str | None = None) -> tuple[int | None, str | None]:
    """Index of the professor among the paper's authors, or (None, why). Names come from the paper's source, not
    from the profile it was linked to: OpenAlex linked "Jin Young Kim" on a paper to the profile "Chulhong Kim"."""
    found, seen = [], set()
    for i, a in enumerate(w.get('authorships') or []):
        raw = a.get('raw_author_name') or ''
        s = 1.0 if spelling and flat(raw) == spelling else name_score(prof, raw)
        ro = norm_orcid(a.get('raw_orcid'))
        if s < NAME_MIN and not (orcid and ro == orcid and s > 0):
            continue
        same = ((a.get('author') or {}).get('id'), flat(raw))
        if same in seen:  # OpenAlex lists some authors twice ("Dong Sung Kim", "Dong Sung Kim", one profile)
            continue
        seen.add(same)
        found.append((i, s, ro))
    if orcid:
        by_orcid = [f for f in found if f[2] == orcid]
        if len(by_orcid) == 1:
            return by_orcid[0][0], None
    if len(found) == 1:
        return found[0][0], None
    if not found:
        return None, 'author_not_found'
    exact = [f for f in found if f[1] >= NAME_EXACT]
    if len(exact) == 1:
        return exact[0][0], None
    return None, 'author_ambiguous'


def list_check(w: dict, entries: list[dict]) -> tuple[bool, str | None]:
    """Is this record the paper the school list names? (True, None) or (False, why)."""
    if not entries:
        return False, None
    year = w.get('publication_year')
    source = (w.get('primary_location') or {}).get('source') or {}
    venue, preprint = source.get('display_name'), is_preprint(source.get('display_name'), w.get('type'), source.get('type'))
    why = None
    for e in entries:
        if unicode_clash(w.get('title'), e.get('title')):
            why = why or 'title_clash'
            continue
        if preprint and not is_preprint(e.get('venue'), None, None):
            why = why or 'version_mismatch'  # a preprint record of a paper the list knows as published (D-19)
            continue
        if venues_agree(venue, e.get('venue')) is False:
            why = why or 'venue_conflict'
            continue
        gap = abs((year or 0) - (e.get('year') or 0))
        if gap == 0:
            return True, None
        if gap == 1:
            years = crossref_years(norm_doi(w.get('doi')))
            if years is None:
                why = why or 'year_needs_lookup'
            elif e.get('year') in years:
                return True, None  # online first, print the next year: Crossref holds both dates
            else:
                why = why or 'year_conflict'
            continue
        why = why or 'year_conflict'
    return False, why


def judge(rec: dict, works: list[dict], listed: dict[str, list[dict]], reviews: dict) -> tuple[list[dict], dict]:
    prof, ids = rec['professor'], set(rec['openalex']['author_ids'])
    intro_key = key((rec.get('intro') or {}).get('text'))
    rows = {}
    checks = {q.short_id(w['id']): list_check(w, listed.get(key(w['title']), [])) for w in works}
    spelling = learned_spelling(prof, [w for w in works if checks[q.short_id(w['id'])][0]])
    # pass 1: the school list
    for w in works:
        wid = q.short_id(w['id'])
        idx, why = find_author(prof, w, None, spelling)
        ok, list_why = checks[wid]
        rows[wid] = {'w': w, 'idx': idx, 'why': why, 'list_match': ok, 'list_ok': ok and idx is not None,
                     'list_why': list_why}
    # the professor's ORCID: carried by the author on 3+ list-confirmed papers, with no rival (D-18)
    orcids = Counter()
    for r in rows.values():
        if r['list_ok']:
            ro = norm_orcid((r['w']['authorships'][r['idx']]).get('raw_orcid'))
            if ro:
                orcids[ro] += 1
    lab_orcid, orcid_note = None, None
    if orcids:
        (top, n), *rest = orcids.most_common()
        if n >= ORCID_MIN and not any(m >= 2 for _, m in rest):
            lab_orcid = top
        else:
            orcid_note = 'orcid_conflict' if any(m >= 2 for _, m in rest) else 'orcid_too_few'
    out = []
    for wid, r in sorted(rows.items()):
        w = r['w']
        idx, why = r['idx'], r['why']
        if lab_orcid and idx is None:
            idx, why = find_author(prof, w, lab_orcid, spelling)
        author = (w.get('authorships') or [])[idx] if idx is not None else None
        ro = norm_orcid((author or {}).get('raw_orcid'))
        evidence, reasons, status = [], [], 'held'
        if r['list_match'] and author is not None:
            evidence.append('school_list')
        if lab_orcid and ro == lab_orcid:
            evidence.append('orcid')
        if author is None:
            reasons.append(why)
        if r['list_why']:
            reasons.append(r['list_why'])
        other = bool(lab_orcid and ro and ro != lab_orcid)
        if other:
            reasons.append('orcid_other_person')
        if evidence and not other:
            status = 'confirmed'
        elif other and not evidence and not listed.get(key(w['title'])):
            status = 'excluded'  # the author with the professor's name is someone else by ORCID
        elif other:
            reasons.append('evidence_conflict')  # the list names the title, the ORCID says someone else's
        elif not reasons:
            reasons.append('no_evidence')
        review = reviews.get(wid)
        if review:
            status = review['status']
            evidence = ['review'] if status == 'confirmed' else evidence
            reasons.append('review: ' + review.get('reason', ''))
        k = key(w['title'])
        hints = [h for h, on in (
            ('profile_linked', any(q.short_id((a.get('author') or {}).get('id') or '') in ids for a in w.get('authorships') or [])),
            ('postech_affiliation', any((i.get('ror') or '').endswith(q.POSTECH_ROR) for i in (author or {}).get('institutions') or [])),
            ('cited_on_site', len(k) >= CITE_KEY and k in intro_key)) if on]
        out.append({
            'lab_id': rec['id'], 'work_id': wid, 'doi': norm_doi(w.get('doi')),
            'title': re.sub(r'<[^>]+>', '', w['title']).strip(), 'year': w.get('publication_year'),
            'venue': ((w.get('primary_location') or {}).get('source') or {}).get('display_name'), 'type': w.get('type'),
            'list_entries': [{'year': e.get('year'), 'venue': e.get('venue')} for e in listed.get(k, [])],
            'status': status, 'evidence': evidence, 'reasons': [x for x in reasons if x] if status != 'confirmed' else [],
            'hints': hints,
            'author': None if author is None else {
                'index': idx, 'raw_name': author.get('raw_author_name'), 'raw_orcid': ro,
                'position': author.get('author_position'), 'is_corresponding': bool(author.get('is_corresponding'))},
            'rules': RULES,
        })
    meta = {'lab_id': rec['id'], 'spelling': spelling, 'orcid': lab_orcid, 'orcid_note': orcid_note,
            'orcid_counts': dict(orcids.most_common(3))}
    return out, meta


def candidates(rec: dict, src: dict, listed: dict[str, list[dict]], new_searches: int = 0) -> list[dict]:
    """Works that may be the professor's: the profiles' works (cache), the works whose titles the intro quotes, and
    the works found by searching school-list titles. Searches made before are always read back from the cache, so a
    re-run gives the same pairs; at most `new_searches` titles not searched yet are searched now (newest first)."""
    ids = sorted(rec['openalex']['author_ids'])
    works = {}
    for i in ids:
        for w in works_since(i):
            if usable(w):
                works.setdefault(w['id'], w)
    intro_key = key((rec.get('intro') or {}).get('text'))
    if len(intro_key) >= CITE_KEY:
        cited = set()
        for i in ids:
            cited |= {wid for k, wid in works_by_title(i).items() if len(k) >= CITE_KEY and k in intro_key}
        for w in works_by_ids(sorted(cited - {q.short_id(x) for x in works})):
            if usable(w):
                works.setdefault(w['id'], w)
    for title in unsearched(listed, works.values(), only_new=False):
        if not cached('works', title_query(title)):
            if new_searches <= 0:
                continue
            new_searches -= 1
        for w in search_title(title) or []:
            if usable(w):
                works.setdefault(w['id'], w)
    return sorted(works.values(), key=lambda w: w['id'])


def unsearched(listed: dict[str, list[dict]], works, only_new: bool = True) -> list[str]:
    """School-list titles since 2018 with no candidate yet, newest first (only_new: not in the cache either)."""
    have = {key(w['title']) for w in works}
    todo = sorted((e for k, es in listed.items() for e in es[:1]
                   if k not in have and SINCE <= (e.get('year') or 0) <= 2026),
                  key=lambda e: (-(e.get('year') or 0), key(e['title'])))
    return [e['title'] for e in todo if not (only_new and cached('works', title_query(e['title'])))]


def covered(years: list[int], listed: dict[str, list[dict]]) -> bool:
    """Enough confirmed papers to pick from: 10 since 2018, and one since 2024 when the list has one."""
    list_recent = any((e.get('year') or 0) >= RECENT for es in listed.values() for e in es)
    return sum(1 for y in years if y >= SINCE) >= TARGET and (not list_recent or any(y >= RECENT for y in years))


def shortfall(rows: list[dict]) -> tuple:
    """Search order (D-17): labs with no confirmed paper, then none since 2024, then fewer than 10."""
    years = [r['year'] or 0 for r in rows if r['status'] == 'confirmed']
    return (bool(years), any(y >= RECENT for y in years), sum(1 for y in years if y >= SINCE))


def collisions(rows: list[dict]) -> None:
    """One author on one paper claimed by two labs (POSTECH namesakes, CASES L-8): both pairs are held."""
    by_author = defaultdict(list)
    for r in rows:
        if r['status'] == 'confirmed' and r['author'] and 'review' not in r['evidence']:
            by_author[(r['work_id'], r['author']['index'])].append(r)
    for group in by_author.values():
        if len({r['lab_id'] for r in group}) > 1:
            for r in group:
                r['status'], r['evidence'], r['reasons'] = 'held', [], ['author_claimed_by_two_labs']


def load_reviews() -> dict[tuple[str, str], dict]:
    if not REVIEWS.exists():
        return {}
    out = {}
    for line in REVIEWS.open():
        if line.strip():
            r = json.loads(line)
            if r.get('status') in ('confirmed', 'held', 'excluded') and r.get('evidence_url'):
                out[(r['lab_id'], r['work_id'])] = r  # a decision without its source is not used (D-16)
    return out


def build(search: bool) -> tuple[list[dict], list[dict]]:
    src = {json.loads(line)['advisor_id']: json.loads(line) for line in SOURCE.open()}
    recs = [r for r in (json.loads(line) for line in LABS.open()) if r['recommendable']]
    reviews = load_reviews()
    lists = {r['id']: school_list(src[r['id']]) for r in recs}

    def run(r: dict, new_searches: int = 0) -> tuple[list[dict], dict]:
        mine = {wid: v for (lab, wid), v in reviews.items() if lab == r['id']}
        works = candidates(r, src[r['id']], lists[r['id']], new_searches)
        return judge(r, works, lists[r['id']], mine)

    with ThreadPoolExecutor(max_workers=6) as pool:
        first = list(pool.map(run, recs))
    results = dict(zip((r['id'] for r in recs), first))
    if search:
        for r in sorted(recs, key=lambda r: shortfall(results[r['id']][0])):
            done = 0
            while done < SEARCH_PER_LAB and _stats['search_budget'] > 0:
                years = [x['year'] or 0 for x in results[r['id']][0] if x['status'] == 'confirmed']
                if covered(years, lists[r['id']]):
                    break
                works = candidates(r, src[r['id']], lists[r['id']])
                n = min(SEARCH_ROUND, SEARCH_PER_LAB - done, len(unsearched(lists[r['id']], works)))
                if n <= 0:
                    break
                results[r['id']] = run(r, n)
                done += n
    rows = [x for r in recs for x in results[r['id']][0]]
    collisions(rows)
    metas = [results[r['id']][1] for r in recs]
    return rows, metas


def dump(rows: list[dict], metas: list[dict]) -> str:
    head = {'rules': RULES, 'labs': metas}
    return json.dumps(head, ensure_ascii=False) + '\n' + ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)


def load() -> tuple[dict, dict[str, dict[str, dict]]]:
    """(header, {lab id: {work id: pair}}) of data/curation/paper_identity.jsonl."""
    lines = OUT.open()
    head = json.loads(next(lines))
    pairs = defaultdict(dict)
    for line in lines:
        r = json.loads(line)
        pairs[r['lab_id']][r['work_id']] = r
    return head, pairs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offline', action='store_true', help='cache only, no OpenAlex or Crossref requests')
    ap.add_argument('--check', action='store_true', help='fail if the file is out of date (cache only)')
    ap.add_argument('--search-budget', type=int, default=3000, help='new OpenAlex title searches at most')
    args = ap.parse_args()
    if args.offline or args.check:
        q._network['on'] = False
    _stats['search_budget'] = 0 if (args.offline or args.check) else args.search_budget
    start = time.time()
    rows, metas = build(search=not (args.offline or args.check))
    text = dump(rows, metas)
    if args.check:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit('data/curation/paper_identity.jsonl가 최신이 아니에요 → python3 tools/paper_identity.py')
        print('data/curation/paper_identity.jsonl 최신')
        return
    OUT.write_text(text)
    status = Counter(r['status'] for r in rows)
    evidence = Counter(e for r in rows for e in r['evidence'])
    held = Counter(x.split(':')[0] for r in rows if r['status'] == 'held' for x in r['reasons'])
    labs = defaultdict(int)
    for r in rows:
        labs[r['lab_id']] += r['status'] == 'confirmed'
    print(f"연구실 {len(metas)}곳, 쌍 {len(rows)}개: {dict(status)} · 근거 {dict(evidence)}")
    print(f"  보류 이유 {dict(held.most_common())}")
    print(f"  확인 논문 0편 {sum(1 for m in metas if not labs[m['lab_id']])}곳 · 확인된 ORCID {sum(1 for m in metas if m['orcid'])}곳")
    cost = {k: v for k, v in _stats.items() if k != 'search_budget'}
    print(f"  조회 {cost} · {time.time() - start:.0f}초 → {OUT.relative_to(ROOT)}")
    if q._network['misses']:
        print(f"  캐시에 없어 건너뛴 요청 {q._network['misses']}개", file=sys.stderr)


if __name__ == '__main__':
    main()
