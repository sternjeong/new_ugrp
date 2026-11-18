"""손으로 쓴 예전 렉처노트(HTML 파일 묶음)를 DB로 옮긴다.

기대하는 형식: index.html의 카드 순서가 강의 순서이고, 각 강 파일에는
<header class="course">와 <section class="lesson" id="lN">들이 있다.
"""
from html import unescape
from pathlib import Path
import re

from .store import NoteError

CARD = re.compile(r'<div class="card"><h3><a href="([\w-]+)\.html">')
HEADER = re.compile(r'<header class="course">.*?<h1>(.*?)</h1>\s*<p>(.*?)</p>', re.S)
TITLE = re.compile(r'<title>(.*?)</title>', re.S)
SECTION = re.compile(r'<section class="lesson" id="[\w-]+">(.*?)</section>', re.S)
H2 = re.compile(r'\s*<h2>(.*?)</h2>', re.S)
OLD_LINK = re.compile(r'href="(?:([\w-]+)\.html)?#l(\d+)"')
META = re.compile(r'\s*<div class="meta"><span class="date">(\d{4}-\d{2}-\d{2})</span>(.*?)</div>', re.S)


def plain(text):
    return unescape(re.sub(r'<[^>]+>', '', text)).strip()


def read_notes(folder):
    """폴더를 읽어 apply_edits에 넣을 편집 목록을 만든다."""
    folder = Path(folder)
    index = (folder / 'index.html').read_text(encoding='utf-8')
    slugs = CARD.findall(index)
    if not slugs:
        raise NoteError(f'{folder}/index.html에서 강의 카드를 찾지 못했습니다')
    edits = []
    for slug in slugs:
        page = (folder / f'{slug}.html').read_text(encoding='utf-8')
        header = HEADER.search(page)
        if not header:
            raise NoteError(f'{slug}.html에 강의 머리말이 없습니다')
        short = re.sub(r'^\d+강\s*·\s*', '', plain(TITLE.search(page).group(1)))
        edits.append({'op': 'add_lecture', 'lecture_slug': slug, 'title': plain(header.group(1)),
                      'short_title': short, 'summary': plain(header.group(2))})
        for inner in SECTION.findall(page):
            h2, meta = H2.match(inner), None
            if not h2:
                raise NoteError(f'{slug}.html의 세부 주제에 제목(h2)이 없습니다')
            rest = inner[h2.end():]
            meta = META.match(rest)
            if not meta:
                raise NoteError(f'{slug}.html "{plain(h2.group(1))}"에 날짜가 없습니다')
            edits.append({'op': 'add_lesson', 'lecture_slug': slug,
                          'title': re.sub(r'^\d+\.\s*', '', plain(h2.group(1))), 'date': meta.group(1),
                          'origin': plain(meta.group(2)), 'body_html': rest[meta.end():].strip()})
    return edits


def import_folder(store, folder):
    if store.toc():
        raise NoteError('DB에 이미 강의가 있습니다. 빈 DB에만 가져올 수 있습니다')
    changes = store.apply_edits(read_notes(folder), 'import')
    # 예전 주소(deploy.html#l4, #l2)를 새 주소(/l/deploy#s9)로 바꾼다. lN은 그 강의 N번째 세부 주제였다.
    by_lecture = {}
    for change in changes:
        if change['op'] == 'add_lesson':
            by_lecture.setdefault(change['lecture_slug'], []).append(change['lesson_id'])
    fixes = []
    for slug, ids in by_lecture.items():
        for lesson_id in ids:
            def new_link(match, own=slug):
                target = match.group(1) or own
                number = int(match.group(2))
                if target not in by_lecture or not 1 <= number <= len(by_lecture[target]):
                    return match.group(0)
                return f'href="/l/{target}#s{by_lecture[target][number - 1]}"'
            body = store.lesson(lesson_id)['body_html']
            fixed = OLD_LINK.sub(new_link, body)
            if fixed != body:
                fixes.append({'op': 'update_lesson', 'lesson_id': lesson_id, 'body_html': fixed})
    if fixes:
        store.apply_edits(fixes, 'import')
    return changes
