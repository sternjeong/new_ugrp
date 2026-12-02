"""Read-only 'what I understood' mirror for long free-text interests.

Rule based, no model call. Every slot value is a verbatim substring of the student's text and
carries the sentence it came from. It never judges who the student is, never fills a dimension the
student did not mention, and does not change search ranking or storage (docs/product/INTENT_MIRROR_SPEC.md).
"""
import re

MIN_CHARS = 40
MIN_DIMENSIONS = 2
QUOTE_LIMIT = 100
TOPIC_LIMIT = 30

# (key, label, pattern). Keywords only name a dimension; they do not score labs.
DIMENSIONS = (
    ('style', '하고 싶은 방식', re.compile(
        r'바이브\s*코딩|파이썬|(?<![A-Za-z])python(?![A-Za-z])|프레임워크|(?<![A-Za-z])framework(?![A-Za-z])|'
        r'기획|설계|직접\s*(?:만들|구현)|빠르게\s*만들|프로토타입|이론|증명|실험', re.I)),
    ('output', '만들고 싶은 결과', re.compile(
        r'데모|논문|창업|특허|(?<![A-Za-z])IP(?![A-Za-z])|제품|서비스|포트폴리오', re.I)),
    ('constraint', '환경·조건', re.compile(
        r'인턴|풀타임|\d+\s*개월|방학|자율|지도\s*(?:방식|스타일)|피드백|부담|요구\s*사항|개발\s*환경|공개\s*정책')),
)
LABELS = {'topic': '관심 주제', **{key: label for key, label, _ in DIMENSIONS}}


def sentences(text):
    """(start, end) spans of sentences, in the student's own text."""
    spans, start = [], 0
    for m in re.finditer(r'[.!?。]+\s+|\n+', text):
        spans.append((start, m.end()))
        start = m.end()
    spans.append((start, len(text)))
    return [(a, b) for a, b in spans if text[a:b].strip()]


def quote_around(text, span, hit):
    """Sentence containing the hit, cut on whitespace to QUOTE_LIMIT; always a slice of text."""
    a, b = span
    if b - a > QUOTE_LIMIT:
        a = max(a, hit.start() - QUOTE_LIMIT // 3)
        b = min(b, a + QUOTE_LIMIT)
        while a > span[0] and not text[a - 1].isspace():
            a += 1
        while b < span[1] and not text[b].isspace():
            b -= 1
    return text[a:b].strip()


def build_mirror(text, likes=(), dislikes=(), always=False):
    """Return {'slots': [...], 'missing': [...]} or None when the text does not say enough.

    Shown only when at least two dimensions were named and the text is long enough; length alone
    is not a trigger because a long text can repeat one thing. With always=True (the confirm step shown after
    every search) the gates are skipped: dimensions the student did not mention stay empty and are listed as missing.
    """
    text = (text or '').strip()
    if len(text) < MIN_CHARS and not always:
        return None
    spans = sentences(text)
    slots = []
    # The query interpreter can return a whole sentence tail for long text; that is not a topic name.
    # A phrase that names a way of working, an output or a condition belongs to those dimensions, not to the topic.
    likes = [like for like in likes if len(like) <= TOPIC_LIMIT and not any(pattern.search(like) for _, _, pattern in DIMENSIONS)]
    if likes:
        topic_quote = ''
        for like in likes:
            at = text.find(like)
            if at >= 0:
                span = next(s for s in spans if s[0] <= at < s[1])
                topic_quote = quote_around(text, span, re.search(re.escape(like), text))
                break
        slots.append({'key': 'topic', 'label': LABELS['topic'], 'values': list(likes), 'quote': topic_quote})
    for key, label, pattern in DIMENSIONS:
        hits = list(pattern.finditer(text))
        if not hits:
            continue
        values = list(dict.fromkeys(h.group(0).strip() for h in hits))
        first = hits[0]
        span = next(s for s in spans if s[0] <= first.start() < s[1])
        slots.append({'key': key, 'label': label, 'values': values, 'quote': quote_around(text, span, first)})
    if len(slots) < MIN_DIMENSIONS and not always:
        return None
    named = {slot['key'] for slot in slots}
    missing = [LABELS[key] for key, _, _ in DIMENSIONS if key not in named]
    return {'slots': slots, 'avoid': list(dislikes), 'missing': missing}


def course_pick(title):
    """A class title as a student would write it, and as the course lookup reads it exactly:
    '일반물리(H): 역학과 파동' → 일반물리, '반도체 소자 I' → 반도체 소자, '특강: 인지신경과학' → 인지신경과학."""
    from .curated_catalog import course_core
    name = course_core(title)
    return re.sub(r'\s*(?:I{1,3}|IV|Ⅰ|Ⅱ|Ⅲ|\d+)$', '', name).strip() or name


def course_names(catalog):
    """Every class name a student can pick, one per course family, for the confirm step's suggestions.

    Only names the course lookup reads back as that class: a title holding a particle or the word 강의·수업
    ('Lie군과 그 표현론', '글로벌기술전문가강의') is not found by its own name, so offering it would mislead.
    """
    cached = getattr(catalog, '_pick_names', None)
    if cached is not None:
        return cached
    from .curated_catalog import course_base
    names = {}
    for course in getattr(catalog, 'courses', ()):
        names.setdefault(course_base(course['title']), course_pick(course['title']))
    found = getattr(catalog, 'courses_named', None)
    out = sorted(n for n in names.values() if found is None or any(exact for _, exact in found([n], True)))
    try:
        catalog._pick_names = out
    except AttributeError:
        pass
    return out


def build_reading(text, likes=(), dislikes=(), catalog=None, courses=(), unnamed=()):
    """The three things ranking reads from a search, as the confirm step shows them.

    topics: liked phrases, searched by meaning in lab material. 'broad' marks a word the engine treats as too wide
    on its own (query_engine.BROAD), 'long' a sentence fragment the parser could not cut down, 'course' a class of
    exactly that name, whose labs the engine links as well.
    courses: liked phrases the student wrote as a class ('… 수업'), with the classes the engine found for each; an
    empty 'found' means the course link did nothing. Such a phrase is still searched by meaning like a topic.
    'pick' is the name to write for that class (course_pick), so a near match can be offered as a correction.
    avoid: disliked phrases; labs close to them rank lower.
    courses (argument): likes the LLM parser read as class names; they count as classes whatever the wording.
    unnamed: classes the student mentioned without a name ('확률 관련 수학 수업'), from the LLM parser; nothing is
    searched for them, the confirm step asks for the name.
    """
    from .curated_catalog import COURSE_CUE
    from .query_engine import BROAD, normalize
    norm = normalize(text or '')
    cue = bool(COURSE_CUE.search(norm)) or bool(courses)
    said = {re.sub(r'\s+', '', c).lower() for c in courses}
    named = (lambda phrase: catalog.courses_named([phrase], cue)) if hasattr(catalog, 'courses_named') else (lambda phrase: [])
    topics, courses = [], []
    for like in likes:
        found = named(like)
        as_class = re.search(r'\s*'.join(map(re.escape, like.split())) + r'\s*(?:수업|과목|강의|수강)', norm)
        if as_class or re.sub(r'\s+', '', like).lower() in said:
            courses.append({'phrase': like, 'found': [{'code': c['code'], 'name': c['title'], 'pick': course_pick(c['title']), 'exact': bool(exact)} for c, exact in found]})
        else:
            topics.append({'phrase': like, 'broad': re.sub(r'\s+', '', like).lower() in BROAD, 'long': len(like) > TOPIC_LIMIT,
                           'course': next((c['title'] for c, exact in found if exact), None)})
    return {'topics': topics, 'courses': courses, 'avoid': list(dislikes), 'unnamed': list(unnamed)}


MAX_VALUE_CHARS = 40
MAX_VALUES = 8


def clean_slots(raw):
    """Validate what the student confirmed. The student may edit freely, so values are not
    required to appear in the original text; they are marked as the student's own words."""
    if not isinstance(raw, list) or len(raw) > len(LABELS):
        raise ValueError('정리한 내용 형식이 올바르지 않아요.')
    cleaned, seen = [], set()
    for slot in raw:
        key = slot.get('key') if isinstance(slot, dict) else None
        values = slot.get('values') if isinstance(slot, dict) else None
        if key not in LABELS or key in seen or not isinstance(values, list) or len(values) > MAX_VALUES:
            raise ValueError('정리한 내용 형식이 올바르지 않아요.')
        seen.add(key)
        kept = []
        for value in values:
            if not isinstance(value, str):
                raise ValueError('정리한 내용 형식이 올바르지 않아요.')
            value = re.sub(r'\s+', ' ', value).strip()
            if len(value) > MAX_VALUE_CHARS:
                raise ValueError(f'각 항목은 {MAX_VALUE_CHARS}자 이하로 적어 주세요.')
            if value and value not in kept:
                kept.append(value)
        if kept:
            cleaned.append({'key': key, 'label': LABELS[key], 'values': kept})
    return cleaned
