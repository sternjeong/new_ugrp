"""Project curated campus records onto the existing deterministic Catalog contract.

Papers and identity ledgers are intentionally not retrieval inputs. The adopted
snapshot and its unverified attribution metadata remain unchanged on disk.
"""
import json
import re
from pathlib import Path
from .catalog import Catalog, research_text


def public_text(value):
    text = research_text(value or '')
    text = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[이메일 가림]', text)
    return re.sub(r'(?<!\d)(?:\+82[- .]?)?0?\d{1,3}[- .]\d{3,4}[- .]\d{4}(?!\d)', '[전화번호 가림]', text)


def records(root, name, key):
    rows = [json.loads(line) for line in (Path(root) / name).read_text().splitlines() if line.strip()]
    ids = [r.get(key) for r in rows]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError(f'{name}: missing or duplicate {key}')
    if any(type(r.get('recommendable')) is not bool for r in rows):
        raise ValueError(f'{name}: invalid recommendable')
    return rows


class FullCatalog(Catalog):
    def __init__(self, data_dir):
        rows = records(data_dir, 'labs.jsonl', 'id')
        self.labs, self.aliases = {}, {}
        for r in rows:
            if not r['recommendable']:
                continue
            professor, lab = r.get('professor') or {}, r.get('lab') or {}
            intro = r.get('intro') or {}
            text = public_text(intro.get('text'))
            areas = '\n'.join(public_text(a.get('name')) for a in r.get('research_areas', []) if a.get('kind') == 'area')
            member = {'record_id': r['id'],
                      'professor_name': professor.get('name_ko') or professor.get('name_en') or lab.get('name') or '교수 미확인 연구실',
                      'department': ' · '.join(professor.get('departments') or []),
                      'lab_url': lab.get('url') or '',
                      'sections': {'research_intro': {'text': text, 'source_urls': [intro.get('source_url')]},
                                   'unclassified': {'text': areas, 'source_urls': [intro.get('source_url') or lab.get('url')]}}}
            self.labs[r['id']] = {'members': [member]}
            self.aliases[r['id']] = r['id']
        for r in rows:
            exclusion = r.get('exclusion') or {}
            if not r['recommendable'] and exclusion.get('kind') == 'duplicate':
                target = exclusion.get('of')
                if target not in self.labs:
                    raise ValueError(f"{r['id']}: invalid duplicate target")
                self.aliases[r['id']] = target
        self.courses = [
            {'record_id': c['code'], 'course_code': c['code'], 'course_name_kr': public_text(c.get('title')),
             'course_name_en': '', 'description': public_text(c.get('description')),
             'objectives': public_text(c.get('lecture_plan'))}
            for c in records(data_dir, 'courses.jsonl', 'code') if c['recommendable']]
        self._prepare()
