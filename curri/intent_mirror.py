"""What a search reads from a student's text, for the confirm step ('이렇게 이해했어요').

build_reading turns the engine's parse (liked phrases, disliked phrases, class names) into the three rows the
confirm step shows; course_names lists the class names it can suggest. Nothing here changes ranking.

Until 2026-12-02 this module also built the 'intent mirror' (four dimensions with quotes, confirmed by the student
and stored as confirmed_slots; docs/product/INTENT_MIRROR_SPEC.md). The confirm step replaced it and it was removed.
"""
import re

TOPIC_LIMIT = 30  # a liked phrase longer than this is a sentence fragment the parser could not cut down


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
