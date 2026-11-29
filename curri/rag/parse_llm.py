"""P1 LLM query parse (docs/plans/2026-11-28-engine-rnd.md): a model reads the whole query into liked and disliked
topics, ways of working and intent; the rule parser (classify_curated_query) stays as the fallback.

Why: students write dislikes in open vocabulary ('질색', '노잼', '정떨어졌', '꺼려져요', '체질이 아니다'), which rules keep
missing. On the 2.5k synthetic set (2026-11-28, literal topics only) the rule parser found 64% of the dislikes and
read 220 dislikes as likes; this prompt (haiku, 20 queries per call) found 96% and read 4 as likes, and refused 17
of 2,073 search queries against 77.

The query goes to the AI worker's queue like R7 (curri/llm_jobs.py, kind 'parse'), so a student who did not consent
to processing abroad, a client over its hourly limit, or a worker that is off gets the rule parse. A search waits
at most WAIT seconds; a slower answer is kept and used from the next search with the same text.
"""
import re
import time

from ..llm_jobs import QuotaExceeded, cache_key

KIND = 'parse'
PROMPT_VERSION = 'parse.v2'
MODEL, EFFORT = 'haiku', 'low'
WAIT = 8.0
MAX_TEXT = 500
MAX_PHRASES, MAX_CHARS = 8, 40
INTENTS = ('search', 'too_broad', 'need_likes', 'career', 'nonsense')
MESSAGES = {'too_broad': '조금 더 구체적인 연구 주제나 문제를 적어 주세요.', 'need_likes': '궁금한 연구 주제도 함께 적어 주세요.',
            'career': '연구실 추천을 위한 관심 분야나 연구 문제를 적어 주세요.', 'nonsense': '관심 있는 연구 주제나 문제를 적어 주세요.'}
LIST = {'type': 'array', 'items': {'type': 'string'}}
SCHEMA = {'type': 'object', 'properties': {
    'likes': LIST, 'dislikes': LIST, 'methods_like': LIST, 'methods_dislike': LIST, 'courses': LIST,
    'intent': {'type': 'string', 'enum': list(INTENTS)}},
    'required': ['likes', 'dislikes', 'methods_like', 'methods_dislike', 'courses', 'intent'], 'additionalProperties': False}
SYSTEM = '''포스텍 학부생이 연구실 검색창에 쓴 글을 검색 조건으로 바꿔요.
- likes: 학생이 관심 있거나 하고 싶은 연구 주제·대상·방법. 짧은 명사구(2–20자)로, 글에 쓴 표현을 살려서. 인사·자기소개·학년·잡담·망설임·요청 문구("~하는 곳 있나요")는 빼요. 좋다고 한 수업은 그 수업 이름을 넣어요. 글에 넓은 분야 이름(예: 딥러닝, HCI, 배터리, 반도체, 생물정보학)이 있으면 구체적인 주제와 함께 그 분야 이름도 따로 넣어요.
- dislikes: 피하고 싶거나 싫다·별로·질렸다·자신 없다·부담된다·꺼려진다·노잼·비선호 등으로 말한 주제. 짧은 명사구로. "싫지 않다", "나쁘지 않았다"는 싫어함이 아니에요.
- methods_like / methods_dislike: 연구 방식에 대한 선호(예: 웻랩, 드라이랩, 시뮬레이션, 이론, 실험, 코딩, 하드웨어 제작, 현장 조사, 동물실험, 사람 대상 연구). 주제가 아니라 일하는 방식일 때만.
- courses: 글에 나온 수업 이름 그대로.
- intent: search(찾을 주제가 있음) | too_broad(구체적 주제가 없음) | need_likes(싫어하는 것만 말함) | career(진로·절차 질문만 함) | nonsense(연구와 무관한 잡담·의미 없는 글).
지어내지 말고 글에 근거한 것만 써요. 영어 약어는 그대로 둬도 돼요.'''


def squash(text):
    return re.sub(r'\s+', '', text or '').lower()


def phrases(values):
    out = []
    for v in values or []:
        v = re.sub(r'\s+', ' ', str(v)).strip()[:MAX_CHARS]
        if len(squash(v)) > 1 and v not in out:
            out.append(v)
    return out[:MAX_PHRASES]


def validate(payload, raw):
    """The parse with the invariants the engine relies on: no one-letter phrase, no phrase both liked and disliked,
    and a search intent only with something to search for."""
    if not isinstance(raw, dict) or raw.get('intent') not in INTENTS:
        raise ValueError('결과 형식 오류')
    dislikes = phrases(list(raw.get('dislikes') or []) + list(raw.get('methods_dislike') or []))
    likes = [p for p in phrases(raw.get('likes')) if squash(p) not in {squash(d) for d in dislikes}]
    intent = raw['intent']
    if intent == 'search' and not likes:
        intent = 'need_likes' if dislikes else 'too_broad'
    return {'likes': likes, 'dislikes': dislikes, 'methods_like': phrases(raw.get('methods_like')),
            'courses': phrases(raw.get('courses')), 'intent': intent}


def merge(parsed, llm, mode='all'):
    """The rule parse (classify_curated_query) with the model's reading in place of its likes, dislikes and intent.
    mode='dislikes' takes only the model's dislikes (HyST-style constraint extraction, arXiv 2508.18048): the rule
    likes stay, minus any the model read as a dislike, and so does the rule intent unless the rules saw a negative
    cue they could not place."""
    if mode == 'dislikes':
        avoided = {squash(d) for d in llm['dislikes']}
        # A rule like inside a dislike, or holding one the model did not also like ('바이오 싫음'), was a misread dislike.
        # Such a like gives way to the model's likes inside it ('논리 반면에 통계' -> '논리').
        misread = lambda p: any(p in d or (d in p and not any(d in squash(l) for l in llm['likes'])) for d in avoided)
        likes = []
        for p in parsed['likes']:
            likes += [l for l in llm['likes'] if squash(l) in squash(p)] if misread(squash(p)) else [p]
        likes = list(dict.fromkeys(likes))
        out = dict(parsed, likes=likes, dislikes=llm['dislikes'], parser='llm-dislikes')
        if not likes and parsed['intent'] == 'search':
            out.update(intent=llm['intent'] if llm['intent'] != 'search' else 'need_likes', uncertain=False)
            out['message'] = MESSAGES.get(out['intent'])
        elif parsed['intent'] == 'need_clarification' and llm['dislikes']:
            intent = 'search' if likes else 'need_likes'
            out.update(intent=intent, uncertain=False, message=MESSAGES.get(intent))
        return out
    out = dict(parsed, likes=llm['likes'], dislikes=llm['dislikes'], intent=llm['intent'], uncertain=False,
               message=MESSAGES.get(llm['intent']), parser='llm')
    return out


class LlmParse:
    def __init__(self, jobs, wait=WAIT, sleep=time.sleep):
        self.jobs, self.wait, self.sleep = jobs, wait, sleep
        self.memo = {}
        jobs.register(KIND, validate)

    @staticmethod
    def key(text):
        return cache_key(KIND, PROMPT_VERSION, MODEL, text)

    def __call__(self, text, remote=True):
        """The validated parse, or None when the worker cannot answer in time (the caller keeps the rule parse).
        remote=False uses only parses already made."""
        text = re.sub(r'\s+', ' ', (text or '').strip())
        if text in self.memo:
            return self.memo[text]
        if not text or len(text) > MAX_TEXT:
            return None
        job = self.jobs.get(key=self.key(text))
        if (job is None or job['status'] == 'failed') and remote and self.jobs.online():
            try:
                job = self.jobs.submit(KIND, self.key(text), {'text': text, 'system': SYSTEM, 'prompt': text, 'schema': SCHEMA,
                                                             'model': MODEL, 'effort': EFFORT})
            except QuotaExceeded:
                job = None
        deadline = time.time() + (self.wait if remote else 0)
        while job is not None and job['status'] in ('queued', 'running') and time.time() < deadline:
            self.sleep(0.25)
            job = self.jobs.get(job_id=job['id'])
        if job is None or job['status'] != 'done' or not isinstance(job['result'], dict):
            return None
        self.memo[text] = job['result']
        if len(self.memo) > 4096:
            self.memo.pop(next(iter(self.memo)))
        return job['result']
