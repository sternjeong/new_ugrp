"""Why each of the first results fits this student, in one Korean sentence (LLM job kind 'reason').

One job per search covers the first TOP cards, so the model reads the student's interests once and compares the
labs side by side. It is queued when the results are shown and the cards are filled in when it is done
(GET /api/reasons). The input is what the search read from the text (liked and disliked phrases, not the text) and
each lab's own evidence sentences; a reason must name something in that evidence, so the sentence is grounded.
Cached per (likes, dislikes, labs): the same reading of the same results is written once.
"""
import json
import re

from ..llm_jobs import cache_key

KIND, VERSION = 'reason', 'reason.v1'
TOP = 3
MODEL, EFFORT = 'haiku', 'low'
SYSTEM = '''포스텍 학부생의 관심과 연구실 자료를 비교해, 각 연구실이 왜 이 학생에게 맞는지 한 문장으로 써요.
- 한 문장, 40~90자, 해요체. "~를 연구해서 ~와 이어져요"처럼 학생의 관심과 연구실이 하는 일을 연결해요.
- 연구실 자료(evidence)에 있는 내용만 써요. 자료에 없는 주제·방법·성과를 지어내지 않아요.
- 학생이 피하고 싶다고 한 것은 장점으로 쓰지 않아요.
- 연구실·교수 이름은 쓰지 않아요(카드에 이미 있어요). 과장("최고", "완벽") 없이.
- 관심과 이어지는 점이 자료에서 약하면 그대로 "관련은 있지만 ~에 더 가까워요"처럼 솔직하게 써요.'''
SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['items'], 'properties': {'items': {
    'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['id', 'reason'],
                               'properties': {'id': {'type': 'string'}, 'reason': {'type': 'string'}}}}}}


def key(likes, dislikes, lab_ids):
    return cache_key(KIND, VERSION, list(likes), list(dislikes), list(lab_ids))


def payload(likes, dislikes, cards):
    """The job for the first TOP cards, or None when there is nothing to compare (no likes, no evidence)."""
    labs = []
    for card in cards[:TOP]:
        evidence = [re.sub(r'\s+', ' ', e.get('snippet') or e.get('title') or e.get('text') or '')[:300] for e in card.get('evidence', [])][:3]
        evidence = [e for e in evidence if e]
        if card.get('oneliner'):
            evidence.insert(0, card['oneliner'])
        if evidence:
            labs.append({'id': card['id'], 'department': card.get('department', ''), 'evidence': evidence})
    if not likes or not labs:
        return None
    context = {'student': {'likes': list(likes), 'dislikes': list(dislikes)}, 'labs': labs}
    return {'system': SYSTEM, 'prompt': '각 연구실마다 items에 같은 id로 답해요.\n\n' + json.dumps(context, ensure_ascii=False),
            'schema': SCHEMA, 'model': MODEL, 'effort': EFFORT, 'check': {'ids': [l['id'] for l in labs]}}


def validate(job, raw):
    if not isinstance(raw, dict) or not isinstance(raw.get('items'), list):
        raise ValueError('형식이 맞지 않음')
    ids = set(job['check']['ids'])
    out = {}
    for item in raw['items']:
        if not isinstance(item, dict) or item.get('id') not in ids:
            continue
        text = re.sub(r'\s+', ' ', str(item.get('reason', ''))).strip()
        if 15 <= len(text) <= 140 and re.search('[가-힣]', text):
            out[item['id']] = text
    if not out:
        raise ValueError('쓸 수 있는 근거 문장이 없음')
    return {'version': VERSION, 'reasons': out}
