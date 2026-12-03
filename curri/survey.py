"""In-app survey: question definitions, answer validation and storage, when to ask, and admin aggregates.

Answers are keyed by the same pseudonymous session hash as the usage events, so the admin console can read a person's
answers next to their screen time and choices. Email and name are never asked. Each section is answered page by page and
every page is saved as it is sent, so leaving halfway keeps what was answered. Everything is purged after a year.
"""
import json
import time

from .accounts import session_hash

SURVEY = 'beta1'
DAY = 86400
RETENTION = 365 * DAY
COOLDOWN = 3 * DAY          # after "나중에", the same section is not offered again for this long
FOLLOW_DELAY = DAY          # the longer sections wait this long after the quick one
NONE_OPT = '해당 없어요'

FEATURES = ['관심사 이해 확인·수정', '추천 결과 카드와 추천 근거 표시', '연구실 개요(AI 쉬운 요약)', '연구·논문 탭', '관련 과목 탭', '후기 탭',
            '내 가이드(AI 연구 주제·첫 단계)', '용어 위키(모르는 용어 설명)', '후보 저장·메모(나의 탐색)', '커피챗·쪽지', '게시판·Q&A',
            '공유']
DEPARTMENTS = ['수학과', '물리학과', '화학과', '생명과학과', '기계공학과', '산업경영공학과', '전자전기공학과', '컴퓨터공학과', '화학공학과',
               '신소재공학과', '융합대학원', '무은재학부(전공 미정)', '기타']

SAT = ['매우 불만족', '불만족', '보통', '만족', '매우 만족']
USEFUL = ['전혀 도움 안 돼요', '별로예요', '보통이에요', '유익했어요', '매우 유익했어요']
HELP = ['전혀 도움 안 됐어요', '별로 안 됐어요', '보통이에요', '도움이 됐어요', '큰 도움이 됐어요']
DELAY = ['전혀 안 느껴졌어요', '약간 느꼈어요', '보통이에요', '꽤 답답했어요', '너무 답답해서 그만둘 뻔했어요']
REUSE = ['안 쓸래요', '아마 안 쓸 것 같아요', '모르겠어요', '아마 쓸 것 같아요', '꼭 쓸래요']
TRUST = ['전혀 못 믿겠어요', '별로 못 믿겠어요', '보통이에요', '믿을 만했어요', '매우 믿어요']
NATURAL = ['매우 억지스러웠어요', '억지스러웠어요', '보통이에요', '자연스러웠어요', '매우 자연스러웠어요']
WILL = ['전혀 없어요', '아마 없어요', '모르겠어요', '아마 이용할 거예요', '꼭 이용할 거예요']


def q(qid, kind, text, **kw):
    return {'id': qid, 'type': kind, 'text': text, **kw}


def scale(qid, text, labels, **kw):
    return q(qid, 'scale', text, labels=labels, required=True, **kw)


def single(qid, text, options, **kw):
    return q(qid, 'single', text, options=options, required=kw.pop('required', True), **kw)


def multi(qid, text, options, max=2, **kw):
    return q(qid, 'multi', text, options=options, max=max, required=kw.pop('required', False), **kw)


def text(qid, text_, **kw):
    return q(qid, 'text', text_, required=False, **kw)


def gte(qid, n):
    return {'q': qid, 'gte': n}


def lte(qid, n):
    return {'q': qid, 'lte': n}


def among(qid, *values):
    return {'q': qid, 'in': list(values)}


SECTIONS = [
    {'id': 'quick', 'title': '방금 쓴 3분커리, 어땠나요?', 'minutes': 1, 'intro': '1분이면 끝나요. 답은 서비스를 고치는 데만 써요.', 'questions': [
        single('q1', '추천 결과에 원하던 연구실이 있었나요?',
               ['맨 위쪽에 있었어요', '있었지만 아래쪽이라 찾기 힘들었어요', '비슷한 곳만 있었어요', '없었어요', '특별히 찾던 곳은 없었어요']),
        text('q1_lab', '원하던 연구실이 어디였나요? (교수님·연구실 이름)', show_if=among('q1', '비슷한 곳만 있었어요', '없었어요')),
        multi('q1_why', '못 찾은 이유가 있다면 골라 주세요', ['내 관심사와 결과가 달랐어요', '관련 없는 곳이 많았어요', '결과가 너무 적었어요', '원하는 분야가 없는 것 같아요'],
              show_if=among('q1', '비슷한 곳만 있었어요', '없었어요')),
        scale('q2a', '연구실 정보(소개·연구 분야·논문)가 유익했나요?', USEFUL),
        scale('q2b', 'AI 연구 주제 추천(내 가이드)이 유익했나요?', USEFUL),
        scale('q4', 'AI 답변을 기다리는 시간이 어땠나요?', DELAY),
        multi('q4_where', '어디에서 특히 답답했나요?', ['검색 결과', '연구실 요약', 'AI 가이드 생성', '용어 설명', '추천 근거'], show_if=gte('q4', 4)),
        scale('q5', '앱 화면과 사용 방법에 만족하나요?', SAT),
        multi('q5_why', '아쉬운 점을 골라 주세요', ['글이 너무 많아요', '어디를 눌러야 할지 몰랐어요', '글자가 작아요', '버튼 위치가 불편해요', '화면 이동이 헷갈려요', '느려요', '기타'],
              max=3, show_if=lte('q5', 3)),
        scale('q7', '진로 탐색에 도움이 됐나요?', HELP),
        multi('q7_what', '어떤 점이 도움이 됐나요?', ['몰랐던 연구실을 알게 됐어요', '연구 분야가 이해됐어요', '들을 과목이 보였어요', '컨택 준비가 됐어요', '진로 방향이 구체화됐어요', '도움이 안 됐어요'],
              show_if=gte('q7', 3)),
        scale('q8', '앞으로도 3분커리를 다시 쓰고 싶나요?', REUSE),
        multi('q8_when', '언제 쓸 것 같나요?', ['연구실을 고를 때', '수강신청 전', '방학 계획을 세울 때', '진로가 고민될 때', '쓰지 않을 것 같아요'], show_if=gte('q8', 3)),
    ]},
    {'id': 'deep', 'title': '기능별 평가', 'minutes': 3, 'intro': '기능마다 어땠는지 묻는 질문이에요. 약 3분 걸려요.', 'questions': [
        single('q3', '앱에서 잘못된 정보가 있었나요?', ['못 봤어요', '있었어요', '잘 모르겠어요']),
        multi('q3_where', '어디에서 봤나요?', ['연구실 소개', '교수·구성원', '논문', '관련 과목', 'AI 가이드 설명', '용어 설명', '추천 근거 표시'], show_if=among('q3', '있었어요')),
        q('q3_lab', 'lab', '어느 연구실이었나요?', required=False, show_if=among('q3', '있었어요')),
        text('q3_text', '어떤 내용이 틀렸나요?', show_if=among('q3', '있었어요')),
        scale('trust', 'AI가 쓴 설명을 얼마나 믿을 수 있었나요?', TRUST),
        multi('trust_why', '믿기 어려웠던 이유가 있나요?', ['근거가 안 보여요', '틀린 내용이 있었어요', '너무 일반적이에요', '연구실과 안 맞아요'], show_if=lte('trust', 2)),
        scale('course', '연구와 이어진 관련 과목이 자연스러웠나요?', NATURAL),
        multi('course_why', '아쉬운 점을 골라 주세요', ['관련 없는 과목이 나왔어요', '이유 설명이 부족해요', '과목이 너무 적어요', '과목이 너무 많아요'], show_if=lte('course', 2)),
        single('interest_write', '처음에 관심사를 쓸 때 어땠나요?', ['쉬웠어요', '조금 막막했어요', '매우 막막했어요']),
        multi('interest_why', '무엇이 막막했나요?', ['무슨 말을 쓸지 몰라요', '예시가 부족해요', '분야 이름을 몰라요'], show_if=among('interest_write', '조금 막막했어요', '매우 막막했어요')),
        single('terms', '모르는 용어가 있었나요?', ['용어가 어려웠어요', '용어 위키로 해결했어요', '위키를 봤는데도 어려웠어요', '괜찮았어요']),
        multi('next', '이용한 뒤 무엇을 할 것 같나요?', ['연구실 홈페이지 방문', '교수님·대학원생께 메일', '관련 과목 수강 신청', '친구에게 공유', '아무것도 안 할 것 같아요']),
        single('login', '로그인 요구는 어땠나요?', ['괜찮았어요', '조금 번거로웠어요', '그만두고 싶었어요', '로그인 요구를 못 만났어요']),
        scale('q6', '무료로 연구실 대학원생과 커피챗할 수 있다면 이용할 의향이 있나요?', WILL),
        multi('q6_why', '이용하기 어려운 이유가 있나요?', ['부담스러워요', '뭘 물어볼지 몰라요', '시간 맞추기 어려워요', '이미 아는 사람이 있어요', '필요성을 못 느껴요', '개인정보가 걱정돼요'], show_if=lte('q6', 2)),
        multi('q6_how', '어떤 방식이 좋을까요?', ['온라인 20분', '오프라인', '텍스트 쪽지 Q&A', '여러 명이 함께'], show_if=gte('q6', 4)),
        multi('q9', '이용하며 불편했던 점을 골라 주세요', ['관심사를 쓰기 어려웠어요', '결과가 안 맞았어요', '글이 길어서 읽기 힘들었어요', '로딩이 느렸어요', '용어가 어려웠어요',
                                                   '과목 연결이 어색했어요', '로그인 요구가 번거로웠어요', '어디를 눌러야 할지 몰랐어요', '모바일 화면이 불편했어요', '오류·멈춤이 있었어요', '없었어요'],
              max=3, required=True, exclusive=['없었어요']),
        text('q9_text', '불편했던 점을 더 적어 주세요'),
        multi('q13', '연구실 정보와 가이드에서 가장 마음에 든 기능은?', FEATURES + ['써보지 않았어요'], max=2, required=True, exclusive=['써보지 않았어요']),
        multi('q10', '꼭 필요하지는 않다고 느낀 기능이 있나요?', FEATURES + ['없어요, 다 필요했어요'], max=3, required=True, exclusive=['없어요, 다 필요했어요']),
        multi('q11', '추가됐으면 하는 기능이 있나요?', ['포트폴리오 연계', '활동·이력 기록', '연구실 비교하기', '학년별 수강 로드맵', '모집·인턴(UROP) 정보', '선배 후기 더 보기',
                                               '대학원 진학 정보', '면담 일정 캘린더 연동', '알림', '기타'], max=3),
        text('q11_text', '추가됐으면 하는 기능을 적어 주세요', show_if={'q': 'q11', 'has': ['기타']}),
        q('nps', 'nps', '3분커리를 친구에게 추천할 의향은 얼마나 되나요?', required=True, labels=['전혀 아니에요', '꼭 추천할게요']),
        text('nps_why', '그렇게 답한 이유가 있나요?'),
        text('q12', '추가로 주고 싶은 의견이 있나요?'),
    ]},
    {'id': 'about', 'title': '응답자 정보', 'minutes': 1, 'intro': '결과를 학년·전공별로 나눠 보는 데만 써요. 이름은 묻지 않아요.', 'questions': [
        single('before', '3분커리를 쓰기 전 연구실 탐색은 어디까지 했나요?', ['이미 연구실을 정했어요', '몇 곳 후보가 있어요', '막연히 알아보는 중이에요', '전혀 몰라요']),
        single('grade', '학년을 알려 주세요', ['1학년', '2학년', '3학년', '4학년 이상', '대학원생', '기타']),
        single('major', '전공을 알려 주세요', DEPARTMENTS),
        single('found', '3분커리를 어떻게 알게 됐나요?', ['인스타그램', '친구·지인', '수업·교수님', '커뮤니티', '기타']),
    ]},
]
PAGES = {
    'quick': [('추천 결과', ['q1', 'q1_lab', 'q1_why']), ('정보와 AI 가이드', ['q2a', 'q2b']), ('속도와 화면', ['q4', 'q4_where', 'q5', 'q5_why']),
              ('도움과 재사용', ['q7', 'q7_what', 'q8', 'q8_when'])],
    'deep': [('정확성과 신뢰', ['q3', 'q3_where', 'q3_lab', 'q3_text', 'trust', 'trust_why', 'course', 'course_why']),
             ('사용 경험', ['interest_write', 'interest_why', 'terms', 'next', 'login']), ('커피챗', ['q6', 'q6_why', 'q6_how']),
             ('불편과 기능', ['q9', 'q9_text', 'q13', 'q10', 'q11', 'q11_text']), ('마무리', ['nps', 'nps_why', 'q12'])],
    'about': [('응답자 정보', ['before', 'grade', 'major', 'found'])],
}
for _s in SECTIONS:
    _s['pages'] = [{'title': t, 'ids': ids} for t, ids in PAGES[_s['id']]]
BY_ID = {s['id']: s for s in SECTIONS}
QUESTIONS = {x['id']: x for s in SECTIONS for x in s['questions']}


def visible(question, answers):
    cond = question.get('show_if')
    if not cond:
        return True
    value = answers.get(cond['q'])
    if value is None:
        return False
    if 'gte' in cond:
        return isinstance(value, int) and value >= cond['gte']
    if 'lte' in cond:
        return isinstance(value, int) and value <= cond['lte']
    if 'in' in cond:
        return value in cond['in']
    if 'has' in cond:
        return isinstance(value, list) and any(v in value for v in cond['has'])
    return False


def display(value):
    return ', '.join(map(str, value)) if isinstance(value, list) else str(value)


class Survey:
    def __init__(self, store, catalog, secret):
        self.store, self.catalog, self.secret = store, catalog, secret
        with store.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS survey_answers (
                session TEXT NOT NULL, survey TEXT NOT NULL, qid TEXT NOT NULL, value TEXT NOT NULL, member INTEGER NOT NULL DEFAULT 0, ts REAL NOT NULL,
                PRIMARY KEY (session, survey, qid));
            CREATE TABLE IF NOT EXISTS survey_state (
                session TEXT NOT NULL, survey TEXT NOT NULL, section TEXT NOT NULL, status TEXT NOT NULL, ts REAL NOT NULL,
                PRIMARY KEY (session, survey, section));
            ''')
            cut = time.time() - RETENTION
            for table in ('survey_answers', 'survey_state'):
                db.execute(f'DELETE FROM {table} WHERE ts<?', (cut,))
            db.execute('DROP TABLE IF EXISTS survey_contacts')  # the interview contact question was removed

    # ---- what to ask, and when ----
    def _states(self, db, sess):
        return {r['section']: (r['status'], r['ts']) for r in db.execute('SELECT section, status, ts FROM survey_state WHERE session=? AND survey=?', (sess, SURVEY))}

    def _labs(self, token):
        out = []
        try:
            for e in self.store.snapshot(token)['explorations'][:12]:
                card = self.catalog.card(e['lab_id'])
                out.append({'id': e['lab_id'], 'name': f"{', '.join(card['professors'])} 연구실"})
        except Exception:
            pass
        return out

    def _progress(self, status):
        return int(status.split(':')[1]) if status and status.startswith('page:') else 0

    def _payload(self, token, section, status=None):
        labs = None
        questions = []
        for x in section['questions']:
            x = {k: v for k, v in x.items()}
            if x['type'] == 'lab':
                labs = labs if labs is not None else self._labs(token)
                x['options'] = labs
            questions.append(x)
        ids = [x['id'] for x in section['questions']]
        with self.store.db() as db:
            rows = db.execute(f"SELECT qid, value FROM survey_answers WHERE session=? AND survey=? AND qid IN ({','.join('?' * len(ids))})",
                              (session_hash(token, self.secret), SURVEY, *ids)).fetchall()
        return {'survey': SURVEY, 'section': section['id'], 'title': section['title'], 'intro': section['intro'], 'minutes': section['minutes'],
                'questions': questions, 'pages': section['pages'], 'page': self._progress(status), 'saved': {r['qid']: json.loads(r['value']) for r in rows}}

    def next(self, token, trigger):
        sess, now = session_hash(token, self.secret), time.time()
        with self.store.db() as db:
            states = self._states(db, sess)
        for section in SECTIONS:
            status, ts = states.get(section['id'], (None, 0))
            if status == 'done':
                continue
            if section['id'] != 'quick':
                before = SECTIONS[[s['id'] for s in SECTIONS].index(section['id']) - 1]['id']
                prev = states.get(before)
                if not prev or prev[0] != 'done':
                    return {'done': False, 'section': None}
                if trigger == 'open' and now - prev[1] < FOLLOW_DELAY:
                    return {'done': False, 'section': None}
            elif trigger == 'open' and not (status or '').startswith('page:'):
                return {'done': False, 'section': None}
            if trigger in ('guide', 'save') and section['id'] != 'quick':
                return {'done': False, 'section': None}
            if status in ('dismissed',) or (status or '').startswith('page:'):
                if trigger not in ('manual', 'continue') and now - ts < COOLDOWN:
                    return {'done': False, 'section': None}
            return self._payload(token, section, status)
        return {'done': True, 'section': None}

    def dismiss(self, token, section):
        if section not in BY_ID:
            raise ValueError('설문 구간을 확인해 주세요.')
        sess = session_hash(token, self.secret)
        with self.store.db() as db:
            row = db.execute('SELECT status FROM survey_state WHERE session=? AND survey=? AND section=?', (sess, SURVEY, section)).fetchone()
            if row and (row['status'] == 'done' or row['status'].startswith('page:')):   # keep the progress, only restart the cooldown
                db.execute('UPDATE survey_state SET ts=? WHERE session=? AND survey=? AND section=?', (time.time(), sess, SURVEY, section))
            else:
                db.execute('INSERT OR REPLACE INTO survey_state(session,survey,section,status,ts) VALUES (?,?,?,?,?)', (sess, SURVEY, section, 'dismissed', time.time()))
        return {'ok': True}

    # ---- answers ----
    def _clean(self, question, value):
        kind, qid = question['type'], question['id']
        if value is None or value == '' or value == []:
            if question.get('required'):
                raise ValueError('빠뜨린 질문이 있어요.')
            return None
        if kind == 'scale':
            if type(value) is not int or not 1 <= value <= 5:
                raise ValueError('점수를 확인해 주세요.')
        elif kind == 'nps':
            if type(value) is not int or not 0 <= value <= 10:
                raise ValueError('점수를 확인해 주세요.')
        elif kind == 'single':
            if value not in question['options']:
                raise ValueError('선택지를 확인해 주세요.')
        elif kind == 'multi':
            if not isinstance(value, list) or len(set(value)) != len(value) or any(v not in question['options'] for v in value):
                raise ValueError('선택지를 확인해 주세요.')
            if len(value) > question['max']:
                raise ValueError(f"최대 {question['max']}개까지 고를 수 있어요.")
            if any(v in question.get('exclusive', []) for v in value) and len(value) > 1:
                raise ValueError(f"'{value[0]}'는 다른 선택지와 함께 고를 수 없어요.")
        elif kind == 'text':
            if not isinstance(value, str) or len(value.strip()) > 500:
                raise ValueError('답은 500자 이내로 적어 주세요.')
            value = value.strip()
        elif kind == 'lab':
            if not isinstance(value, str):
                raise ValueError('연구실을 확인해 주세요.')
            try:
                value = self.catalog.resolve(value)
            except Exception:
                raise ValueError('연구실을 확인해 주세요.')
        return value

    def submit(self, token, user_id, body):
        """Save one page (`page`: its index) or, without `page`, the whole section. The last page marks the section done."""
        section = BY_ID.get(body.get('section'))
        answers = body.get('answers')
        if not section or not isinstance(answers, dict):
            raise ValueError('설문 응답 형식을 확인해 주세요.')
        pages, page = section['pages'], body.get('page')
        if page is None:
            ids, final = {x['id'] for x in section['questions']}, True
        else:
            if type(page) is not int or not 0 <= page < len(pages):
                raise ValueError('설문 페이지를 확인해 주세요.')
            ids, final = set(pages[page]['ids']), page == len(pages) - 1
        clean = {}
        for question in section['questions']:
            if question['id'] not in ids or not visible(question, clean):
                continue
            value = self._clean(question, answers.get(question['id']))
            if value is not None:
                clean[question['id']] = value
        sess, now = session_hash(token, self.secret), time.time()
        with self.store.db() as db:
            row = db.execute('SELECT status FROM survey_state WHERE session=? AND survey=? AND section=?', (sess, SURVEY, section['id'])).fetchone()
            prev = row['status'] if row else None
            progress = len(pages) if prev == 'done' else self._progress(prev)
            if page is not None and page > progress:
                raise ValueError('앞 페이지부터 답해 주세요.')
            if db.execute('SELECT COUNT(*) FROM survey_answers WHERE session=? AND ts>?', (sess, now - 3600)).fetchone()[0] > 200:
                raise ValueError('잠시 후 다시 시도해 주세요.')
            db.execute(f"DELETE FROM survey_answers WHERE session=? AND survey=? AND qid IN ({','.join('?' * len(ids))})", (sess, SURVEY, *ids))
            for qid, value in clean.items():
                db.execute('INSERT INTO survey_answers(session,survey,qid,value,member,ts) VALUES (?,?,?,?,?,?)',
                           (sess, SURVEY, qid, json.dumps(value, ensure_ascii=False), int(bool(user_id)), now))
            status = 'done' if final or prev == 'done' else f'page:{max(progress, page + 1)}'
            db.execute('INSERT OR REPLACE INTO survey_state(session,survey,section,status,ts) VALUES (?,?,?,?,?)', (sess, SURVEY, section['id'], status, now))
        return {'ok': True, 'saved': len(clean), 'done': status == 'done'}

    # ---- admin ----
    def results(self, days=0):
        since = time.time() - days * DAY if days else 0
        with self.store.db() as db:
            rows = db.execute('SELECT session, qid, value, member, ts FROM survey_answers WHERE survey=? AND ts>=? ORDER BY ts', (SURVEY, since)).fetchall()
            done = {r['section']: r['n'] for r in db.execute("SELECT section, COUNT(*) n FROM survey_state WHERE survey=? AND status='done' AND ts>=? GROUP BY section", (SURVEY, since))}
            dismissed = {r['section']: r['n'] for r in db.execute("SELECT section, COUNT(*) n FROM survey_state WHERE survey=? AND status='dismissed' AND ts>=? GROUP BY section", (SURVEY, since))}
        by_q = {}
        for r in rows:
            by_q.setdefault(r['qid'], []).append((r['session'], json.loads(r['value']), r['ts']))
        out = []
        for section in SECTIONS:
            items = []
            for x in section['questions']:
                got = by_q.get(x['id'], [])
                item = {'id': x['id'], 'type': x['type'], 'text': x['text'], 'n': len(got)}
                if x['type'] in ('scale', 'nps'):
                    vals = [v for _, v, _ in got]
                    top = 5 if x['type'] == 'scale' else 10
                    low = 1 if x['type'] == 'scale' else 0
                    item['counts'] = [{'label': (x['labels'][i - 1] if x['type'] == 'scale' else str(i)), 'value': i, 'n': vals.count(i)} for i in range(low, top + 1)]
                    item['mean'] = round(sum(vals) / len(vals), 2) if vals else None
                    if x['type'] == 'nps' and vals:
                        item['nps'] = round(100 * (sum(v >= 9 for v in vals) - sum(v <= 6 for v in vals)) / len(vals))
                elif x['type'] in ('single', 'multi'):
                    counts = {o: 0 for o in x['options']}
                    for _, v, _ in got:
                        for o in (v if isinstance(v, list) else [v]):
                            counts[o] = counts.get(o, 0) + 1
                    item['counts'] = [{'label': k, 'n': n} for k, n in counts.items()]
                elif x['type'] in ('text', 'lab'):
                    item['answers'] = [{'session': s[:10], 'text': (self._lab(v) if x['type'] == 'lab' else v), 'ts': t} for s, v, t in got[-100:][::-1]]
                items.append(item)
            out.append({'id': section['id'], 'title': section['title'], 'done': done.get(section['id'], 0), 'dismissed': dismissed.get(section['id'], 0), 'questions': items})
        return {'survey': SURVEY, 'sections': out}

    def _lab(self, lab_id):
        try:
            return f"{', '.join(self.catalog.card(lab_id)['professors'])} 연구실"
        except Exception:
            return str(lab_id)

    def person(self, session_prefix):
        with self.store.db() as db:
            rows = db.execute('SELECT qid, value, ts FROM survey_answers WHERE survey=? AND session LIKE ? ORDER BY ts', (SURVEY, session_prefix + '%')).fetchall()
        order = list(QUESTIONS)
        out = []
        for r in sorted(rows, key=lambda r: order.index(r['qid']) if r['qid'] in order else 999):
            question = QUESTIONS.get(r['qid'])
            value = json.loads(r['value'])
            if question and question['type'] == 'lab':
                value = self._lab(value)
            out.append({'qid': r['qid'], 'question': question['text'] if question else r['qid'], 'value': display(value), 'ts': r['ts']})
        return out

    def export(self):
        with self.store.db() as db:
            rows = db.execute('SELECT session, qid, value, member, ts FROM survey_answers WHERE survey=? ORDER BY session, ts', (SURVEY,)).fetchall()
        people = {}
        for r in rows:
            p = people.setdefault(r['session'], {'session': r['session'][:10], 'member': bool(r['member']), 'ts': r['ts'], 'answers': {}})
            p['answers'][r['qid']] = json.loads(r['value'])
        return {'survey': SURVEY, 'questions': [{'id': x['id'], 'text': x['text']} for x in QUESTIONS.values() ], 'people': list(people.values())}
