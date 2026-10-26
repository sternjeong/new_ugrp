"""Build data/labs.jsonl, the clean copy of the lab data (docs/plans/2026-10-25-lab-data-normalization.md).

Joins the source records (data/final_labs.jsonl) with the human review (data/curation/advisors.jsonl), the
OpenAlex profile checks (data/curation/openalex_profile_check.json, openalex_paper_match.json),
and applies the format rules in tools/normalize.py. One line per record, all 365 records, the same keys in
the same order on every line (G-02). Values whose format changed keep their original next to them.

    python3 tools/build_labs.py           # writes data/labs.jsonl and data/curation/normalize_report.json
    python3 tools/build_labs.py --check   # fails if data/labs.jsonl is not what the inputs give

Lab names, links and OpenAlex ids a person decided after the review go in data/curation/lab_overrides.json
({advisor_id: {field: value, "source": url, "why": …}}; CASES A-15, A-16, D-11).
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import normalize as n  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LABS = ROOT / 'data/final_labs.jsonl'
REVIEWS = ROOT / 'data/curation/advisors.jsonl'
PROFILES = ROOT / 'data/curation/openalex_profile_check.json'
PAPER_MATCH = ROOT / 'data/curation/openalex_paper_match.json'
OUT = ROOT / 'data/labs.jsonl'
REPORT = ROOT / 'data/curation/normalize_report.json'

OVERRIDE_FIELDS = {'name_ko', 'name_en', 'acronym', 'alias'}  # plus 'url' (a wrong lab link, A-16)


def named_professor(note: str, own_id: str, professors: dict[str, list[tuple[str, list[str]]]]) -> str | None:
    """The one professor record a memo names ("전기전자공학과 김영진 교수 연구실에 대응"). Several professors with the
    same name are told apart by the department in the memo (word order may differ: 전기전자 ~ 전자전기공학과)."""
    hits = [(i, depts) for name, recs in professors.items() if re.search(name + r'\s*교수', note)
            for i, depts in recs if i != own_id]
    if len(hits) > 1:
        hits = [(i, depts) for i, depts in hits
                if any(set(d) <= set(note) for d in (re.sub(r'(학과|학부|대학원)$', '', d) for d in depts))]
    return hits[0][0] if len(hits) == 1 else None


def exclusion(r: dict, professors: dict[str, list[tuple[str, list[str]]]]) -> dict | None:
    """Why a record is not recommended, as a kind a program can filter on. The memo stays in `note`.
    For a duplicate, `of` is the professor record it was merged into: from the merge (A-10), or else the one
    professor whose name the memo names ("○○학과 ○○○ 교수 연구실에 대응")."""
    if r['status'] != 'excluded':
        return None
    note = r.get('note') or ''
    dup = r.get('duplicate') or {}
    said_same = any(w in note for w in ('대응', '중복', '동일', '이미 따로 존재')) and '대응되지 않' not in note
    if dup.get('decision') == 'merged' or said_same:
        of = dup.get('of') or named_professor(note, r['advisor_id'], professors)
        if of or dup.get('decision') == 'merged':
            return {'kind': 'duplicate', 'of': of}  # CASES A-10
        # the memo names a professor who has no record of their own (an emeritus professor): falls through
    if r.get('employment') == 'left' or any(w in note for w in ('퇴임', '은퇴', '이직', '명예')):
        return {'kind': 'left', 'of': None}  # A-02
    if r.get('pi_not_found') or '검색 결과 안나옴' in note:
        return {'kind': 'professor_not_found', 'of': None}  # A-08
    if any(w in note for w in ('A-11', '연구실이 아님', '합쳐놓은', '대응되지 않')):
        return {'kind': 'not_a_lab', 'of': None}  # A-11
    return {'kind': 'other', 'of': None}  # the reason is in the memo


def professor(src: dict, r: dict) -> dict:
    p = src.get('professor')
    if p:
        return {'name_ko': p.get('name'), 'name_en': n.line(p.get('name_en')), 'position': p.get('position'),
                'departments': [n.department(d) for d in src.get('departments') or []],
                'researcher_id': p.get('researcher_id'), 'in_researcher_db': bool(p.get('in_researcher_db'))}
    # A lab record without a known professor (lab:…): the professor the reviewer found, if any (CASES A-08)
    dept = r.get('pi_department') or ((src.get('departments') or [None])[0])
    return {'name_ko': n.line(r.get('pi_name_ko')), 'name_en': n.line(r.get('pi_name_en')), 'position': None,
            'departments': [n.department(dept)] if dept else [], 'researcher_id': None, 'in_researcher_db': False}


def lab(src: dict, r: dict, override: dict) -> tuple[dict, dict]:
    raw = {'name': r.get('lab_name'), 'name_ko': r.get('lab_name_ko'), 'name_en': r.get('lab_name_en'), 'url': r.get('lab_url')}
    name_ko = n.line(raw['name_ko'])
    en = n.split_en_name(raw['name_en'])
    if not name_ko and not raw['name_en'] and raw['name']:
        # records saved before the two name fields existed (2026-10-16): one combined name
        en = n.split_en_name(raw['name']) if not n.HANGUL.search(raw['name']) else en
        name_ko = n.line(raw['name']) if n.HANGUL.search(raw['name']) else None
    fields = {'name_ko': name_ko, 'name_en': en['full'], 'acronym': en['acronym'], 'alias': en['alias']}
    fields.update({k: v for k, v in override.items() if k in OVERRIDE_FIELDS})
    out = {
        'name': n.display_name(fields['name_ko'], fields['name_en'], fields['acronym'], fields['alias']),
        **fields,
        'raw': raw,
        'url': n.url(override['url'] if 'url' in override else r.get('lab_url')),
        'link_kind': r.get('link_kind'),
        'url_status': r.get('lab_url_status'),
        'extra_links': [u for u in (n.url(x) for x in r.get('extra_links') or []) if u],
        'group': src.get('lab_group'),
        'mates': src.get('lab_mates') or [],
        'centers': src.get('centers') or [],
    }
    return out, {**en, 'overridden': bool(override)}


def build() -> tuple[list[dict], dict]:
    src = {json.loads(line)['advisor_id']: json.loads(line) for line in LABS.open()}
    reviews = [json.loads(line) for line in REVIEWS.open()]
    overrides = n.load_overrides()
    matched = {}
    if PAPER_MATCH.exists():
        for x in json.loads(PAPER_MATCH.read_text())['records']:
            for p in x['profiles']:
                matched[(x['advisor_id'], p['id'])] = p
    flagged = {}
    profiles = {}
    if PROFILES.exists():
        check = json.loads(PROFILES.read_text())
        for s in check['all']:
            profiles[(s['advisor_id'], s['id'])] = s
    report = {'lab_names_changed': [], 'lab_names_to_review': [], 'areas_changed': [], 'urls_changed': [],
              'intro_noise': [], 'exclusions': Counter()}
    professors: dict[str, list[str]] = {}
    for aid, s in src.items():
        name = (s.get('professor') or {}).get('name')
        if name and not aid.startswith('lab:'):
            professors.setdefault(name, []).append((aid, [n.department(d) for d in s.get('departments') or []]))
    out = []
    for r in reviews:
        s = src[r['advisor_id']]
        aid = r['advisor_id']
        lab_out, en = lab(s, r, overrides.get(aid, {}))
        prof = professor(s, r)
        if not lab_out['name'] and prof['name_ko']:
            lab_out['name'] = f"{prof['name_ko']} 교수 연구실"  # A-07; name_ko stays empty: no name was found
        status = r['status']
        excl = exclusion(r, professors)
        intro_text = n.text(r.get('intro_text'))
        area_list = n.areas(r.get('research_areas'))
        oa_ids = n.openalex_ids(r, overrides.get(aid, {}))
        oa_profiles = []
        for i in oa_ids:
            p, m = profiles.get((aid, i)), matched.get((aid, i))
            oa_profiles.append({'id': i, 'works_count': p['works_count'] if p else m['works_count'] if m else None,
                                'postech_works': p['postech_works'] if p else None,
                                'flag': p['level'] if p else None, 'reasons': p['reasons'] if p else [],
                                'listed_hits': m['hits'] if m else None,  # D-11: papers also in the school's list
                                'verdict': m['verdict'] if m else None})
        rec = {
            'id': aid,
            'kind': 'lab_only' if aid.startswith('lab:') else 'professor',
            'status': status,
            'recommendable': status == 'verified' and r.get('employment') != 'left',
            'exclusion': excl,
            'professor': prof,
            'lab': lab_out,
            'intro': {
                'text': intro_text,
                'chars': len(intro_text) if intro_text else 0,
                'source_url': n.url(r.get('intro_source_url')),
                'source_kind': r.get('intro_source_kind'),
                'is_image': bool(r.get('intro_is_image')),
                'image_page_urls': [u for u in (n.url(x) for x in r.get('image_page_urls') or []) if u],
                'noise': n.text_noise(intro_text),
            },
            'research_areas': area_list,
            'research_areas_none': bool(r.get('research_areas_none')),
            'employment': r.get('employment'),
            'openalex': {'status': ('corrected' if 'openalex_author_ids' in overrides.get(aid, {}) else r.get('openalex_status')),
                         'author_ids': oa_ids, 'profiles': oa_profiles,
                         'raw_author_ids': r.get('openalex_author_ids') or []},
            'scholar_url': n.url(r.get('scholar_url')),
            'note': n.text(r.get('note')),
            'review': {'by': r.get('reviewed_by'), 'at': r.get('reviewed_at'), 'seconds_spent': r.get('seconds_spent'),
                       'queue_generated_at': r.get('queue_generated_at'), 'intro_blocks': r.get('intro_blocks') or [],
                       'duplicate': r.get('duplicate'), 'pi_source_url': n.url(r.get('pi_source_url')),
                       'pi_not_found': r.get('pi_not_found')},
        }
        out.append(rec)

        # ---- report ----
        if excl:
            report['exclusions'][excl['kind']] += 1
        if status != 'verified':
            continue
        who = {'id': aid, 'professor': rec['professor']['name_ko'] or rec['professor']['name_en'], 'name': lab_out['name']}
        if lab_out['raw']['name_en'] and (lab_out['name_en'] != lab_out['raw']['name_en'] or lab_out['acronym'] or lab_out['alias']):
            report['lab_names_changed'].append({**who, 'raw_en': lab_out['raw']['name_en'], 'name_en': lab_out['name_en'],
                                                'acronym': lab_out['acronym'], 'alias': lab_out['alias'], 'rule': en['rule']})
        if not en['overridden']:
            why = []
            if en['unsure']:
                why.append('규칙에 딱 맞지 않음')
            if lab_out['acronym'] and not lab_out['name_en'] and not lab_out['name_ko']:
                why.append('약자만 있고 풀네임이 없음')
            if why:
                report['lab_names_to_review'].append({
                    **who, 'raw_en': lab_out['raw']['name_en'], 'name_en': lab_out['name_en'], 'acronym': lab_out['acronym'],
                    'alias': lab_out['alias'], 'why': why,
                    'candidates': n.acronym_candidates(lab_out['acronym'], intro_text) if lab_out['acronym'] and not lab_out['name_en'] else []})
        for a in area_list:
            if a['raw'] is not None or a['kind'] != 'area':
                report['areas_changed'].append({'id': aid, 'raw': a['raw'] or a['name'], 'name': a['name'], 'kind': a['kind']})
        for before in [r.get('lab_url'), r.get('intro_source_url'), *(r.get('extra_links') or [])]:
            if before and n.url(before) != before:
                report['urls_changed'].append({'id': aid, 'raw': before, 'url': n.url(before)})
        if rec['intro']['noise']:
            report['intro_noise'].append({**who, 'noise': rec['intro']['noise']})
    report['exclusions'] = dict(report['exclusions'])
    report['counts'] = {k: len(v) for k, v in report.items() if isinstance(v, list)}
    return out, report


def dump(rows: list[dict]) -> str:
    return ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='fail if data/labs.jsonl is out of date')
    args = ap.parse_args()
    rows, report = build()
    keys = [list(r.keys()) for r in rows]
    assert all(k == keys[0] for k in keys), 'G-02: every record has the same keys in the same order'
    text = dump(rows)
    if args.check:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit('data/labs.jsonl가 최신이 아니에요 → python3 tools/build_labs.py')
        print('data/labs.jsonl 최신')
        return
    OUT.write_text(text)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n')
    c = Counter(r['status'] for r in rows)
    print(f"정제본 {len(rows)}건(확인 완료 {c['verified']}, 추천 제외 {c['excluded']}, 추천 가능 "
          f"{sum(r['recommendable'] for r in rows)}) → {OUT.relative_to(ROOT)}")
    print('보고서:', ', '.join(f'{k} {v}' for k, v in report['counts'].items()), '· 추천 제외 이유', report['exclusions'],
          f'→ {REPORT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
