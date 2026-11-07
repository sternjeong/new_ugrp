import http.cookiejar
import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from curri.catalog import Catalog
from curri.community import Community
from curri.server import make_server
from curri.store import Store
from test_catalog import fixture

CONCEPTS = {'_about': 'test', 'concepts': [{'id': 'machine_learning', 'ko': 'AI·기계학습', 'kind': 'method', 'keywords': []}, {'id': 'robotics', 'ko': '로봇', 'kind': 'domain', 'keywords': []}]}
SEED = {'demo_password': 'demo-password-1', 'users': [
    {'key': 'g1', 'email': 'grad@postech.example', 'nickname': '김선배', 'role': 'graduate', 'lab_id': 'duplicate',
     'account': {'real_name': '김선배', 'school': 'POSTECH', 'program': '박사과정', 'research': '생명 AI', 'interest_tags': ['machine_learning'], 'contact_consent': True}},
    {'key': 'g2', 'email': 'hidden@postech.example', 'nickname': '숨은선배', 'role': 'graduate', 'lab_id': 'bio',
     'account': {'real_name': '숨은선배', 'school': 'POSTECH', 'interest_tags': ['machine_learning'], 'contact_consent': False}},
    {'key': 'g3', 'email': 'gone@postech.example', 'nickname': '없는랩', 'role': 'graduate', 'lab_id': 'no_such_lab', 'account': {}},
    {'key': 's1', 'email': 'stu@postech.example', 'nickname': '후기러', 'role': 'student',
     'account': {'real_name': '이학생', 'school': 'POSTECH', 'department': '컴퓨터공학과', 'interest_tags': ['robotics']}}],
    'reviews': [{'author': 's1', 'lab_id': 'bio', 'term': '2025 여름방학', 'duration': '8주', 'activity': '논문 읽기와 재현 실험', 'ratings': {'mentoring': 5, 'learning': 4, 'workload': 4, 'atmosphere': 5},
                 'good': '피드백이 빨랐어요.', 'improve': '', 'recommend_for': '', 'created': 1750000000}],
    'threads': [{'student': 's1', 'graduate': 'g1', 'subject': '질문', 'messages': [{'from': 's1', 'body': '안녕하세요 질문 있어요', 'created': 1758000000}, {'from': 'g1', 'body': '네 반가워요', 'created': 1758001000}]}]}
ACCOUNT = {'real_name': '홍길동', 'nickname': '길동', 'school': 'POSTECH', 'interest_tags': ['robotics'], 'interest_text': '', 'grade': '3학년', 'intro': '<b>안녕</b>'}
REVIEW = {'lab_id': 'bio', 'completed': True, 'term': '2026 여름방학', 'duration': '한 학기', 'activity': '데이터 정리와 실험 자동화를 맡았어요',
          'good': '선배들이 친절하게 알려줬어요', 'improve': '', 'recommend_for': '', 'ratings': {'mentoring': 4, 'learning': 5, 'workload': 3, 'atmosphere': 4}}


def setup_data(root):
    fixture(root)
    (root / 'concepts.json').write_text(json.dumps(CONCEPTS))
    (root / 'community_seed.json').write_text(json.dumps(SEED, ensure_ascii=False))


class CommunityUnitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        setup_data(self.root)
        self.store = Store(self.root / 'db.sqlite')
        self.community = Community(self.store, Catalog(self.root), self.root)

    def test_account_validation_requires_core_fields_and_known_tags(self):
        nickname, account = self.community.clean_account(ACCOUNT)
        self.assertEqual((nickname, account['grade'], account['interest_tags']), ('길동', '3학년', ['robotics']))
        for broken in ({**ACCOUNT, 'real_name': ''}, {**ACCOUNT, 'nickname': 'a b'}, {**ACCOUNT, 'school': ' '},
                       {**ACCOUNT, 'interest_tags': [], 'interest_text': ''}, {**ACCOUNT, 'interest_tags': ['made_up']},
                       {**ACCOUNT, 'grade': '10학년'}, {**ACCOUNT, 'intro': 'x' * 1501}, None):
            with self.assertRaises(ValueError):
                self.community.clean_account(broken)
        self.assertEqual(self.community.clean_account({**ACCOUNT, 'interest_tags': [], 'interest_text': '로봇 팔'})[1]['interest_text'], '로봇 팔')

    def test_grades_end_at_fourth_year_or_above_and_legacy_values_are_merged(self):
        for legacy in ('4학년', '5학년 이상', '4학년 이상'):
            self.assertEqual(self.community.clean_account({**ACCOUNT, 'grade': legacy})[1]['grade'], '4학년 이상')
        with self.store.db() as db:
            db.execute("UPDATE users SET account=? WHERE email='stu@postech.example'", (json.dumps({'real_name': '이학생', 'grade': '5학년 이상'}, ensure_ascii=False),))
        Community(self.store, Catalog(self.root), self.root)
        with self.store.db() as db:
            account = json.loads(db.execute("SELECT account FROM users WHERE email='stu@postech.example'").fetchone()[0])
        self.assertEqual(account, {'real_name': '이학생', 'grade': '4학년 이상'})

    def test_seed_is_idempotent_resolves_aliases_and_skips_unknown_labs(self):
        Community(self.store, Catalog(self.root), self.root)
        with self.store.db() as db:
            counts = [db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('users', 'reviews', 'threads', 'messages')]
            grad_lab = db.execute("SELECT lab_id FROM users WHERE email='grad@postech.example'").fetchone()[0]
            self.assertEqual(db.execute('SELECT COUNT(*) FROM users WHERE dummy=1').fetchone()[0], 3)
        self.assertEqual(counts, [3, 1, 1, 2])
        self.assertEqual(grad_lab, 'bio')  # 'duplicate' is a reviewed duplicate of bio

    def test_existing_database_is_migrated(self):
        path = self.root / 'old.sqlite'
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, password_hash TEXT NOT NULL, profile TEXT NOT NULL DEFAULT '{}')")
            db.execute("INSERT INTO users(email,salt,password_hash) VALUES ('old@example.com','00','x')")
        store = Store(path)
        with store.db() as db:
            row = db.execute('SELECT role, account, nickname FROM users').fetchone()
        self.assertEqual(tuple(row), ('student', '{}', None))


class CommunityHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        setup_data(root)
        catalog, store = Catalog(root), Store(root / 'app.sqlite')
        self.server = make_server('127.0.0.1', 0, catalog, store, community=Community(store, catalog, root))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'

    def client(self):
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

        def request(path, data=None):
            req = urllib.request.Request(self.url + path, data=json.dumps(data).encode() if data is not None else None,
                                         headers={'Content-Type': 'application/json', 'Origin': self.url})
            try:
                response = opener.open(req)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                return response.status, json.loads(response.read())
        request('/api/session')
        return request

    def test_guest_sees_reviews_and_graduates_without_email(self):
        guest = self.client()
        status, data = guest('/api/community?lab_id=duplicate')
        self.assertEqual(status, 200)
        self.assertEqual(data['lab_id'], 'bio')
        self.assertEqual(data['summary']['count'], 1)
        self.assertEqual(data['reviews'][0]['author'], {'nickname': '후기러', 'department': '컴퓨터공학과', 'grade': ''})
        self.assertNotIn('이학생', json.dumps(data, ensure_ascii=False))  # real names never appear on reviews
        self.assertEqual([(g['name'], g['email']) for g in data['graduates']], [('김선배', None)])  # no consent → hidden
        self.assertEqual(guest('/api/community?lab_id=nope')[0], 404)
        self.assertEqual(guest('/api/review', REVIEW)[1]['code'], 'login_required')
        self.assertEqual(guest('/api/inbox')[0], 401)
        self.assertEqual(len(guest('/api/reviews')[1]['reviews']), 1)
        self.assertEqual(len(guest('/api/concepts')[1]['concepts']), 2)

    def test_review_contact_reply_and_privacy(self):
        student = self.client()
        self.assertEqual(student('/api/register', {'email': 'new@example.com', 'password': 'valid-password', 'account': {**ACCOUNT, 'nickname': '후기러'}})[0], 400)  # nickname taken
        self.assertEqual(student('/api/register', {'email': 'new@example.com', 'password': 'valid-password', 'account': ACCOUNT})[0], 200)
        community = student('/api/community?lab_id=bio')[1]
        grad = community['graduates'][0]
        self.assertEqual(grad['email'], 'grad@postech.example')
        self.assertEqual(student('/api/review', {**REVIEW, 'completed': False})[0], 400)
        self.assertEqual(student('/api/review', {**REVIEW, 'ratings': {**REVIEW['ratings'], 'mentoring': 6}})[0], 400)
        status, saved = student('/api/review', REVIEW)
        self.assertEqual((status, saved['summary']['count'], saved['my_review']['term']), (200, 2, '2026 여름방학'))
        status, saved = student('/api/review', {**REVIEW, 'term': '2026 가을학기'})
        self.assertEqual((saved['summary']['count'], saved['my_review']['term']), (2, '2026 가을학기'))  # one review per lab, updated
        self.assertEqual(student('/api/contact', {'graduate_id': grad['id'], 'subject': '질문', 'body': '짧음'})[0], 400)
        status, sent = student('/api/contact', {'graduate_id': grad['id'], 'subject': '연구참여 질문', 'body': '안녕하세요, 연구참여 준비를 여쭤보고 싶어요.'})
        self.assertEqual(status, 200)
        self.assertEqual(student('/api/contact', {'graduate_id': 999, 'subject': '연구참여 질문', 'body': '안녕하세요, 질문이 있어요.'})[0], 404)

        graduate = self.client()
        self.assertEqual(graduate('/api/login', {'email': 'grad@postech.example', 'password': 'demo-password-1'})[0], 200)
        self.assertEqual(graduate('/api/session')[1]['unread'], 1)  # the seeded question was already answered
        inbox = graduate('/api/inbox')[1]
        mine = next(t for t in inbox['threads'] if t['id'] == sent['thread_id'])
        self.assertEqual(mine['other']['nickname'], '길동')
        status, thread = graduate(f"/api/thread?id={sent['thread_id']}")
        self.assertEqual(thread['other']['email'], 'new@example.com')
        self.assertEqual(thread['other']['intro'], '<b>안녕</b>')
        self.assertEqual(graduate('/api/review', REVIEW)[0], 400)  # graduates do not review
        self.assertEqual(graduate('/api/reply', {'thread_id': sent['thread_id'], 'body': '반가워요! 편하게 물어보세요.'})[0], 200)

        self.assertEqual(student('/api/session')[1]['unread'], 1)
        status, thread = student(f"/api/thread?id={sent['thread_id']}")
        self.assertEqual([m['mine'] for m in thread['messages']], [True, False])
        self.assertEqual(student('/api/session')[1]['unread'], 0)

        stranger = self.client()
        stranger('/api/register', {'email': 'x@example.com', 'password': 'valid-password', 'account': {**ACCOUNT, 'nickname': '구경꾼'}})
        self.assertEqual(stranger(f"/api/thread?id={sent['thread_id']}")[0], 404)
        self.assertEqual(stranger('/api/reply', {'thread_id': sent['thread_id'], 'body': '끼어들기'})[0], 404)
        self.assertEqual(student('/api/review/delete', {'lab_id': 'bio'})[1]['summary']['count'], 1)

    def test_incomplete_profile_cannot_review_or_contact_until_completed(self):
        user = self.client()
        token_store = Store(Path(self.tmp.name) / 'app.sqlite')
        # An account created before profiles existed has no nickname or account fields.
        session = token_store.session(None)
        token_store.authenticate(session, 'legacy@example.com', 'valid-password', register=True)
        user('/api/login', {'email': 'legacy@example.com', 'password': 'valid-password'})
        self.assertFalse(user('/api/session')[1]['user']['profile_complete'])
        status, error = user('/api/review', REVIEW)
        self.assertEqual((status, error['code']), (403, 'profile_required'))
        status, snapshot = user('/api/account', ACCOUNT)
        self.assertEqual(status, 200)
        self.assertTrue(snapshot['user']['profile_complete'])
        self.assertEqual(user('/api/review', REVIEW)[0], 200)


if __name__ == '__main__':
    unittest.main()
