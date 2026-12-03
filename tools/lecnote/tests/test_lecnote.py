"""lecnote 테스트. 실제 Claude는 부르지 않는다(가짜 Provider 사용).

실행: python3 -m unittest discover tools/lecnote/tests
"""
from datetime import date
import json
import sqlite3
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lecnote.chat import AnswerStream, ClaudeCliProvider, build_prompt  # noqa: E402
from lecnote.importer import import_folder  # noqa: E402
from lecnote.sanitize import clean_html  # noqa: E402
from lecnote.server import make_server  # noqa: E402
from lecnote.store import NoteError, Store  # noqa: E402

LECTURE = {'op': 'add_lecture', 'lecture_slug': 'git', 'title': 'Git: 저장 기록', 'short_title': 'Git'}


def lesson(title='브랜치', body='<p>설명</p>'):
    return {'op': 'add_lesson', 'lecture_slug': 'git', 'title': title, 'body_html': body, 'date': '2026-11-18'}


class TempStore(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.store = Store(Path(self.dir.name) / 'notes.sqlite')


class StoreTest(TempStore):
    def test_add_and_read(self):
        changes = self.store.apply_edits([LECTURE, lesson('브랜치'), lesson('커밋')], 'g1')
        self.assertEqual([c['op'] for c in changes], ['add_lecture', 'add_lesson', 'add_lesson'])
        toc = self.store.toc()
        self.assertEqual((toc[0]['number'], toc[0]['short_title']), (1, 'Git'))
        self.assertEqual([row['title'] for row in toc[0]['lessons']], ['브랜치', '커밋'])
        self.assertEqual(self.store.lecture('git')['lessons'][0]['body_html'], '<p>설명</p>')
        self.assertIsNone(self.store.lecture('none'))

    def test_bad_batch_changes_nothing(self):
        version = self.store.version()
        with self.assertRaises(NoteError):
            self.store.apply_edits([LECTURE, lesson(), {'op': 'add_lesson', 'lecture_slug': 'nope', 'title': 'x',
                                                         'body_html': 'y'}], 'g1')
        self.assertEqual(self.store.toc(), [])
        self.assertEqual(self.store.version(), version)

    def test_rejects_bad_input(self):
        for edit in ({'op': 'add_lecture', 'lecture_slug': 'Bad Slug', 'title': 't'}, {'op': 'drop_everything'},
                     {'op': 'update_lesson', 'lesson_id': 99, 'title': 't'}):
            with self.assertRaises(NoteError):
                self.store.apply_edits([edit], 'g')
        self.store.apply_edits([LECTURE], 'g')
        with self.assertRaises(NoteError):
            self.store.apply_edits([LECTURE], 'g2')
        with self.assertRaises(NoteError):
            self.store.apply_edits([lesson(body='')], 'g3')

    def test_update_then_undo(self):
        lesson_id = self.store.apply_edits([LECTURE, lesson()], 'g1')[1]['lesson_id']
        self.store.apply_edits([{'op': 'update_lesson', 'lesson_id': lesson_id, 'body_html': '<p>새 설명</p>'}], 'g2')
        self.assertEqual(self.store.lesson(lesson_id)['body_html'], '<p>새 설명</p>')
        self.assertEqual(self.store.lesson(lesson_id)['title'], '브랜치')
        self.assertEqual(self.store.last_group(), 'g2')
        self.assertEqual(self.store.undo('g2'), 1)
        self.assertEqual(self.store.lesson(lesson_id)['body_html'], '<p>설명</p>')
        self.assertEqual(self.store.undo('g2'), 0)

    def test_edit_dates_accumulate(self):
        lesson_id = self.store.apply_edits([LECTURE, lesson()], 'g1')[1]['lesson_id']
        edited = lambda: self.store.lecture('git')['lessons'][0]['edited']
        self.assertEqual(edited(), [])
        for grp, text in (('g2', '둘'), ('g3', '셋'), ('import', '주소 정리')):
            self.store.apply_edits([{'op': 'update_lesson', 'lesson_id': lesson_id, 'body_html': f'<p>{text}</p>'}], grp)
        today = date.today().isoformat()
        self.assertEqual(edited(), [today])  # 같은 날 여러 번 고쳐도 한 번만 적는다
        with sqlite3.connect(self.store.path) as db:
            db.execute("UPDATE revisions SET created_at='2026-01-05T10:00:00' WHERE grp='g2'")
        self.assertEqual(edited(), ['2026-01-05', today])
        self.store.undo('g3')
        self.assertEqual(edited(), ['2026-01-05'])

    def test_undo_create_and_delete(self):
        self.store.apply_edits([LECTURE, lesson('브랜치')], 'g1')
        added = self.store.apply_edits([{**LECTURE, 'lecture_slug': 'new'}, {**lesson('새 주제'), 'lecture_slug': 'new'}],
                                       'g2')
        self.assertEqual(self.store.undo('g2'), 2)
        self.assertEqual([row['slug'] for row in self.store.toc()], ['git'])
        first = self.store.toc()[0]['lessons'][0]['id']
        self.store.apply_edits([{'op': 'delete_lesson', 'lesson_id': first}], 'g3')
        self.assertIsNone(self.store.lesson(first))
        self.store.undo('g3')
        self.assertEqual(self.store.lesson(first)['title'], '브랜치')
        self.assertIsNone(self.store.lesson(added[1]['lesson_id']))

    def test_undo_keeps_lecture_with_later_lessons(self):
        self.store.apply_edits([LECTURE], 'g1')
        self.store.apply_edits([lesson()], 'g2')
        with self.assertRaises(NoteError):
            self.store.undo('g1')
        self.assertEqual(len(self.store.toc()), 1)

    def test_version_moves_on_every_change(self):
        start = self.store.version()
        self.store.apply_edits([LECTURE], 'g1')
        self.store.undo('g1')
        self.assertEqual(self.store.version(), start + 2)


class SanitizeTest(unittest.TestCase):
    def test_keeps_note_markup(self):
        html = ('<p class="q">"질문"</p><div class="key"><b>핵심 한 줄</b> 요점</div>'
                '<div class="table-scroll"><table><tr><th>a</th><td colspan="2">b</td></tr></table></div>'
                '<pre><code>ls | wc -l</code></pre><details class="check"><summary>Q</summary><p>A</p></details>'
                '<a href="/l/git#s1">1강</a>')
        self.assertEqual(clean_html(html), html)

    def test_removes_dangerous_parts(self):
        dirty = ('<p onclick="x()" style="color:red">글<script>alert(1)</script></p><img src=x onerror=alert(1)>'
                 '<a href="javascript:alert(1)">링크</a><iframe src="//evil"></iframe><style>p{}</style>')
        self.assertEqual(clean_html(dirty), '<p>글</p><a>링크</a>')

    def test_escapes_text_and_closes_tags(self):
        self.assertEqual(clean_html('<p>1 < 2 & <b>굵게'), '<p>1 &lt; 2 &amp; <b>굵게</b></p>')
        self.assertEqual(clean_html('</div>글</p>'), '글')


class ImporterTest(TempStore):
    def test_imports_old_notes(self):
        folder = Path(self.dir.name) / 'old'
        folder.mkdir()
        (folder / 'index.html').write_text(
            '<div class="card"><h3><a href="git.html">1강 · Git</a></h3></div>'
            '<div class="card"><h3><a href="web.html">2강 · 웹</a></h3></div>', encoding='utf-8')
        page = ('<title>{n}강 · {short}</title><header class="course"><div class="label">교실 · 제{n}강</div>'
                '<h1>{short}: 긴 제목</h1>\n<p>소개 글</p></header>{sections}')
        section = ('<section class="lesson" id="l{i}">\n  <h2>{i}. 주제 {i}</h2>\n  <div class="meta">'
                   '<span class="date">2026-11-1{i}</span> 질문에서 나온 주제</div>\n  <p>본문 {i} {link}</p>\n</section>')
        (folder / 'git.html').write_text(page.format(n=1, short='Git', sections=''.join(
            section.format(i=i, link='') for i in (1, 2))), encoding='utf-8')
        (folder / 'web.html').write_text(page.format(n=2, short='웹', sections=section.format(
            i=1, link='<a href="git.html#l2">깃 2</a> <a href="#l1">여기</a>')), encoding='utf-8')
        import_folder(self.store, folder)
        toc = self.store.toc()
        self.assertEqual([(row['slug'], row['short_title'], row['title']) for row in toc],
                         [('git', 'Git', 'Git: 긴 제목'), ('web', '웹', '웹: 긴 제목')])
        self.assertEqual([row['title'] for row in toc[0]['lessons']], ['주제 1', '주제 2'])
        web = self.store.lecture('web')['lessons'][0]
        self.assertEqual((web['date'], web['origin']), ('2026-11-11', '질문에서 나온 주제'))
        second_git = toc[0]['lessons'][1]['id']
        self.assertIn(f'href="/l/git#s{second_git}"', web['body_html'])
        self.assertIn(f'href="/l/web#s{web["id"]}"', web['body_html'])
        with self.assertRaises(NoteError):
            import_folder(self.store, folder)


class AnswerStreamTest(unittest.TestCase):
    def test_streams_answer_from_partial_json(self):
        full = json.dumps({'answer': '포트는 "문"입니다.\n둘째 줄 \\ 끝', 'edits': [{'op': 'add_lesson'}]}, ensure_ascii=False)
        for size in (1, 3, 7, len(full)):
            stream = AnswerStream()
            text = ''.join(stream.feed(full[i:i + size]) for i in range(0, len(full), size))
            self.assertEqual(text, '포트는 "문"입니다.\n둘째 줄 \\ 끝', size)

    def test_escaped_unicode_split_midway(self):
        full = '{"answer": "A\\ud55c\\uae00B"}'
        stream = AnswerStream()
        self.assertEqual(''.join(stream.feed(ch) for ch in full), 'A한글B')


class PromptTest(TempStore):
    def test_prompt_carries_context_and_flag(self):
        self.store.apply_edits([LECTURE, lesson('브랜치', '<p>가지</p>')], 'g')
        toc, lecture = self.store.toc(), self.store.lecture('git')
        lesson_id = lecture['lessons'][0]['id']
        prompt = build_prompt('궁금해요', True, toc, lecture, lesson_id)
        for part in ('slug=git', f'id={lesson_id}', '<p>가지</p>', '지금 화면에 보이는 곳', '[노트 반영: 예]', '궁금해요'):
            self.assertIn(part, prompt)
        self.assertIn('[노트 반영: 아니오]', build_prompt('q', False, toc, None, None))

    def test_command_line(self):
        provider = ClaudeCliProvider({'model': 'sonnet'}, '.')
        plain = provider.command_line('sys', None, False)
        self.assertNotIn('--json-schema', plain)
        self.assertNotIn('--resume', plain)
        self.assertEqual(plain[plain.index('--tools') + 1], 'Read,Grep,Glob')
        self.assertFalse({'Edit', 'Write', 'Bash'} & set(plain[plain.index('--tools') + 1].split(',')))
        applied = provider.command_line('sys', 'abc', True)
        self.assertEqual(applied[applied.index('--resume') + 1], 'abc')
        self.assertIn('--json-schema', applied)


class FakeProvider:
    """정해 둔 답을 내는 가짜 챗봇. 받은 요청을 기록한다."""
    def __init__(self):
        self.calls, self.edits = [], []

    def ask(self, prompt, system, session_id=None, apply=False):
        self.calls.append({'prompt': prompt, 'session_id': session_id, 'apply': apply})
        yield 'delta', '답'
        yield 'delta', '변'
        yield 'done', {'answer': '답변', 'edits': self.edits, 'session_id': 'session-1'}


class ServerTest(TempStore):
    def setUp(self):
        super().setUp()
        self.store.apply_edits([LECTURE, lesson()], 'seed')
        self.provider = FakeProvider()
        self.server = make_server(self.store, self.provider, {'course_title': '시험 교실'}, port=0)
        self.base = f'http://127.0.0.1:{self.server.server_address[1]}'
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=5) as response:
            return response.read().decode()

    def post(self, path, body, header=True):
        request = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                         headers={'Content-Type': 'application/json', **({'X-Lecnote': '1'} if header else {})})
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.read().decode()

    def ask(self, **body):
        events, name = [], None
        for line in self.post('/api/chat', body).splitlines():
            if line.startswith('event: '):
                name = line[7:]
            elif line.startswith('data: '):
                events.append((name, json.loads(line[6:])))
        return events

    def test_pages_and_api(self):
        self.assertIn('id="chatApply"', self.get('/'))
        self.assertIn('id="side"', self.get('/l/git'))
        self.assertIn('EventSource', self.get('/static/app.js'))
        toc = json.loads(self.get('/api/toc'))
        self.assertEqual(toc['course']['title'], '시험 교실')
        self.assertEqual(json.loads(self.get('/api/lecture/git'))['lessons'][0]['title'], '브랜치')
        for path in ('/api/lecture/none', '/static/../store.py', '/static/secret.txt'):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.get(path)
            self.assertEqual(caught.exception.code, 404)
            caught.exception.close()

    def test_post_needs_header(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post('/api/chat/new', {}, header=False)
        self.assertEqual(caught.exception.code, 403)
        caught.exception.close()

    def test_chat_without_apply_never_edits(self):
        chat_id = json.loads(self.post('/api/chat/new', {}))['chat_id']
        self.provider.edits = [lesson('몰래 추가')]  # 챗봇이 편집을 보내도, 반영 체크가 없으면 무시한다
        version = self.store.version()
        events = self.ask(chat_id=chat_id, question='질문', apply=False, lecture_slug='git', lesson_id=None)
        self.assertEqual([name for name, _ in events], ['delta', 'delta', 'done'])
        self.assertEqual(events[-1][1], {'answer': '답변', 'changes': [], 'group': None, 'problem': None})
        self.assertEqual(self.store.version(), version)
        self.assertEqual([m['role'] for m in self.store.messages(chat_id)], ['user', 'assistant'])
        # 두 번째 질문은 첫 답에서 받은 세션을 이어 쓴다
        self.ask(chat_id=chat_id, question='또 질문', apply=False, lecture_slug=None, lesson_id=None)
        self.assertEqual([call['session_id'] for call in self.provider.calls], [None, 'session-1'])

    def test_chat_apply_edits_cleans_and_undoes(self):
        chat_id = json.loads(self.post('/api/chat/new', {}))['chat_id']
        self.provider.edits = [lesson('커밋', '<p>저장<script>alert(1)</script></p>')]
        done = self.ask(chat_id=chat_id, question='추가해 줘', apply=True, lecture_slug='git', lesson_id=None)[-1][1]
        self.assertEqual(done['changes'][0]['title'], '커밋')
        added = self.store.lesson(done['changes'][0]['lesson_id'])
        self.assertEqual((added['body_html'], added['origin']), ('<p>저장</p>', '질문에서 나온 주제'))
        self.assertTrue(self.provider.calls[0]['apply'])
        self.assertEqual(json.loads(self.post('/api/undo', {'group': done['group']})), {'undone': 1})
        self.assertEqual(len(self.store.toc()[0]['lessons']), 1)

    def test_chat_cannot_delete_and_bad_edit_is_reported(self):
        chat_id = json.loads(self.post('/api/chat/new', {}))['chat_id']
        first = self.store.toc()[0]['lessons'][0]['id']
        self.provider.edits = [lesson('함께 온 편집'), {'op': 'delete_lesson', 'lesson_id': first}]
        done = self.ask(chat_id=chat_id, question='지워 줘', apply=True, lecture_slug='git', lesson_id=first)[-1][1]
        self.assertEqual(done['changes'], [])
        self.assertIn('반영하지 못했습니다', done['problem'])
        self.assertEqual([row['title'] for row in self.store.toc()[0]['lessons']], ['브랜치'])

    def test_bad_chat_request(self):
        events = self.ask(chat_id=999, question='질문', apply=False)
        self.assertEqual(events[0][0], 'error')
        self.assertEqual(self.provider.calls, [])


if __name__ == '__main__':
    unittest.main()
