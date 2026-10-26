"""Pick up to 10 papers per lab: the lab's core fields and its recent direction (docs/plans/2026-10-26-paper-selection-v2.md).

For every recommendable record in data/labs.jsonl this reads all works of the confirmed OpenAlex profiles (the
review, corrected by data/curation/lab_overrides.json and checked against the school list: CASES D-11), keeps the
professor's own works, and picks papers by rule, each with its reasons:

  cited     the title appears in the research intro a person copied from the lab site (the lab chose it)
  core      the best paper of each main topic of the lab-led papers since 2018
  area      a paper for each research area the reviewer recorded, when its words appear in a lab-led paper
  recent    lab-led papers since 2024, newest first
  emerging  a topic of 2024+ that was absent in 2019-2023
  review    a lab-led review since 2022
  fill      the remaining places by FWCI

One paper often has several OpenAlex records (preprint and journal version, a journal's two language editions,
repository copies): records with the same title are merged and the published version is kept (CASES D-13).
A missing abstract is taken from another version, then Crossref (by DOI), then PubMed (by the PMID OpenAlex
knows), then Semantic Scholar (by DOI, only with S2_API_KEY: the keyless pool refuses shared cloud addresses).
Nothing is written by a model (R-12).

    python3 tools/select_papers.py            # writes data/papers.jsonl
    python3 tools/select_papers.py --offline  # cache only
    python3 tools/select_papers.py --check    # fails if data/papers.jsonl is not what the inputs give (cache only)
    python3 tools/select_papers.py --compare  # compares data/papers.jsonl with the old representative_papers

OpenAlex responses are cached in .local/openalex_cache/, Crossref, PubMed and Semantic Scholar in
.local/crossref_cache/, .local/pubmed_cache/, .local/s2_cache/. Set OPENALEX_API_KEY (S2_API_KEY optional).
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_curation_queue as q  # noqa: E402
from match_openalex_papers import db_titles, key  # noqa: E402

ROOT = q.ROOT
LABS = ROOT / 'data/labs.jsonl'
SOURCE = ROOT / 'data/final_labs.jsonl'
OUT = ROOT / 'data/papers.jsonl'
CROSSREF_CACHE = ROOT / '.local/crossref_cache'
S2_CACHE = ROOT / '.local/s2_cache'
PUBMED_CACHE = ROOT / '.local/pubmed_cache'

SINCE, RECENT, REVIEW_SINCE, EMERGING_BEFORE = 2018, 2024, 2022, 2019
MAX_PAPERS, MAX_CITED, MAX_CORE_TOPICS, CORE_SHARE, CORE_MIN = 10, 3, 4, 0.6, 3
RECENT_TARGET, TOPIC_CAP, RECENT_TOPIC_CAP, MIN_LAB_LED, CITE_KEY = 3, 3, 2, 5, 30
MAX_AREAS = 3
STOP = set('and the for with from into of in on to a an by its their via based using toward towards study studies '
           'research lab laboratory group system systems application applications approach approaches new novel '
           'advanced design analysis development method methods technology technologies'.split())
# OpenAlex calls conference papers `conference-paper`, not `article` (2,990 of the works since 2018; CASES D-13)
KEEP_TYPES = {'article', 'conference-paper', 'review', 'preprint', 'letter', 'book-chapter'}
SELECT = ('id,doi,title,publication_year,publication_date,type,authorships,abstract_inverted_index,primary_topic,'
          'fwci,cited_by_count,primary_location,is_retracted')
_crossref = {'on': True}


def works_since(author_id: str) -> list[dict]:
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
    """All works of a profile, any year, title key -> work id (same requests as match_openalex_papers.py)."""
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


def abstract_text(inverted: dict | None) -> str | None:
    if not inverted:
        return None
    pos = sorted((p, word) for word, places in inverted.items() for p in places)
    return ' '.join(word for _, word in pos) or None


def crossref_abstract(doi: str | None) -> str | None:
    if not doi:
        return None
    doi = re.sub(r'^https?://doi\.org/', '', doi)
    cache = CROSSREF_CACHE / (hashlib.sha1(doi.lower().encode()).hexdigest() + '.json')
    if cache.exists():
        data = json.loads(cache.read_text())
    elif not _crossref['on'] or not q._network['on']:
        return None
    else:
        req = urllib.request.Request('https://api.crossref.org/works/' + urllib.parse.quote(doi),
                                     headers={'User-Agent': 'curri-curation/1.0 (POSTECH UGRP)'})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read()).get('message') or {}
        except urllib.error.HTTPError as e:
            data = {} if e.code == 404 else None
        except Exception:
            data = None
        if data is None:
            return None
        CROSSREF_CACHE.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({'abstract': data.get('abstract')}))
        time.sleep(0.05)
    jats = data.get('abstract')
    if not jats:
        return None
    text = html.unescape(re.sub(r'<[^>]+>', ' ', jats))
    text = re.sub(r'^\s*(Abstract|ABSTRACT)\s+', '', re.sub(r'\s+', ' ', text)).strip()
    return text or None


def describe(w: dict, ids: set[str], listed: set[str], intro_key: str) -> dict | None:
    """One work as the professor's paper, or None when it is not a paper we use."""
    if w.get('is_retracted') or w.get('type') not in KEEP_TYPES or not w.get('title'):
        return None
    mine = [a for a in w.get('authorships') or [] if q.short_id((a.get('author') or {}).get('id') or '') in ids]
    if not mine:
        return None
    me = mine[0]
    topic = w.get('primary_topic') or {}
    source = (w.get('primary_location') or {}).get('source') or {}
    k = key(w['title'])
    abstract = abstract_text(w.get('abstract_inverted_index'))
    return {
        'openalex_id': q.short_id(w['id']),
        'doi': re.sub(r'^https?://doi\.org/', '', w['doi']) if w.get('doi') else None,
        'title': html.unescape(re.sub(r'<[^>]+>', '', w['title'])).strip(),
        'year': w.get('publication_year'),
        'date': w.get('publication_date'),
        'venue': source.get('display_name'),
        'source_type': source.get('type'),  # journal, conference, repository, ...
        'publisher': (source.get('host_organization_lineage_names') or [None])[-1],
        'type': w['type'],
        'topic': topic.get('display_name'),
        'subfield': (topic.get('subfield') or {}).get('display_name'),
        'fwci': w.get('fwci'),
        'cited_by_count': w.get('cited_by_count') or 0,
        'authors_count': len(w.get('authorships') or []),
        'author_position': me.get('author_position'),
        'is_corresponding': any(a.get('is_corresponding') for a in mine),
        'lab_led': me.get('author_position') == 'last' or any(a.get('is_corresponding') for a in mine),
        'in_list': k in listed,
        'postech_affiliation': any((i.get('ror') or '').endswith(q.POSTECH_ROR) for a in mine for i in a.get('institutions') or []),
        'cited_on_site': len(k) >= CITE_KEY and k in intro_key,
        'abstract': abstract,
        'abstract_source': 'openalex' if abstract else None,
        'versions': [],
        'reasons': [],
        '_key': k,
        '_stems': stems(w['title'] + ' ' + (abstract or '')),
    }


def published_first(p: dict) -> tuple:
    return (p['type'] != 'preprint', p['source_type'] != 'repository', p['abstract'] is not None,
            p['fwci'] or 0, p['cited_by_count'], p['openalex_id'])


def merge_versions(pool: list[dict]) -> list[dict]:
    """Records with the same title are one paper (D-13): keep the published version, with what the others add."""
    groups: dict[str, list[dict]] = {}
    for p in pool:
        groups.setdefault(p['_key'], []).append(p)
    out = []
    for group in groups.values():
        group.sort(key=published_first, reverse=True)
        main = group[0]
        for other in group[1:]:
            main['versions'].append(other['openalex_id'])
            for flag in ('lab_led', 'in_list', 'postech_affiliation', 'cited_on_site', 'is_corresponding'):
                main[flag] = main[flag] or other[flag]
            if not main['abstract'] and other['abstract']:
                main['abstract'], main['abstract_source'] = other['abstract'], 'openalex_other_version'
                main['_stems'] |= other['_stems']
        out.append(main)
    return sorted(out, key=lambda p: p['openalex_id'])


def stems(text: str | None) -> set[str]:
    """Content words cut to 6 letters, so "instabilities" meets "instability" and "robots" meets "robotic"."""
    return {w[:6] for w in re.findall(r'[a-z]{4,}', (text or '').lower()) if w not in STOP}


def area_words(areas: list[dict]) -> list[tuple[str, set[str]]]:
    """English research areas the reviewer recorded (B-12), as word stems. Korean-only names cannot be matched
    against English papers and are skipped (B-08)."""
    out = []
    for a in areas:
        name = a.get('name_en') or a.get('name') or ''
        if a.get('kind') == 'area' and not re.search(r'[가-힣]', name):
            words = stems(name)
            if words:
                out.append((name, words))
    return out


def rank(p: dict) -> tuple:
    return (p['abstract'] is not None, p['source_type'] != 'repository', p['fwci'] or 0, p['cited_by_count'])


def select(pool: list[dict], areas: list[tuple[str, set[str]]] = ()) -> tuple[list[dict], dict]:
    """The rules of the plan's section 2. `pool` holds the professor's own papers."""
    chosen: dict[str, dict] = {}

    def take(p: dict, reason: str) -> None:
        if p['openalex_id'] not in chosen:
            if len(chosen) >= MAX_PAPERS:
                return
            chosen[p['openalex_id']] = p
        if reason not in chosen[p['openalex_id']]['reasons']:
            chosen[p['openalex_id']]['reasons'].append(reason)

    window = [p for p in pool if (p['year'] or 0) >= SINCE and (p['type'] != 'preprint' or (p['year'] or 0) >= RECENT)]
    lab_led = [p for p in window if p['lab_led']]
    basis = 'lab_led'
    if len(lab_led) < MIN_LAB_LED:
        lab_led, basis = window, 'all_authors'  # alphabetical author order, or few lab-led papers (3.2)

    for p in sorted((p for p in pool if p['cited_on_site']), key=lambda p: p['date'] or '', reverse=True)[:MAX_CITED]:
        take(p, 'cited')

    counts = Counter(p['topic'] for p in lab_led if p['topic'])
    core, covered = [], 0
    for topic, n in counts.most_common():
        if len(core) >= MAX_CORE_TOPICS or covered >= CORE_SHARE * len(lab_led):
            break
        if n >= CORE_MIN or n >= 0.1 * len(lab_led) and n >= 2:
            core.append(topic)
            covered += n
    for i, topic in enumerate(core):
        need = 2 if i == 0 else 1  # the largest topic gets two
        have = [c for c in chosen.values() if c['topic'] == topic][:need]  # a cited paper already covers it
        for p in sorted((p for p in lab_led if p['topic'] == topic and p['openalex_id'] not in chosen), key=rank, reverse=True):
            if len(have) >= need:
                break
            have.append(p)
        for p in have:
            take(p, 'core')

    # the lab's own field names: OpenAlex topics split a field differently (3.4: shell buckling under "Model Reduction")
    matched_areas = []
    for name, words in areas:
        need = min(2, len(words))
        hits = [p for p in lab_led if len(words & p['_stems']) >= need]
        if not hits:
            continue
        matched_areas.append(name)
        if len(matched_areas) > MAX_AREAS:
            continue
        have = [c for c in chosen.values() if len(words & c['_stems']) >= need]
        take(have[0] if have else max(hits, key=rank), 'area')

    recent = sorted((p for p in lab_led if (p['year'] or 0) >= RECENT),
                    key=lambda p: (p['abstract'] is not None, p['date'] or ''), reverse=True)
    per_topic = Counter()
    for p in recent:
        if sum((c['year'] or 0) >= RECENT for c in chosen.values()) >= RECENT_TARGET:
            break
        if per_topic[p['topic']] >= RECENT_TOPIC_CAP:
            continue
        per_topic[p['topic']] += 1
        take(p, 'recent')

    # a new direction is a new subfield: topics are so fine that almost every lab has a "new" one (254 of 307)
    before = {p['subfield'] for p in lab_led if EMERGING_BEFORE <= (p['year'] or 0) < RECENT}
    # and one paper is a one-off, not a direction: the new subfield needs two lab-led papers since 2024
    fresh = Counter(p['subfield'] for p in recent if p['subfield'] and p['subfield'] not in before)
    new = [p for p in recent if fresh[p['subfield']] >= 2]
    if new:
        take(new[0], 'emerging')

    reviews = sorted((p for p in lab_led if p['type'] == 'review' and (p['year'] or 0) >= REVIEW_SINCE), key=rank, reverse=True)
    if reviews and not any(c['type'] == 'review' for c in chosen.values()):
        take(reviews[0], 'review')

    topics = Counter(c['topic'] for c in chosen.values())
    for capped in (True, False):  # the topic cap only while other topics can fill the places
        for p in sorted(lab_led, key=rank, reverse=True):
            if len(chosen) >= MAX_PAPERS:
                break
            if p['openalex_id'] in chosen or (capped and topics[p['topic']] >= TOPIC_CAP):
                continue
            topics[p['topic']] += 1
            take(p, 'fill')
    return list(chosen.values()), {'basis': basis, 'core_topics': core, 'areas_matched': matched_areas,
                                   'window': len(window), 'lab_led': len(lab_led)}


def for_lab(rec: dict, src: dict) -> dict:
    profiles = {p['id']: p for p in rec['openalex']['profiles']}
    ids = set(rec['openalex']['author_ids'])
    listed = set(db_titles(src))
    intro_key = key(rec['intro']['text'])
    out = {'id': rec['id'], 'professor': rec['professor']['name_ko'], 'author_ids': sorted(ids), 'basis': None,
           'core_topics': [], 'areas_matched': [], 'counts': {}, 'papers': []}
    if not ids:
        out['basis'] = 'no_openalex'
        return out
    # Profiles the affiliation check flags as merged (D-10), and split pieces the list hardly confirms (weak), give only
    # works the school list or a POSTECH affiliation ties to the professor. A profile without a school list to check
    # (unverifiable: recent hires) is the reviewer's pick with nothing against it, so it is used whole (D-13).
    trusted = {i for i in ids if (profiles.get(i) or {}).get('verdict') in ('confirmed', 'unverifiable')
               and (profiles.get(i) or {}).get('flag') != 'strong'}
    works = {}
    for i in sorted(ids):
        for w in works_since(i):
            works.setdefault(w['id'], (w, i))
    cited_ids = set()
    if len(intro_key) >= CITE_KEY:
        for i in sorted(ids):
            cited_ids |= {wid for k, wid in works_by_title(i).items() if len(k) >= CITE_KEY and k in intro_key}
    for w in works_by_ids(sorted(cited_ids - {q.short_id(x) for x in works})):
        works.setdefault(w['id'], (w, None))
    pool, own_from = [], Counter()
    for w, prof in works.values():
        p = describe(w, ids, listed, intro_key)
        if not p:
            continue
        mine = {q.short_id((a.get('author') or {}).get('id') or '') for a in w.get('authorships') or []} & ids
        if p['in_list'] or p['postech_affiliation'] or mine & trusted:
            pool.append(p)
            own_from['list' if p['in_list'] else 'postech' if p['postech_affiliation'] else 'trusted_profile'] += 1
    picked, meta = select(merge_versions(pool), area_words(rec['research_areas']))
    for p in picked:
        if not p['abstract']:
            p['abstract'] = crossref_abstract(p['doi'])
            p['abstract_source'] = 'crossref' if p['abstract'] else None
    picked.sort(key=lambda p: (-(p['year'] or 0), p['openalex_id']))
    for p in picked:
        p.pop('_stems', None)
        p.pop('_key', None)
    out.update(basis=meta['basis'], core_topics=meta['core_topics'], areas_matched=meta['areas_matched'],
               counts={'works_since_2018': len(works), 'own': len(pool), 'own_by': dict(own_from),
                       'window': meta['window'], 'lab_led': meta['lab_led']},
               papers=picked)
    return out


def s2_abstracts(dois: list[str]) -> dict[str, str]:
    """Semantic Scholar's batch lookup (500 DOIs a request), cached per DOI. Its abstracts fill some Springer Nature
    papers that OpenAlex and Crossref lack; Elsevier abstracts are withheld there too (D-03)."""
    found, todo = {}, []
    for d in dois:
        f = S2_CACHE / (hashlib.sha1(d.lower().encode()).hexdigest() + '.json')
        if f.exists():
            a = json.loads(f.read_text()).get('abstract')
            if a:
                found[d] = a
        else:
            todo.append(d)
    api_key = os.environ.get('S2_API_KEY')
    if todo and q._network['on'] and api_key:
        S2_CACHE.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(todo), 500):
            chunk = todo[i:i + 500]
            req = urllib.request.Request('https://api.semanticscholar.org/graph/v1/paper/batch?fields=abstract',
                                         data=json.dumps({'ids': ['DOI:' + d for d in chunk]}).encode(),
                                         headers={'Content-Type': 'application/json', 'x-api-key': api_key,
                                                  'User-Agent': 'curri-curation/1.0 (POSTECH UGRP)'})
            rows = None
            for wait in (0, 5, 15):  # 429 when busy
                time.sleep(wait)
                try:
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        rows = json.loads(resp.read())
                    break
                except Exception as e:
                    print(f'  Semantic Scholar 조회 실패({e}), {wait}초 뒤 다시', file=sys.stderr)
            if rows is None:
                break
            for d, row in zip(chunk, rows):
                a = (row or {}).get('abstract')
                (S2_CACHE / (hashlib.sha1(d.lower().encode()).hexdigest() + '.json')).write_text(json.dumps({'abstract': a}))
                if a:
                    found[d] = a
            time.sleep(1.1)
    return found


def pubmed_abstracts(work_ids: list[str]) -> dict[str, str]:
    """PubMed abstracts by the PMID OpenAlex records for a work. PubMed carries abstracts of Elsevier and Springer
    Nature journals in biomedicine that OpenAlex and Crossref lack (D-03). Cached per PMID."""
    pmids = {}
    for w in works_by_ids_select(work_ids, 'id,ids'):
        pm = ((w.get('ids') or {}).get('pmid') or '').rsplit('/', 1)[-1]
        if pm.isdigit():
            pmids[q.short_id(w['id'])] = pm
    found, todo = {}, []
    for pm in sorted(set(pmids.values())):
        f = PUBMED_CACHE / f'{pm}.json'
        if f.exists():
            found[pm] = json.loads(f.read_text()).get('abstract')
        else:
            todo.append(pm)
    if todo and q._network['on']:
        PUBMED_CACHE.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(todo), 100):
            chunk = todo[i:i + 100]
            url = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id=' + ','.join(chunk)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'curri-curation/1.0'}), timeout=60) as resp:
                    xml = resp.read().decode('utf-8', 'replace')
            except Exception as e:
                print(f'  PubMed 조회 실패: {e}', file=sys.stderr)
                break
            got = {}
            for art in re.findall(r'<PubmedArticle>.*?</PubmedArticle>', xml, re.S):
                pm = re.search(r'<PMID[^>]*>(\d+)</PMID>', art)
                parts = re.findall(r'<AbstractText[^>]*>(.*?)</AbstractText>', art, re.S)
                if pm:
                    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in parts).strip()
                    got[pm.group(1)] = text or None
            for pm in chunk:
                (PUBMED_CACHE / f'{pm}.json').write_text(json.dumps({'abstract': got.get(pm)}))
                found[pm] = got.get(pm)
            time.sleep(0.4)  # 3 requests a second without a key
    return {w: found[pm] for w, pm in pmids.items() if found.get(pm)}


def works_by_ids_select(ids: list[str], select_fields: str) -> list[dict]:
    out = []
    for i in range(0, len(ids), 50):
        data = q.get_json('works', {'filter': 'openalex:' + '|'.join(sorted(ids[i:i + 50])), 'per_page': 50,
                                    'select': select_fields})
        out += (data or {}).get('results') or []
    return out


def build() -> list[dict]:
    src = {json.loads(line)['advisor_id']: json.loads(line) for line in SOURCE.open()}
    recs = [r for r in (json.loads(line) for line in LABS.open()) if r['recommendable']]
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda r: for_lab(r, src[r['id']]), recs))
    by_pubmed = pubmed_abstracts(sorted({p['openalex_id'] for r in rows for p in r['papers'] if not p['abstract']}))
    for r in rows:
        for p in r['papers']:
            if not p['abstract'] and p['openalex_id'] in by_pubmed:
                p['abstract'], p['abstract_source'] = by_pubmed[p['openalex_id']], 'pubmed'
    missing = sorted({p['doi'] for r in rows for p in r['papers'] if not p['abstract'] and p['doi']})
    found = s2_abstracts(missing)
    for r in rows:
        for p in r['papers']:
            if not p['abstract'] and p['doi'] in found:
                p['abstract'], p['abstract_source'] = found[p['doi']], 'semantic_scholar'
    return rows


def metrics(sets: dict[str, list[dict]], labs: dict[str, dict]) -> dict:
    """Numbers of the plan's section 3 for one selection ({lab id: papers}). Papers need title, year, abstract,
    lab_led."""
    papers = [p for ps in sets.values() for p in ps]
    with_papers = [i for i, ps in sets.items() if ps]
    overlap, areas_total, areas_hit = [], 0, 0
    for i, ps in sets.items():
        intro = stems(labs[i]['intro']['text'])
        for p in ps:
            words = stems(p['title'] + ' ' + (p.get('abstract') or ''))
            if words and intro:
                overlap.append(len(words & intro) / len(words))
        text = set().union(*(stems(p['title'] + ' ' + (p.get('abstract') or '')) for p in ps)) if ps else set()
        for _, words in area_words(labs[i]['research_areas']):
            areas_total += 1
            areas_hit += len(words & text) >= min(2, len(words))
    share = lambda f: round(sum(1 for p in papers if f(p)) / len(papers), 3) if papers else None
    return {
        'labs_with_papers': len(with_papers),
        'papers': len(papers),
        'lab_led_share': share(lambda p: p['lab_led']),
        'since_2024_share': share(lambda p: (p['year'] or 0) >= RECENT),
        'labs_without_2024': sum(1 for i in with_papers if not any((p['year'] or 0) >= RECENT for p in sets[i])),
        'abstract_share': share(lambda p: p.get('abstract')),
        'intro_word_overlap': round(sum(overlap) / len(overlap), 3) if overlap else None,
        'research_area_coverage': round(areas_hit / areas_total, 3) if areas_total else None,
    }


def compare() -> dict:
    labs = {r['id']: r for r in (json.loads(line) for line in LABS.open()) if r['recommendable']}
    new = {r['id']: r['papers'] for r in (json.loads(line) for line in OUT.open())}
    old = {}
    for line in SOURCE.open():
        r = json.loads(line)
        if r['advisor_id'] in labs:
            old[r['advisor_id']] = [{'title': p.get('title') or '', 'year': p.get('year'), 'abstract': p.get('abstract'),
                                     'lab_led': p.get('author_position') == 'last' or bool(p.get('is_corresponding'))}
                                    for p in r.get('representative_papers') or []]
    return {'old': metrics(old, labs), 'new': metrics(new, labs)}


def dump(rows: list[dict]) -> str:
    return ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offline', action='store_true', help='cache only, no OpenAlex or Crossref requests')
    ap.add_argument('--check', action='store_true', help='fail if data/papers.jsonl is out of date (cache only)')
    ap.add_argument('--compare', action='store_true', help='compare data/papers.jsonl with the old selection')
    args = ap.parse_args()
    if args.compare:
        result = compare()
        for k in result['new']:
            print(f"{k:24} 이전 {result['old'][k]!s:>8}   새 {result['new'][k]!s:>8}")
        return
    if args.offline or args.check:
        q._network['on'] = False
    rows = build()
    text = dump(rows)
    if args.check:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit('data/papers.jsonl가 최신이 아니에요 → python3 tools/select_papers.py')
        print('data/papers.jsonl 최신')
        return
    OUT.write_text(text)
    papers = [p for r in rows for p in r['papers']]
    reasons = Counter(x for p in papers for x in p['reasons'])
    print(f"연구실 {len(rows)}곳, 논문 {len(papers)}편(연구실당 최대 {MAX_PAPERS}) · 이유 {dict(reasons)} · "
          f"초록 {sum(1 for p in papers if p['abstract'])}편 · 논문 0편 {sum(1 for r in rows if not r['papers'])}곳 → {OUT.relative_to(ROOT)}")
    if q._network['misses']:
        print(f"  캐시에 없어 건너뛴 요청 {q._network['misses']}개", file=sys.stderr)


if __name__ == '__main__':
    main()
