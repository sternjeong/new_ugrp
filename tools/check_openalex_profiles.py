"""Find OpenAlex author profiles that look like several people merged into one (data/curation/CASES.md D-10).

OpenAlex groups works into author profiles automatically. For common names (Jinhee Kim) one profile can hold
works of many people, so a profile confirmed for a professor may carry mostly other people's papers. For every
OpenAlex id on a verified record in data/curation/advisors.jsonl (or its correction in lab_overrides.json, D-11) this reads the profile's affiliation history
and counts the works with a POSTECH affiliation, then flags profiles where

  - one year has affiliations in several countries (a person rarely works in 3 countries in the same year), or
  - the profile lists many institutions, or
  - only a small share of the works carry a POSTECH affiliation.

    python3 tools/check_openalex_profiles.py            # writes data/curation/openalex_profile_check.json
    python3 tools/check_openalex_profiles.py --offline  # cache only

Responses are cached in .local/openalex_cache/ (shared with build_curation_queue.py). Set OPENALEX_API_KEY.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_curation_queue as q  # noqa: E402
import normalize as n  # noqa: E402
from romanize import match_score  # noqa: E402

ROOT = q.ROOT
REVIEWS = ROOT / 'data/curation/advisors.jsonl'
OUT = ROOT / 'data/curation/openalex_profile_check.json'

# Thresholds (D-10), chosen from the 351 profiles on verified records on 2026-10-25. A low POSTECH share alone
# is common (recent hires, missing affiliations: median 0.47), so it counts only together with many works.
MAX_COUNTRIES_IN_YEAR = 4
MAX_INSTITUTIONS = 30
MERGED_SHARE = 0.05
MERGED_WORKS = 100


def profile_stats(author_id: str) -> dict | None:
    a = q.get_json(f'authors/{author_id}', {'select': 'id,display_name,works_count,affiliations,topics'})
    if not a:
        return None
    by_year_inst, by_year_country = defaultdict(set), defaultdict(set)
    for af in a.get('affiliations') or []:
        inst = af.get('institution') or {}
        for y in af.get('years') or []:
            by_year_inst[y].add(inst.get('id'))
            if inst.get('country_code'):
                by_year_country[y].add(inst['country_code'])
    busiest = max(by_year_country, key=lambda y: (len(by_year_country[y]), y), default=None)
    postech = q.get_json('works', {'filter': f'author.id:{author_id},institutions.ror:{q.POSTECH_ROR}',
                                   'per_page': 1, 'select': 'id'})
    works = a.get('works_count') or 0
    n_postech = (postech or {}).get('meta', {}).get('count')
    return {
        'id': author_id,
        'display_name': a.get('display_name') or '',
        'works_count': works,
        'postech_works': n_postech,
        'postech_share': round(n_postech / works, 2) if works and n_postech is not None else None,
        'institutions': len(a.get('affiliations') or []),
        'max_institutions_in_year': max((len(s) for s in by_year_inst.values()), default=0),
        'max_countries_in_year': len(by_year_country[busiest]) if busiest else 0,
        'busiest_year': busiest,
        'busiest_year_countries': sorted(by_year_country[busiest]) if busiest else [],
        'topics': [t.get('display_name') for t in (a.get('topics') or [])[:3]],
    }


def name_matches(name_ko: str, name_en: str, shown: str) -> bool:
    """OpenAlex display names come with quirks: Hangul ("권수옥"), the name twice ("Haewook Han Haewook Han"),
    a stray trailing letter ("Hee-kap Ahn A"). Known romanizations (D-02) are in romanize.SURNAME_VARIANTS."""
    if re.search(r'[가-힣]', shown):
        return shown.replace(' ', '') == name_ko
    tokens = shown.split()
    half = len(tokens) // 2
    if half and tokens[:half] == tokens[half:]:
        tokens = tokens[:half]
    if len(tokens) > 2 and len(tokens[-1]) == 1 and len(tokens[-2]) > 1:
        tokens = tokens[:-1]
    shown = ' '.join(tokens)
    if name_en and shown.lower() == name_en.lower():
        return True
    return match_score(name_ko, shown) >= 0.5


def reasons_for(s: dict, name_ko: str, name_en: str) -> tuple[str | None, list[str]]:
    """('strong' | 'weak' | None, reasons). Strong reasons alone justify a recheck; weak ones are listed for a
    person to look at, because well-travelled professors with large collaborations also show them."""
    strong, weak = [], []
    if s['works_count'] == 0:
        strong.append('논문이 0편인 빈 프로필(OpenAlex에서 다른 프로필로 옮겨졌을 수 있음)')
    elif name_ko and s['display_name'] and not name_matches(name_ko, name_en, s['display_name']):
        strong.append(f"프로필 이름 \"{s['display_name']}\"이 교수 이름과 다름")
    share = s['postech_share']
    if share is not None and share < MERGED_SHARE and s['works_count'] >= MERGED_WORKS:
        strong.append(f"논문 {s['works_count']}편 중 POSTECH 소속 {s['postech_works']}편")
    if s['max_countries_in_year'] >= MAX_COUNTRIES_IN_YEAR:
        (strong if share is not None and share < 0.3 else weak).append(
            f"{s['busiest_year']}년 한 해에 {s['max_countries_in_year']}개 나라 소속")
    if s['institutions'] >= MAX_INSTITUTIONS:
        weak.append(f"소속 기관 {s['institutions']}곳")
    return ('strong' if strong else 'weak' if weak else None), strong + weak


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offline', action='store_true', help='cache only, no OpenAlex requests')
    ap.add_argument('--out', type=Path, default=OUT)
    args = ap.parse_args()
    if args.offline:
        q._network['on'] = False

    queue = {e['advisor_id']: e for e in json.loads((ROOT / 'data/curation/queue.json').read_text())['entries']}
    rows = [json.loads(line) for line in REVIEWS.open()]
    overrides = n.load_overrides()
    checked, flagged, missing = [], [], []
    for r in rows:
        if r['status'] != 'verified':
            continue
        e = queue.get(r['advisor_id'], {})
        ids = n.openalex_ids(r, overrides.get(r['advisor_id'], {}))
        for aid in ids:
            s = profile_stats(aid)
            if s is None:
                missing.append(aid)
                continue
            name_ko = e.get('name') or r.get('pi_name_ko') or ''
            s.update(advisor_id=r['advisor_id'], name=name_ko,
                     departments=e.get('departments') or [], lab_name=r.get('lab_name') or '',
                     profiles_on_record=len(ids))
            s['level'], s['reasons'] = reasons_for(s, name_ko, e.get('name_en') or r.get('pi_name_en') or '')
            checked.append(s)
            if s['level']:
                flagged.append(s)
    flagged.sort(key=lambda s: (s['level'] != 'strong', -len(s['reasons']), s['name']))
    out = {
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': 'data/curation/advisors.jsonl (status verified) + lab_overrides.json',
        'thresholds': {'max_countries_in_year': MAX_COUNTRIES_IN_YEAR, 'max_institutions': MAX_INSTITUTIONS,
                       'merged_share': MERGED_SHARE, 'merged_works': MERGED_WORKS},
        'checked_profiles': len(checked),
        'missing_profiles': missing,
        'flagged': flagged,
        'all': sorted(checked, key=lambda s: s['id']),
    }
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    n_strong = sum(1 for s in flagged if s['level'] == 'strong')
    print(f'프로필 {len(checked)}개 확인: 다시 확인 {n_strong}개, 참고 {len(flagged) - n_strong}개, '
          f'조회 실패 {len(missing)}개 → {args.out}')


if __name__ == '__main__':
    main()
