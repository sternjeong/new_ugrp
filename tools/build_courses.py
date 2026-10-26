"""Build data/courses.jsonl, the clean copy of the course data (data README 3.6).

Reads data/final_courses.jsonl (1,316 courses), the department table data/curation/departments.json (X-04) and the
clean lab data data/labs.jsonl, and applies the decisions of 2026-10-26:

  - C-09: courses with credit 0-0-0 and research courses (연구과목) are kept but not recommended,
  - C-11: a course without a professor shows "담당교수 미정",
  - C-13: e-mail addresses, phone numbers and online-class access details (Zoom links, meeting ids, passcodes)
          in the syllabus text are masked (G-06),
  - X-03: each professor name is linked to a lab record when the name and the department agree; a course of a
          program that has no faculty of its own (융합대학원 and others), or one taught across departments, is
          linked by name only when no other professor has that name. The basis of every link is kept,
  - X-04: department names go through the table (IT융합공학과 -> 의공학과, 배터리공학과 -> 친환경소재대학원 배터리공학과).

Also: one description instead of the identical `description` / `Lesson Objectives` (C-06), placeholder
descriptions such as "." become null (C-07), line breaks are `\n` (G-04). Same keys in the same order on every
line (G-02).

    python3 tools/build_courses.py           # writes data/courses.jsonl
    python3 tools/build_courses.py --check   # fails if data/courses.jsonl is not what the inputs give
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COURSES = ROOT / 'data/final_courses.jsonl'
DEPARTMENTS = ROOT / 'data/curation/departments.json'
LABS = ROOT / 'data/labs.jsonl'
OUT = ROOT / 'data/courses.jsonl'

NO_PROFESSOR = '담당교수 미정'
TEXT_FIELDS = {'prerequisites': 'prerequisites', 'lecture_plan': 'Lecture progress plan', 'grading': 'grading',
               'textbooks': 'textbooks', 'references': 'references', 'course_operation': 'course_operation',
               'other_info': 'other_info'}
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
# Korean numbers only: with an area code (054-279-2390), a mobile (010-…), or the campus exchange (279-2712).
# Year ranges (1930-1957) and course numbers (513-2013) are left alone.
PHONE = re.compile(r'(?<![\w./-])(?:(?:\+82[-.\s]?|0)\d{1,2}[-.)\s]{1,2}\d{3,4}|279|01[016789][-.\s]?\d{3,4})[-.\s]\d{4}(?![\w-])')
ACCESS = re.compile(r'https?://\S*zoom\.us/\S+'
                    r'|(?i:회의\s*ID|meeting\s*ID|\bID)\s*[:：]\s*\d[\d ]{6,14}\d'
                    r'|(?i:암호|passcode|password|\bpw)\s*[:：]\s*\S+')
MASKS = (('email', EMAIL, '[이메일 가림]'), ('phone', PHONE, '[전화번호 가림]'), ('access', ACCESS, '[접속 정보 가림]'))


def text(s: str | None) -> str | None:
    if not s or not s.strip():
        return None
    s = s.replace('\r\n', '\n').replace('\r', '\n')
    s = '\n'.join(line.rstrip() for line in s.split('\n'))
    return re.sub(r'\n{4,}', '\n\n\n', s).strip()


def mask(s: str | None, counts: Counter) -> str | None:
    """C-13: contacts and class access details are not shown (G-06). The source keeps them."""
    if not s:
        return s
    for kind, rx, label in MASKS:
        s, n = rx.subn(label, s)
        counts[kind] += n
    return s


def description(c: dict) -> str | None:
    d = text(c.get('description')) or text(c.get('Lesson Objectives'))  # identical in every record (C-06)
    return d if d and re.search(r'[A-Za-z가-힣]', d) else None  # "." and similar placeholders (C-07)


def units(table: dict) -> dict[str, tuple[str, str]]:
    """Every department name a course can carry -> (unit name used by the lab data, kind)."""
    out = {}
    for name, u in table['units'].items():
        for alias in [name, *u.get('course_names', []), *u.get('former_names', [])]:
            out[alias] = (name, u['kind'])
    return out


def link(name: str, unit: str, kind: str, professors: dict[str, list[dict]]) -> dict:
    """X-03. The name alone is not enough when two professors share it; then the department decides."""
    recs = professors.get(name, [])
    same_dept = [r for r in recs if unit in r['professor']['departments']] if kind != 'program' else []
    if len(same_dept) == 1:
        return {'name': name, 'lab_id': same_dept[0]['id'], 'basis': 'name_and_department'}
    if len(recs) == 1:
        # a program without its own faculty (융합대학원), or a course taught for another department
        # (반도체공학과 courses by 반도체대학원 professors): professors teach across departments
        return {'name': name, 'lab_id': recs[0]['id'], 'basis': 'name_only_unique'}
    if recs:
        return {'name': name, 'lab_id': None, 'basis': 'namesake_unresolved'}
    return {'name': name, 'lab_id': None, 'basis': 'not_in_lab_data'}


def build() -> tuple[list[dict], dict]:
    courses = [json.loads(line) for line in COURSES.read_text(encoding='utf-8').split('\n') if line.strip()]
    table = units(json.loads(DEPARTMENTS.read_text()))
    professors = defaultdict(list)
    for line in LABS.open():
        r = json.loads(line)
        if r['status'] == 'verified' and r['professor']['name_ko']:
            professors[r['professor']['name_ko']].append(r)
    out, report = [], {'masked': Counter(), 'links': Counter(), 'exclusions': Counter(), 'unknown_departments': Counter()}
    for c in courses:
        if c['_dept'] not in table:
            report['unknown_departments'][c['_dept']] += 1
        unit, kind = table.get(c['_dept'], (None, None))
        names = [x.strip() for x in re.split(r'[,/·]', c.get('professor') or '') if x.strip()]
        links = [link(nm, unit, kind, professors) for nm in names]
        excl = (['zero_credit'] if c['credit'] == '0-0-0' else []) + (['research_course'] if c['category'] == '연구과목' else [])
        counts = Counter()
        rec = {
            'code': c['course_code'],
            'title': c['course_title'],
            'credit': c['credit'],
            'category': c['category'],
            'semester': c['_semester'],
            'department': {'name': c['_dept'], 'unit': unit, 'kind': kind},
            'recommendable': not excl,  # C-09
            'exclusion': excl,
            'professor_display': ', '.join(names) if names else NO_PROFESSOR,  # C-11
            'professors': links,
            'description': mask(description(c), counts),
            **{k: mask(text(c.get(src)), counts) for k, src in TEXT_FIELDS.items()},
            'masked': {k: counts[k] for k, _, _ in MASKS},
        }
        out.append(rec)
        report['masked'].update(counts)
        report['links'].update(x['basis'] for x in links)
        report['exclusions'].update(excl or ['none'])
    return out, report


def dump(rows: list[dict]) -> str:
    return ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='fail if data/courses.jsonl is out of date')
    args = ap.parse_args()
    rows, report = build()
    if report['unknown_departments']:
        sys.exit(f"대응표에 없는 학과: {dict(report['unknown_departments'])} → data/curation/departments.json에 추가하세요")
    keys = [list(r.keys()) for r in rows]
    assert all(k == keys[0] for k in keys), 'G-02: every record has the same keys in the same order'
    text_out = dump(rows)
    if args.check:
        if not OUT.exists() or OUT.read_text() != text_out:
            sys.exit('data/courses.jsonl가 최신이 아니에요 → python3 tools/build_courses.py')
        print('data/courses.jsonl 최신')
        return
    OUT.write_text(text_out)
    print(f"과목 {len(rows)}개(추천 가능 {sum(r['recommendable'] for r in rows)}, 담당교수 미정 "
          f"{sum(r['professor_display'] == NO_PROFESSOR for r in rows)}) → {OUT.relative_to(ROOT)}")
    print(f"추천 제외 {dict(report['exclusions'])} · 담당교수 연결 {dict(report['links'])} · 가림 {dict(report['masked'])}")


if __name__ == '__main__':
    main()
