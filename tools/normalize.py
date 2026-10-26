"""Format rules for the lab data clean copy (docs/plans/2026-10-25-lab-data-normalization.md).

Rule-based and deterministic, no LLM (CASES R-12). Each function returns the cleaned value; callers keep the
original next to it, so nothing meaningful is lost. Case numbers refer to data/curation/CASES.md.
"""
import json
import re
import unicodedata
import urllib.parse
from pathlib import Path

from romanize import SURNAME_VARIANTS

# A-14: department names as the school officially writes them. The source files were corrected on 2026-10-25
# (a G-05 exception); this stays for the crawl records and older reviews that still carry the old spelling.
OFFICIAL_DEPARTMENTS = {'인문사회과학부': '인문사회학부'}


def department(name: str) -> str:
    return OFFICIAL_DEPARTMENTS.get(name, name)


# ---------- text ----------

ZERO_WIDTH = re.compile('[​‌‍⁠﻿]')


def text(s: str | None) -> str | None:
    """Line breaks as \\n, no trailing spaces, at most one blank line in a row, no zero-width characters."""
    if s is None:
        return None
    s = ZERO_WIDTH.sub('', s.replace('\r\n', '\n').replace('\r', '\n')).replace(' ', ' ')
    s = re.sub(r'[ \t]+\n', '\n', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    s = s.strip()
    return s or None


JS_NOISE = re.compile(r'function\s*\w*\s*\(|document\.(getElementById|querySelector)|\bvar \w+ =')


def text_noise(s: str | None) -> list[str]:
    """Kinds of site leftovers still in a pasted intro (B-07). Reported, not removed: cutting them out by rule
    could also cut research text."""
    if not s:
        return []
    return ['script_code'] if JS_NOISE.search(s) else []


def line(s: str | None) -> str | None:
    """One-line value: inner whitespace collapsed to single spaces."""
    if s is None:
        return None
    s = re.sub(r'\s+', ' ', ZERO_WIDTH.sub('', unicodedata.normalize('NFC', s))).strip()
    return s or None


# ---------- URLs ----------

# Query parameters that only carry a session, a login choice or a cookie check. Opening the page without them
# gives the same page (checked 2026-10-25 for authuser on Google Sites).
JUNK_PARAMS = {'phpsessid', 'jsessionid', 'sid_', 'authuser', 'pli', 'ckattempt', 'usp'}
SCHOLAR_KEEP = {'user'}


def url(u: str | None) -> str | None:
    u = line(u)
    if not u:
        return None
    parts = urllib.parse.urlsplit(u)
    if not parts.query:
        return u
    scholar = parts.netloc.startswith('scholar.google.')
    kept = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
            if (k in SCHOLAR_KEEP if scholar else k.lower() not in JUNK_PARAMS)]
    query = urllib.parse.urlencode(kept, quote_via=urllib.parse.quote, safe='/')
    if query == parts.query or [*urllib.parse.parse_qsl(query)] == [*urllib.parse.parse_qsl(parts.query)]:
        query = parts.query  # keep the original encoding when nothing was removed
    return urllib.parse.urlunsplit(parts._replace(query=query))


# ---------- lab names ----------

SUFFIX = re.compile(r'^(lab\.?|laboratory|group|research group|team)$', re.I)
SMALL_WORDS = {'a', 'an', 'and', 'at', 'by', 'for', 'from', 'in', 'of', 'on', 'or', 'the', 'to', 'via', 'with'}
SURNAMES = {v for vs in SURNAME_VARIANTS.values() for v in vs}


def _suffix_word(w: str) -> str:
    """LAB / lab. / Lab. -> Lab, LABORATORY -> Laboratory, GROUP -> Group."""
    low = w.lower().rstrip('.')
    return {'lab': 'Lab', 'laboratory': 'Laboratory', 'group': 'Group'}.get(low, w)


def _title(words: list[str]) -> list[str]:
    out = []
    for i, w in enumerate(words):
        if i and w.lower() in SMALL_WORDS:
            out.append(w.lower())
        elif SUFFIX.match(w):
            out.append(_suffix_word(w))
        elif len(re.sub(r'[^A-Za-z]', '', w)) <= 3 and w.lower() not in SURNAMES or '/' in w or w.startswith('('):
            out.append(w)  # short acronyms (AI, CNS) and slash pairs (MEMS/NEMS) stay as written
        else:
            out.append('-'.join(p[:1].upper() + p[1:].lower() for p in w.split('-')))
    return out


def fix_caps(name: str) -> tuple[str, bool]:
    """(name, unsure). All-caps names of three or more words become title case. Shorter all-caps names may be
    acronyms (MAGIC LAB), so only the suffix word changes, a surname becomes title case (KWON LAB -> Kwon Lab),
    and the name is marked unsure for a person to look at."""
    words = name.split()
    letters = re.sub(r'[^A-Za-z]', '', name)
    if not letters or letters != letters.upper():
        # mixed case: only the suffix word, and a capitalised surname before it (KIM Group at POSTECH)
        out = []
        for i, w in enumerate(words):
            nxt = words[i + 1] if i + 1 < len(words) else ''
            if SUFFIX.match(w):
                out.append(_suffix_word(w))
            elif w.isupper() and w.lower() in SURNAMES and SUFFIX.match(nxt):
                out.append(w[:1] + w[1:].lower())
            else:
                out.append(w)
        return ' '.join(out), False
    core = [w for w in words if not SUFFIX.match(w)]
    if len(words) >= 3:
        return ' '.join(_title(words)), False
    out = []
    unsure = False
    has_suffix = len(core) < len(words)
    for w in words:
        if SUFFIX.match(w):
            out.append(_suffix_word(w))
        elif has_suffix and w.lower() in SURNAMES:
            out.append(w[:1] + w[1:].lower())
        else:
            out.append(w)
            unsure = unsure or len(re.sub(r'[^A-Za-z]', '', w)) > 1
    return ' '.join(out), unsure and bool(core)


SHORT_TAIL = re.compile(r'^(lab\.?|laboratory|group|research|team)$', re.I)


def is_compound_word(w: str) -> bool:
    """Two or more capitalised words written together (ComputerVision, DataSolid): a name, not an acronym."""
    parts = re.findall(r'[A-Z][a-z]+', w)
    return len(parts) >= 2 and ''.join(parts) == w and all(len(p) >= 4 for p in parts)


def is_short_form(s: str) -> bool:
    """An acronym-like name: every word is a suffix word or carries two or more capitals, a digit with capitals,
    or a capital after a lowercase letter (eCatLab, MADs, 3MNS, Com-X, CREATE WQ, CSS Research Group)."""
    words = s.split()
    if not words or len(words) > 3:
        return False
    core = [w for w in words if not SHORT_TAIL.match(w)]
    if not core:
        return False
    for w in core:
        caps = sum(c.isupper() for c in w)
        if is_compound_word(w) or not (caps >= 2 or re.search(r'[a-z][A-Z]', w) or (re.search(r'\d', w) and caps)):
            return False
    return True


def initials_match(short: str, full: str) -> bool:
    """The capitals of the short form appear in order as the first letters of the words of the full name
    (words split on spaces and hyphens, small words skippable): THE ~ Thermal-Hydraulics and Energy."""
    letters = [c.lower() for c in re.sub(r'\b(lab|laboratory|group)\b', '', short, flags=re.I) if c.isalpha() and c.isupper()]
    heads = [w[0].lower() for w in re.split(r'[\s\-/&,]+', full) if w and w[0].isalpha()]
    i = 0
    for h in heads:
        if i < len(letters) and h == letters[i]:
            i += 1
    return len(letters) >= 2 and i == len(letters)


def _with_suffix(full: str, suffix: str | None) -> str:
    if not suffix:
        return full
    last = full.split()[-1] if full.split() else ''
    return full if SUFFIX.match(last) or re.search(r'\b(lab|laboratory|group)\b', full, re.I) else f'{full} {suffix}'


def split_en_name(raw: str | None) -> dict:
    """English lab name -> {full, acronym, alias, unsure, rule}. Format target: `full (acronym)`."""
    s = line(raw)
    out = {'full': None, 'acronym': None, 'alias': None, 'unsure': False, 'rule': None}
    if not s:
        return out
    s = re.sub(r'\s*\.$', '', s) if re.search(r'\bLab\.$', s, re.I) else s
    # "Statistics and Data Science / SDS / Lab."  "Experience Design & Engineering / EDEN"
    m = re.fullmatch(r'(?P<full>[^/()]+?)\s*/\s*(?P<acr>[^/()\s]+)\s*(?:/\s*(?P<suf>Lab\.?|Laboratory|Group))?', s)
    if m and is_short_form(m['acr']):
        suf = _suffix_word(m['suf']) if m['suf'] else None
        out.update(full=_with_suffix(m['full'], suf), acronym=f"{m['acr']} {suf}" if suf else m['acr'], rule='slash')
    # "Full (ACR)"  "Full (ACR) Lab"  "Full(ACR) Lab"
    elif m := re.fullmatch(r'(?P<out>[^()]+?)\s*\((?P<inn>[^()]+)\)\s*(?P<suf>Lab\.?|LAB|lab|Laboratory|Group)?', s):
        outer, inner, suf = m['out'].strip(), m['inn'].strip(), (_suffix_word(m['suf']) if m['suf'] else None)
        if is_short_form(inner) and not is_short_form(outer):
            out.update(full=_with_suffix(outer, suf), acronym=_with_suffix(inner, suf) if suf else inner, rule='full(acr)')
        elif is_short_form(outer) and len(inner.split()) >= 2:
            # "SMART(Sustainable Materials & ...) Lab", "SMALL Lab(Single-molecule ...)", "ACHES LAB (Advanced ...)"
            outer_fixed = fix_caps(outer)[0]
            suffix = suf or next((_suffix_word(w) for w in outer.split() if SUFFIX.match(w)), None)
            out.update(full=_with_suffix(inner, suffix), acronym=_with_suffix(outer_fixed, suf) if suf else outer_fixed,
                       rule='acr(full)')
        elif initials_match(outer, inner):
            # "THE System (Thermal-Hydraulics and Energy system) lab"
            out.update(full=_with_suffix(inner, suf or 'Lab'), acronym=_with_suffix(outer, suf or 'Lab'), rule='acr(full)')
        else:
            # "(Seo Research Group)", "(Big Data Lab)": another name, not an acronym
            out.update(full=_with_suffix(outer, suf), alias=inner, rule='alias')
    else:
        out.update(full=s)
    for k in ('full', 'acronym', 'alias'):
        if out[k]:
            fixed, unsure = fix_caps(out[k])
            out[k] = fixed
            out['unsure'] = out['unsure'] or (unsure and k == 'full' and not out['acronym'])
    # A name that is only a short form ("HERO Lab", "CELL") has no written-out name: acronym, no full name.
    if out['full'] and not out['acronym'] and is_short_form(out['full']):
        out['acronym'], out['full'] = out['full'], None
        out['unsure'] = False
    full = out['full'] or ''
    if '(' in full or len(re.findall(r'\b(lab|laboratory|team)\b', full, re.I)) >= 2:
        out['unsure'] = True  # parentheses left over, or two labs written in one name
    if out['alias'] and full.split() and is_short_form(full.split()[-1]):
        out['unsure'] = True  # "… Signal Transduction MIMEst (Ara's Lab)": acronym inside the full name
    if out['acronym'] and re.fullmatch(r'\w+ (Lab|Group)', out['acronym']) and out['acronym'].split()[0].lower() in SURNAMES:
        out['unsure'] = True  # "KIM LAB (Ultrasound Research Group)": surname lab name, not an acronym
    return out


def display_name(name_ko: str | None, full_en: str | None, acronym: str | None, alias: str | None) -> str | None:
    primary = name_ko or full_en or acronym
    if not primary:
        return None
    extra = acronym if acronym and acronym != primary else alias
    return f'{primary} ({extra})' if extra and extra not in primary else primary


def acronym_candidates(acronym: str, body: str | None, limit: int = 3) -> list[str]:
    """Word runs in the intro text whose first letters spell the acronym (MOAI -> "Medical ... AI"). For a person
    to choose from; never applied automatically (R-12)."""
    if not body:
        return []
    letters = [c.lower() for c in re.sub(r'\b(lab|laboratory|group)\b', '', acronym, flags=re.I) if c.isalpha()]
    if len(letters) < 2:
        return []
    found = []
    for ln in body.split('\n'):
        words = re.findall(r"[A-Za-z][A-Za-z'\-]*", ln)
        for i in range(len(words)):
            j, k, run = i, 0, []
            while j < len(words) and k < len(letters) and len(run) < len(letters) * 2 + 2:
                w = words[j]
                if w[0].lower() == letters[k] and (w[0].isupper() or k == 0):
                    k += 1
                    run.append(w)
                elif run and w.lower() in SMALL_WORDS:
                    run.append(w)
                else:
                    break
                j += 1
            if k == len(letters) and words[i][0].isupper():
                cand = ' '.join(run)
                if cand.lower() not in (c.lower() for c in found) and cand.replace(' ', '').lower() != ''.join(letters):
                    found.append(cand)
    return found[:limit]


# ---------- research areas ----------

LEAD = re.compile(r'^\s*(?:[-•·*▪■□◦○●–—>※✓✔]+|\(?\d{1,2}[.)]|\(\d{1,2}\)|[①-⑳]|[IVX]{1,4}\.)\s*')
HANGUL = re.compile(r'[가-힣]')


def area(raw: str) -> dict:
    """One research area name -> {name, name_en, name_ko, kind, raw}. kind: area | heading | sentence."""
    s = line(raw) or ''
    s = LEAD.sub('', s).strip()
    kind = 'area'
    if s.endswith(':') or s.endswith('：'):
        kind, s = 'heading', s[:-1].strip()
    if re.search(r'[.;,]$', s) and not re.search(r'\b(etc|al|Inc|Co)\.$', s):
        s = s[:-1].strip()
    words = s.split()
    if kind == 'area' and (len(words) >= 14 or (re.search(r'\.\s*$', raw.strip()) and len(words) >= 6)):
        kind = 'sentence'  # a description written as an area, not a name
    letters = re.sub(r'[^A-Za-z]', '', s)
    if sum(len(re.sub(r'[^A-Za-z]', '', w)) >= 4 for w in words) >= 2 and letters == letters.upper() and not HANGUL.search(s):
        s = ' '.join(_title(words))
    name_en = name_ko = None
    m = re.fullmatch(r'(?P<a>[^()]+?)\s*\((?P<b>[^()]+)\)', s)
    if m:
        a, b = m['a'].strip(), m['b'].strip()
        if HANGUL.search(b) and not HANGUL.search(a):
            name_en, name_ko = a, b
        elif HANGUL.search(a) and not HANGUL.search(b) and re.search(r'[A-Za-z]{3}', b):
            name_ko, name_en = a, b
    if not name_en and not name_ko:
        if HANGUL.search(s):
            name_ko = s if not re.search(r'[A-Za-z]{3,}.*[A-Za-z]{3,}', re.sub(r'\([^)]*\)', '', s)) else None
        else:
            name_en = s
    # raw only when the format changed, so an unchanged name is not stored twice
    return {'name': s, 'name_en': name_en, 'name_ko': name_ko, 'kind': kind, 'raw': raw if raw != s else None}


def areas(raws: list[str] | None) -> list[dict]:
    out, seen = [], set()
    for r in raws or []:
        a = area(r)
        key = a['name'].casefold()
        if a['name'] and key not in seen:
            seen.add(key)
            out.append(a)
    return out


# ---------- human overrides ----------

OVERRIDES = Path(__file__).resolve().parent.parent / 'data/curation/lab_overrides.json'


def load_overrides() -> dict:
    """Decisions a person made after the review: {advisor_id: {field: value, "source", "why", "decided"}}.
    The review records (advisors.jsonl) stay as they were saved (CASES A-15, A-16, D-11)."""
    return json.loads(OVERRIDES.read_text()) if OVERRIDES.exists() else {}


def openalex_ids(review: dict, override: dict) -> list[str]:
    """The OpenAlex author ids to use: the override's list when a person corrected them (D-11), else the review's."""
    if 'openalex_author_ids' in override:
        return list(override['openalex_author_ids'])
    return list(review.get('openalex_author_ids') or [])
