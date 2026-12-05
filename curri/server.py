"""Local JSON API; all exploration authorization is enforced server-side."""
from collections import defaultdict, deque
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import inspect
import json
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit, parse_qs
from . import errors
from .community import Community, NotFound
from .llm_jobs import QuotaExceeded, cache_key
from .feedback import query_key
from .events import CLIENT_EVENTS
from .rag import reasons as reason_jobs
from .intent_mirror import build_reading, course_names
from .meeting_links import MeetingLinkError
from .platform import Platform
from .privacy import consent_notice, policy
from .research_guide import PROMPT_VERSION, clean_term
from .store import LoginRequired, InvalidCredentials, ProfileRequired

STATIC = Path(__file__).parent / 'static'
# LLM calls per client (IP, or session when there is none) and hour; the whole service also has daily limits (llm_jobs.DAILY_LIMIT)
GUIDES_PER_HOUR, REWRITES_PER_HOUR, WIKIS_PER_HOUR = 10, 60, 40
PARSES_PER_HOUR, READING_WAIT = 60, 15.0  # new LLM readings of a text on the confirm step, and how long one waits
# Screens the single-page app can open directly from a shared link or a mail.
APP_PATHS = re.compile(r'^/(?:lab/[A-Za-z0-9:_. %-]{1,80}|results|saved|board|inbox|profile|privacy|reset|graduate|unsubscribe)?$')
ASSETS = {'/app.js': ('app.js', 'text/javascript; charset=utf-8'), '/theme.js': ('theme.js', 'text/javascript; charset=utf-8'), '/platform.js': ('platform.js', 'text/javascript; charset=utf-8'),
          '/styles.css': ('styles.css', 'text/css; charset=utf-8')}
# 새 탐색 흐름(테스트 모드): /journey 화면과 그 파일.
ASSETS['/survey.js'] = ('survey.js', 'text/javascript; charset=utf-8')
ASSETS.update({'/pullrefresh.js': ('pullrefresh.js', 'text/javascript; charset=utf-8'), '/journey': ('journey/index.html', 'text/html; charset=utf-8'), '/journey.js': ('journey/journey.js', 'text/javascript; charset=utf-8'),
               '/journey.css': ('journey/journey.css', 'text/css; charset=utf-8'), '/journey/cards.json': ('journey/cards.json', 'text/json; charset=utf-8')})
# Self-hosted Pretendard (OFL, see static/fonts/LICENSE.txt). The files never change, so browsers may keep them.
ASSETS.update({f'/fonts/Pretendard-{w}.subset.woff2': (f'fonts/Pretendard-{w}.subset.woff2', 'font/woff2')
               for w in ('Regular', 'SemiBold', 'Bold')})
# Tab icon (rules in docs/design-system, AppIcon). /favicon.svg is the address older pages and bookmarks ask for.
# logo.svg and logo-dark.svg are the 2026-11-17 logo, no longer shown on any screen.
ASSETS.update({'/brand/logo.svg': ('brand/logo.svg', 'image/svg+xml'), '/brand/logo-dark.svg': ('brand/logo-dark.svg', 'image/svg+xml'),
               '/favicon.svg': ('brand/favicon.svg', 'image/svg+xml'), '/brand/favicon.svg': ('brand/favicon.svg', 'image/svg+xml'),
               '/brand/favicon-32.png': ('brand/favicon-32.png', 'image/png'), '/brand/favicon-16.png': ('brand/favicon-16.png', 'image/png')})
# The logo's four letters, Noto Sans KR 700 (OFL, see static/fonts/LICENSE.txt).
ASSETS['/fonts/NotoSansKR-Bold.wordmark.woff2'] = ('fonts/NotoSansKR-Bold.wordmark.woff2', 'font/woff2')
# Home screen: the web app manifest and the PNG icons iOS and Android use (docs/design-system, AppIcon).
ASSETS.update({'/manifest.webmanifest': ('manifest.webmanifest', 'application/manifest+json'), '/install.js': ('install.js', 'text/javascript; charset=utf-8'),
               '/apple-touch-icon.png': ('brand/apple-touch-icon-180.png', 'image/png'), '/brand/apple-touch-icon-180.png': ('brand/apple-touch-icon-180.png', 'image/png'),
               '/brand/icon-180.png': ('brand/apple-touch-icon-180.png', 'image/png'), '/brand/icon-maskable-512.png': ('brand/icon-maskable-512.png', 'image/png'),
               **{f'/brand/icon-{n}.png': (f'brand/icon-{n}.png', 'image/png') for n in (192, 512)}})


def make_server(host, port, catalog, store, secure_cookie=False, community=None, engine=None, broker=None,
                research_papers=None, guide_variant_file=None, platform=None):
    attempts = defaultdict(deque)
    searches = defaultdict(deque)
    readings = defaultdict(deque)
    parses = defaultdict(deque)
    community = community or Community(store, catalog)
    P = platform or Platform(store, catalog, broker=broker)
    lock = threading.Lock()
    remote_aware = engine is not None and 'allow_remote' in inspect.signature(engine.search).parameters
    rewrite_aware = engine is not None and 'rewrite' in inspect.signature(engine.search).parameters
    guides, rewrites, wikis = defaultdict(deque), defaultdict(deque), defaultdict(deque)  # new AI guides and searches that may ask for an R7 rewrite, per client
    P.admin.engine = engine
    # Guests may open as many labs as the console's AI limit allows before the login wall (1 when the quota is off).
    store.guest_labs = lambda: P.quota.limits()['guest_labs'] if P.quota.limits()['enabled'] else 1

    def limited(bucket, key, count, seconds):
        with lock:
            recent = bucket[key]
            while recent and recent[0] < time.time() - seconds:
                recent.popleft()
            if len(recent) >= count:
                return True
            recent.append(time.time())
        return False

    def guide_variant():
        if not research_papers or not guide_variant_file:
            return 'A'
        try:
            variant = Path(guide_variant_file).read_text(encoding='utf-8').strip().upper()
        except FileNotFoundError:
            return 'A'
        return variant if variant in ('A', 'B') else 'A'

    def ai_view(job):
        if job is None:
            return {'status': 'unavailable'}
        if job['status'] == 'done':
            return {'status': 'done', **job['result']}
        return {'status': job['status'], 'job_id': job['id']}

    def ensure_job(kind, key, make_payload, gate=None):
        """The finished job for this key, or one queued now. Shared by every student of the lab, so each page is made once.
        gate: () -> None or a status ('login_required', 'limited'): this student's AI quota (analytics.Quota), asked only
        when a new job would be queued, so pages another student already caused cost nothing."""
        job = P.llm.get(key=key)
        if (job is None or job['status'] == 'failed') and P.llm.online():
            blocked = gate() if gate else None
            if blocked:
                return {'status': blocked}
            payload = make_payload()
            if payload is not None:
                try:
                    job = P.llm.submit(kind, key, payload)
                except QuotaExceeded:
                    pass
        return job

    def prefetch_terms(lab_id, terms, cap=12):
        """Queue wiki pages ahead of a click, behind everything a student is waiting for. A click bumps the job to the front."""
        if not P.llm.online():
            return
        for term in list(dict.fromkeys(terms))[:cap]:
            context = P.guide.terms.get(lab_id, term)
            if context is not None:
                ensure_job('wiki_pre', P.guide.wiki_key(lab_id, term), lambda: P.guide.wiki_payload(lab_id, term, context))

    def prefetch_wiki(lab_id, ai):
        """A finished guide: every word it links to gets its page written now, not when a student taps it."""
        if ai.get('status') == 'done':
            prefetch_terms(lab_id, P.guide.guide_terms(ai))

    def prewarm_lab(lab_id):
        """A student opened a lab: write what the page will ask for (brief, notes on the highlighted passages) before it asks."""
        ensure_job('summary', P.guide.summary_key(lab_id), lambda: P.guide.summary_payload(lab_id))
        ensure_job('evidence', P.guide.evidence_key(lab_id), lambda: P.guide.evidence_payload(lab_id))

    def attach_ai_guide(token, lab_id, selected, guide, client=''):
        """Method R: queue (or reuse) a Sonnet guide for this lab, interest and course selection."""
        arm = P.events.arm(token, 'guide')
        guide['arm'] = arm
        if arm != 'R' or not P.llm.enabled():
            return
        if not P.accounts.overseas_allowed(token):
            guide['ai'] = {'status': 'no_consent'}
            return
        snap = store.snapshot(token)
        account = (snap['user'] or {}).get('account', {})
        student = {k: account.get(k) for k in ('department', 'grade', 'goal')}
        interests = snap['profile'].get('interests', '')
        key = cache_key('guide', PROMPT_VERSION, lab_id, interests, sorted(selected), student)
        job = P.llm.get(key=key)
        if job is None or job['status'] == 'failed':
            if not P.llm.online():
                guide['ai'] = {'status': 'offline'}
                return
            session = store.get_session(token)
            blocked = P.quota.gate(token, session and session['user_id'], lab_id)
            if blocked:
                guide['ai'] = {'status': blocked}
                return
            if limited(guides, client or token, GUIDES_PER_HOUR, 3600):
                guide['ai'] = {'status': 'limited'}
                return
            try:
                job = P.llm.submit('guide', key, P.guide.payload(lab_id, interests, selected, student))
            except QuotaExceeded:
                guide['ai'] = {'status': 'limited'}
                return
        guide['ai'] = ai_view(job)
        prefetch_wiki(lab_id, guide['ai'])

    class Handler(BaseHTTPRequestHandler):
        server_version = 'Curri/0.2'

        def log_message(self, format, *args):
            pass

        def client_ip(self):
            # 서버는 127.0.0.1에서만 열려 있고 앞단 프록시(Caddy)가 X-Forwarded-For를 직접 채운다. 프록시를 거친 요청만 그 값을 믿는다.
            ip = self.client_address[0]
            forwarded = self.headers.get('X-Forwarded-For', '')
            if ip in ('127.0.0.1', '::1') and forwarded:
                return forwarded.split(',')[-1].strip() or ip
            return ip

        def worker_authorized(self):
            if broker is None or not broker.enabled():
                self.respond(404, {'error': '찾을 수 없는 페이지입니다.'})
                return False
            if not broker.check_token(self.headers.get('Authorization')):
                self.respond(401, {'error': '인증이 필요합니다.'})
                return False
            return True

        def llm_authorized(self):
            if not P.llm.enabled():
                self.respond(404, {'error': '찾을 수 없는 페이지입니다.'})
                return False
            if not P.llm.check_token(self.headers.get('Authorization')):
                self.respond(401, {'error': '인증이 필요합니다.'})
                return False
            return True

        def admin_authorized(self):
            """Only through the admin VM's SSH tunnel: loopback peer, no public-proxy header, valid bearer token."""
            tunnel = self.client_address[0] in ('127.0.0.1', '::1') and not self.headers.get('X-Forwarded-For')
            if not P.admin.enabled() or not tunnel:
                self.respond(404, {'error': '찾을 수 없는 페이지입니다.'})
                return False
            if not P.admin.authorized(self.headers.get('Authorization')):
                self.respond(401, {'error': '인증이 필요합니다.'})
                return False
            return True

        def session_token(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get('Cookie', ''))
                old = cookie['curri_session'].value if 'curri_session' in cookie else None
            except CookieError:
                old = None
            self.token = store.session(old)
            return self.token

        def member(self):
            session = store.get_session(self.token)
            return bool(session and session['user_id'])

        def user_id(self):
            session = store.get_session(getattr(self, 'token', None))
            return session['user_id'] if session else None

        def ai_gate(self, lab_id):
            return lambda: P.quota.gate(self.token, self.user_id(), lab_id)

        def event(self, name, props=None):
            try:
                P.events.record(self.token, name, props, self.member())
            except Exception as exc:  # metrics must never break a request
                print(f'event error: {type(exc).__name__}', flush=True)

        def respond(self, status, body, mime='application/json; charset=utf-8', cache='no-store'):
            content = json.dumps(body, ensure_ascii=False).encode() if mime.startswith('application/json') else body
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', cache)
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'same-origin')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            if hasattr(self, 'token') and cache == 'no-store':
                cookie = f'curri_session={self.token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000'
                if secure_cookie:
                    cookie += '; Secure'
                self.send_header('Set-Cookie', cookie)
            self.end_headers()
            self.wfile.write(content)
            try:  # traffic statistics (analytics.RequestStats); never breaks a response
                P.requests.record(urlsplit(self.path).path, status, (time.time() - getattr(self, 't0', time.time())) * 1000, len(content), self.client_ip())
            except Exception:
                pass

        def snapshot(self):
            data = store.snapshot(self.token)
            for row in data['explorations']:
                try:
                    row['lab'] = catalog.card(row['lab_id'])
                except KeyError:
                    row['lab'] = None
            data['unread'] = community.unread(self.token) if data['user'] else 0
            data['overseas'] = P.accounts.overseas_allowed(self.token)
            data['guest_labs'] = store.guest_labs()
            data['features'] = {'ai_guide': P.llm.enabled(), 'ai_online': P.llm.online(), 'mail': P.mailer.enabled}
            if data['user']:
                session = store.get_session(self.token)
                data['user']['consent'] = P.accounts.consent_state(session['user_id'])
            return data

        def fail(self, exc):
            if isinstance(exc, LoginRequired):
                return self.respond(401, {'error': str(exc), 'code': 'login_required'})
            if isinstance(exc, InvalidCredentials):
                return self.respond(401, {'error': str(exc), 'code': 'invalid_credentials'})
            if isinstance(exc, ProfileRequired):
                return self.respond(403, {'error': str(exc), 'code': 'profile_required'})
            if isinstance(exc, NotFound):
                return self.respond(404, {'error': str(exc)})
            if isinstance(exc, MeetingLinkError):
                return self.respond(502, {'error': str(exc), 'code': 'meeting_link_failed'})
            if isinstance(exc, KeyError):
                return self.respond(404, {'error': '탐색할 수 있는 연구실을 찾지 못했습니다.'})
            if isinstance(exc, (ValueError, UnicodeDecodeError)):
                return self.respond(400, {'error': str(exc) if not isinstance(exc, json.JSONDecodeError) else 'JSON 입력이 올바르지 않습니다.'})
            # No credentials, body contents or local paths in the public error.
            print(f'curri request error: {type(exc).__name__}', flush=True)
            errors.record(f'{self.command} {urlsplit(self.path).path}', exc)
            return self.respond(500, {'error': '요청을 처리하지 못했습니다. 입력을 유지한 채 다시 시도해 주세요.'})

        # ---- reads that need more than one call ----
        def summary(self, lab_id):
            lab_id = catalog.resolve(lab_id or '')
            job = ensure_job('summary', P.guide.summary_key(lab_id), lambda: P.guide.summary_payload(lab_id), self.ai_gate(lab_id))  # public abstracts only
            cited = P.guide.papers.cited(lab_id)  # picked in code, shown even without the LLM
            if job and job['status'] == 'done':
                prefetch_terms(lab_id, P.guide.register_summary_terms(lab_id, job['result']), 16)
                return {'status': 'done', 'summary': P.guide.with_venues(lab_id, job['result']), 'cited': cited}
            return {'status': job['status'] if job else ('offline' if P.llm.enabled() else 'unavailable'), 'cited': cited}

        def evidence_notes(self, lab_id, chunk=None):
            lab_id = catalog.resolve(lab_id or '')
            if chunk:  # the passage the student's search matched; looked up here by id, never taken from the client
                chunk = re.sub(r'[^A-Za-z0-9_-]', '', chunk)[:60]
                job = ensure_job('evidence', P.guide.chunk_key(lab_id, chunk), lambda: P.guide.chunk_payload(lab_id, chunk), self.ai_gate(lab_id))
            else:
                job = ensure_job('evidence', P.guide.evidence_key(lab_id), lambda: P.guide.evidence_payload(lab_id), self.ai_gate(lab_id))
            if job and job['status'] == 'done':
                return {'status': 'done', 'items': job['result']['items']}
            return {'status': job['status'] if job else ('offline' if P.llm.enabled() else 'unavailable')}

        def wiki(self, lab_id, term):
            lab_id = catalog.resolve(lab_id or '')
            term = clean_term(term)
            context = P.guide.terms.get(lab_id, term) if term else None
            if context is None:
                raise NotFound('열어 볼 수 없는 용어입니다.')
            key = P.guide.wiki_key(lab_id, term)
            job = P.llm.get(key=key)
            if (job is None or job['status'] == 'failed') and P.llm.online():
                blocked = self.ai_gate(lab_id)()
                if blocked:
                    return {'status': blocked, 'term': term}
                if limited(wikis, self.client_ip(), WIKIS_PER_HOUR, 3600):
                    return {'status': 'limited', 'term': term}
                try:  # public lab material and a term the model wrote itself: no personal data leaves the server
                    job = P.llm.submit('wiki', key, P.guide.wiki_payload(lab_id, term, context))
                except QuotaExceeded:
                    return {'status': 'limited', 'term': term}
            if job and job['status'] == 'queued' and job['kind'] == 'wiki_pre':
                P.llm.bump(key, 'wiki')  # a student is waiting for it now
            if job and job['status'] == 'done':
                # the chips at the bottom of this page are the next taps: write them while the student reads
                prefetch_terms(lab_id, [n['term'] for n in job['result'].get('next', [])], 4)
                return {'status': 'done', 'term': term, 'page': job['result']}
            return {'status': job['status'] if job else ('offline' if P.llm.enabled() else 'unavailable'), 'term': term}

        def guide_status(self, lab_id):
            lab_id = catalog.resolve(lab_id or '')
            existing = next((r for r in store.snapshot(self.token)['explorations'] if r['lab_id'] == lab_id), None)
            guide = existing and existing.get('guide')
            ai = (guide or {}).get('ai') or {}
            if ai.get('status') in ('queued', 'running') and ai.get('job_id'):
                job = P.llm.get(job_id=ai['job_id'])
                fresh = ai_view(job)
                if fresh['status'] != ai['status']:
                    guide['ai'] = fresh
                    prefetch_wiki(lab_id, fresh)
                    store.save_exploration(self.token, lab_id, existing['selected_ids'], guide, existing.get('note', ''), existing.get('saved', False))
                    if fresh['status'] in ('done', 'failed'):
                        self.event('guide_ready' if fresh['status'] == 'done' else 'guide_failed', {'arm': guide.get('arm', 'R')})
            return {'guide': guide}

        def guide_retry(self, body):
            """New AI proposal that avoids the previous topics for the reasons the student gave."""
            lab_id = catalog.resolve(body.get('lab_id') if isinstance(body.get('lab_id'), str) else '')
            reasons = body.get('reasons') or []
            comment = body.get('comment', '')
            if not isinstance(reasons, list) or not isinstance(comment, str) or len(comment) > 300:
                raise ValueError('다시 받을 이유를 확인해 주세요.')
            if limited(searches, 'retry:' + self.client_ip(), 6, 3600):
                raise ValueError('다시 받기는 한 시간에 6번까지 할 수 있어요.')
            existing = next((r for r in store.snapshot(self.token)['explorations'] if r['lab_id'] == lab_id), None)
            guide = existing and existing.get('guide')
            ai = (guide or {}).get('ai') or {}
            if ai.get('status') != 'done':
                raise ValueError('먼저 AI 가이드를 받아 주세요.')
            if not P.llm.online():
                raise ValueError('AI 가이드 작업자가 잠시 쉬고 있어요. 잠시 뒤 다시 시도해 주세요.')
            from .feedback import GUIDE_REASONS
            why = [GUIDE_REASONS[r] for r in reasons if r in GUIDE_REASONS]
            snap = store.snapshot(self.token)
            account = (snap['user'] or {}).get('account', {})
            student = {k: account.get(k) for k in ('department', 'grade', 'goal')}
            interests = snap['profile'].get('interests', '')
            payload = P.guide.payload(lab_id, interests, existing['selected_ids'], student)
            avoid = {'previous_topics': [t['title'] for t in ai.get('topics', [])], 'student_feedback': why, 'student_comment': comment.strip()}
            payload['prompt'] += ('\n\n이 학생은 아래 이전 제안이 맞지 않는다고 했습니다. 같은 주제를 반복하지 말고, 피드백을 반영해 다른 방향 2개를 제안하세요.\n'
                                  + json.dumps(avoid, ensure_ascii=False))
            key = cache_key('guide-retry', PROMPT_VERSION, lab_id, interests, sorted(existing['selected_ids']), student, avoid)
            try:
                job = P.llm.submit('guide', key, payload)
            except QuotaExceeded:
                raise ValueError('오늘은 AI 가이드 요청이 많아 다시 받기를 잠시 멈췄어요. 내일 다시 시도해 주세요.')
            guide['ai'] = ai_view(job)
            guide['ai_previous'] = ai.get('topics', [])
            store.save_exploration(self.token, lab_id, existing['selected_ids'], guide, existing.get('note', ''), existing.get('saved', False))
            self.event('guide_retry', {'n': len(why)})
            return {'guide': guide}

        def queue_reasons(self, found, options):
            """One job writes why each of the first cards fits (rag/reasons.py); the cards show it when it is done.
            Only the phrases the search read and the labs' own evidence are sent, and only with consent to processing abroad."""
            read = found.get('interpretation') or {}
            likes, dislikes = read.get('likes') or [], read.get('dislikes') or []
            labs = found['labs'][:reason_jobs.TOP]
            key = reason_jobs.key(likes, dislikes, [l['id'] for l in labs])
            job = P.llm.get(key=key)
            if job is None or job['status'] == 'failed':
                if not P.llm.online() or not options.get('allow_remote', P.accounts.overseas_allowed(self.token)) \
                        or limited(rewrites, 'reason:' + self.client_ip(), REWRITES_PER_HOUR, 3600):
                    return
                payload = reason_jobs.payload(likes, dislikes, labs)
                if payload is None:
                    return
                try:
                    job = P.llm.submit(reason_jobs.KIND, key, payload)
                except QuotaExceeded:
                    return
            found['reasons_key'] = key
            if job['status'] == 'done':
                found['ai_reasons'] = job['result']['reasons']

        def do_GET(self):
            self.t0 = time.time()
            url = urlsplit(self.path)
            path, query = url.path, {k: v[0] for k, v in parse_qs(url.query).items()}
            if path == '/api/worker/poll':
                if not self.worker_authorized():
                    return
                try:
                    wait = float(query.get('wait', '20'))
                except ValueError:
                    wait = 20.0
                return self.respond(200, {'job': broker.poll(wait)})
            if path == '/api/llm/poll':
                if not self.llm_authorized():
                    return
                try:
                    wait = float(query.get('wait', '25'))
                except ValueError:
                    wait = 25.0
                return self.respond(200, {'job': P.llm.poll(wait), 'backlog': P.llm.backlog()})
            if path.startswith('/api/admin/'):
                if not self.admin_authorized():
                    return
                try:
                    if path == '/api/admin/backup':
                        P.admin.audit(self.headers.get('X-Admin-User'), 'GET backup', {})
                        return self.respond(200, P.admin.backup_bytes(), 'application/octet-stream')
                    return self.respond(200, P.admin.handle('GET', path[len('/api/admin/'):], query, self.headers.get('X-Admin-User')))
                except Exception as exc:
                    return self.fail(exc)
            if path == '/api/engine':
                return self.respond(200, {'embedding': bool(broker and broker.available())})
            if path == '/api/reasons':
                # The one-sentence reasons for the first result cards (rag/reasons.py), once their job is done.
                key = re.sub(r'[^0-9a-f]', '', query.get('key', ''))[:32]
                job = P.llm.get(key=key) if len(key) == 32 else None
                if job and job['status'] == 'done':
                    return self.respond(200, {'status': 'done', 'reasons': job['result']['reasons']})
                return self.respond(200, {'status': job['status'] if job else 'unavailable'})
            if path == '/api/courses/names':
                return self.respond(200, {'names': course_names(catalog)})
            if path == '/api/session':
                self.session_token()
                return self.respond(200, self.snapshot())
            reads = {'/api/concepts': lambda: {'concepts': community.concepts},
                     '/api/community': lambda: community.lab_community(self.token, query.get('lab_id')),
                     '/api/reviews': lambda: community.board(self.token),
                     '/api/inbox': lambda: community.inbox(self.token),
                     '/api/thread': lambda: community.thread(self.token, int(query['id']) if query.get('id', '').isdigit() else None),
                     '/api/privacy': lambda: {'policy': policy(P.privacy_slots), 'consent': consent_notice()},
                     '/api/labs': lambda: {'labs': sorted(({'id': lid, 'professors': p['professors'], 'name': p.get('lab_name', ''),
                                                            'department': p.get('department', '')} for lid, p in catalog.profiles.items()),
                                                           key=lambda x: (x['department'], x['professors'][0] or ''))},
                     '/api/qna': lambda: P.qna.list(self.token, query.get('lab_id')),
                     '/api/summary': lambda: self.summary(query.get('lab_id')),
                     '/api/wiki': lambda: self.wiki(query.get('lab_id'), query.get('term')),
                     '/api/evidence': lambda: self.evidence_notes(query.get('lab_id'), query.get('chunk')),
                     '/api/guide/status': lambda: self.guide_status(query.get('lab_id')),
                     '/api/survey/next': lambda: P.survey.next(self.token, query.get('trigger', '')),
                     '/api/feedback/pending': lambda: {'meetings': P.feedback.pending_meetings(store.current_user(self.token)['id'])}}
            if path in reads:
                self.session_token()
                try:
                    return self.respond(200, reads[path]())
                except Exception as exc:
                    return self.fail(exc)
            if APP_PATHS.match(path) and (STATIC / 'index.html').exists():
                return self.respond(200, (STATIC / 'index.html').read_bytes(), 'text/html; charset=utf-8')
            if path in ASSETS:
                name, mime = ASSETS[path]
                f = STATIC / name
                if f.exists():
                    return self.respond(200, f.read_bytes(), mime,
                                        'public, max-age=31536000, immutable' if mime == 'font/woff2' else 'no-store')
            self.respond(404, {'error': '찾을 수 없는 페이지입니다.'})

        def do_POST(self):
            self.t0 = time.time()
            path = urlsplit(self.path).path
            internal = path in ('/api/worker/answer', '/api/llm/answer') or path.startswith('/api/admin/')
            origin = self.headers.get('Origin')
            if not internal and ((origin and urlsplit(origin).netloc != self.headers.get('Host')) or self.headers.get('Sec-Fetch-Site') == 'cross-site'):
                return self.respond(403, {'error': '같은 사이트에서 다시 요청해 주세요.'})
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                return self.respond(415, {'error': 'JSON 요청만 지원합니다.'})
            try:
                size = int(self.headers.get('Content-Length', '0'))
                # A worker answer carries every lab's chunk scores for up to 12 phrases (about 16 KB each)
                if not 0 < size <= (1048576 if path == '/api/worker/answer' else 262144 if internal else 65536):
                    return self.respond(413, {'error': '입력 크기를 확인해 주세요.'})
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError('입력 형식을 확인해 주세요.')
                if path == '/api/worker/answer':
                    if not self.worker_authorized():
                        return
                    accepted = broker.answer(body.get('job_id'), body.get('lab_ids'), body.get('sims'), body.get('best'), body.get('query'))
                    return self.respond(200, {'accepted': accepted})
                if path == '/api/llm/answer':
                    if not self.llm_authorized():
                        return
                    return self.respond(200, P.llm.answer(body))
                if path.startswith('/api/admin/'):
                    if not self.admin_authorized():
                        return
                    return self.respond(200, P.admin.handle('POST', path[len('/api/admin/'):], body, self.headers.get('X-Admin-User')))
                self.session_token()
                if path == '/api/search':
                    interests = body.get('interests')
                    goal = body.get('goal', 'explore')
                    if not isinstance(interests, str) or not 2 <= len(interests.strip()) <= 500 or goal not in ('explore', 'research', 'graduate'):
                        raise ValueError('관심이나 고민을 2~500자로 입력해 주세요.')
                    profile = store.snapshot(self.token)['profile']
                    store.set_profile(self.token, {**{k: v for k, v in profile.items() if k == 'no_overseas'}, 'interests': interests.strip(), 'goal': goal})
                    if engine is None:
                        labs = catalog.search(interests)
                        self.event('search', {'mode': 'dictionary', 'n': len(labs)})
                        return self.respond(200, {'labs': labs})
                    if limited(searches, self.client_ip(), 20, 60):
                        return self.respond(429, {'error': '검색 요청이 많습니다. 잠시 후 다시 시도해 주세요.'})
                    options = {'allow_remote': P.accounts.overseas_allowed(self.token)} if remote_aware else {}
                    if rewrite_aware:  # an R7 rewrite costs an LLM call for each new phrase
                        options['rewrite'] = not limited(rewrites, self.client_ip(), REWRITES_PER_HOUR, 3600)
                    started = time.time()
                    found = engine.search(interests.strip(), **options)
                    took = (time.time() - started) * 1000
                    found.pop('reasons', None)
                    read = found.get('interpretation') or {}
                    key = query_key(read.get('likes'), interests) if found.get('intent') == 'search' else None
                    rank_arm = P.events.arm(self.token, 'rank')
                    if key:
                        store.set_profile(self.token, {**store.snapshot(self.token)['profile'], 'query_key': key})
                        if rank_arm == 'feedback':
                            found['labs'], found['feedback_applied'] = P.feedback.rerank(key, found.get('labs', []))
                    self.event('search', {'mode': found.get('mode', ''), 'n': len(found.get('labs', [])), 'arm': rank_arm or ''})
                    if found.get('intent') == 'search' and not found.get('labs'):
                        self.event('zero_results')
                        P.events.zero_query(interests.strip())
                    if found.get('labs'):
                        done = P.llm.done_results([P.guide.oneliner_key(l['id']) for l in found['labs']])
                        found['labs'] = [{**l, **({'oneliner': done[k]['oneliner'], 'areas_ko': done[k]['areas']} if (k := P.guide.oneliner_key(l['id'])) in done else {})} for l in found['labs']]
                    try:
                        found['search_id'] = P.searches.record(self.token, self.user_id(), interests.strip(), found, took, key, rank_arm)
                    except Exception as exc:  # the log must never break a search
                        print(f'search log error: {type(exc).__name__}', flush=True)
                    if found.get('intent') == 'search' and found.get('labs') and P.llm.enabled():
                        self.queue_reasons(found, options)
                    if found.get('intent') == 'search':
                        read = found.get('interpretation') or {}
                        found['reading'] = build_reading(interests, read.get('likes', ()), read.get('dislikes', ()), catalog, found.pop('read_courses', ()), found.pop('read_unnamed', ()))
                    return self.respond(200, found)
                if path == '/api/reading':
                    # What a search would read from this text, without searching: the confirm step shows it before the
                    # student searches. With the LLM parser on (CURRI_LLM_PARSE=1) this is its parse, waited for up to
                    # READING_WAIT seconds and kept, so the search that follows reads the text the same way; a student
                    # who did not allow processing abroad, a client over its hourly limit or a worker that is off gets
                    # the rule parse. 'pending' says the model's answer was not ready: asking again may bring it.
                    interests = body.get('interests')
                    if not isinstance(interests, str) or len(interests) > 500:
                        raise ValueError('관심이나 고민을 2~500자로 입력해 주세요.')
                    if engine is None or limited(readings, self.client_ip(), 120, 60):
                        return self.respond(429, {'error': '잠시 후 다시 시도해 주세요.'})
                    text = interests.strip()
                    if getattr(engine, 'parser', None) and hasattr(engine, 'read'):
                        known = engine.read(text, True, False)  # a parse already made costs nothing
                        remote = not known.get('parser') and P.accounts.overseas_allowed(self.token) \
                            and not limited(parses, self.client_ip(), PARSES_PER_HOUR, 3600)
                        parsed = engine.read(text, remote, remote, READING_WAIT) if remote else known
                        pending = remote and not parsed.get('parser') and P.llm.online()
                    else:
                        from .curated_query_engine import classify_curated_query
                        parsed, pending = classify_curated_query(text), False
                    return self.respond(200, {'intent': parsed['intent'], 'message': parsed['message'], 'parser': parsed.get('parser') or 'rules', 'pending': bool(pending),
                                              'reading': build_reading(interests, parsed['likes'], parsed['dislikes'], catalog, parsed.get('courses', ()), parsed.get('unnamed', ()))})
                if path == '/api/prewarm':
                    # The student started typing: wake the embedding worker so the first search is less likely to wait.
                    started = False
                    if engine is not None and getattr(engine, 'launcher', None) and broker and not broker.available() \
                            and P.accounts.overseas_allowed(self.token) and not limited(searches, 'prewarm:' + self.client_ip(), 3, 600):
                        started = engine.launcher.ensure_started()
                    return self.respond(200, {'started': bool(started), 'embedding': bool(broker and broker.available())})
                if path in ('/api/register', '/api/login'):
                    email, password = body.get('email'), body.get('password')
                    if not isinstance(email, str) or not isinstance(password, str):
                        raise ValueError('이메일과 비밀번호를 입력해 주세요.')
                    if limited(attempts, self.client_ip(), 15, 300):
                        return self.respond(429, {'error': '로그인 시도가 많습니다. 잠시 후 다시 시도해 주세요.'})
                    register = path.endswith('register')
                    nickname, account = community.clean_account(body.get('account')) if register else (None, None)
                    consents = P.accounts.clean_consents(body) if register else None
                    self.token = store.authenticate(self.token, email, password, register=register, nickname=nickname, account=account)
                    if register:
                        P.accounts.record_consent(store.current_user(self.token)['id'], consents)
                        self.event('register')
                    else:
                        self.event('login')
                    return self.respond(200, self.snapshot())
                if path == '/api/logout':
                    self.token = store.logout(self.token)
                    return self.respond(200, self.snapshot())
                if path == '/api/account':
                    community.update_account(self.token, body)
                    return self.respond(200, self.snapshot())
                if path == '/api/password/forgot':
                    if limited(attempts, 'forgot:' + self.client_ip(), 5, 3600):
                        return self.respond(429, {'error': '요청이 많습니다. 잠시 후 다시 시도해 주세요.'})
                    return self.respond(200, P.accounts.forgot_password(body))
                if path == '/api/password/reset':
                    if limited(attempts, 'reset:' + self.client_ip(), 10, 3600):
                        return self.respond(429, {'error': '요청이 많습니다. 잠시 후 다시 시도해 주세요.'})
                    return self.respond(200, P.accounts.reset_password(body))
                if path == '/api/account/delete':
                    result = P.accounts.delete_account(self.token, body)
                    self.token = store.session(None)
                    return self.respond(200, {**result, 'session': self.snapshot()})
                if path == '/api/account/overseas':
                    P.accounts.set_overseas(self.token, body.get('allowed'))
                    return self.respond(200, self.snapshot())
                if path in ('/api/report', '/api/event', '/api/guide/feedback'):
                    if path == '/api/event':
                        if body.get('name') not in CLIENT_EVENTS | {'journey'}:
                            raise ValueError('기록할 수 없는 이벤트입니다.')
                        self.event(body['name'], body.get('props') if isinstance(body.get('props'), dict) else None)
                        return self.respond(200, {'ok': True})
                    if path == '/api/guide/feedback':
                        if not isinstance(body.get('helpful'), bool) or not isinstance(body.get('lab_id'), str):
                            raise ValueError('피드백을 확인해 주세요.')
                        topic = int(body.get('topic', 0)) if str(body.get('topic', 0)).isdigit() else 0
                        self.event('guide_feedback', {'helpful': body['helpful'], 'topic': topic, 'lab': catalog.resolve(body['lab_id'])[:40]})
                        session = store.get_session(self.token)
                        P.feedback.submit(self.token, session and session['user_id'], {'kind': 'guide', 'lab_id': body['lab_id'], 'helpful': body['helpful'],
                                                                                      'rank': topic, 'reasons': body.get('reasons', []), 'comment': body.get('comment', '')},
                                          P.events.arm(self.token, 'guide'))
                        return self.respond(200, {'ok': True})
                    return self.respond(200, P.events.report(store.current_user(self.token)['id'], body))
                if path == '/api/survey/submit':
                    session = store.get_session(self.token)
                    result = P.survey.submit(self.token, session and session['user_id'], body)
                    self.event('survey', {'section': str(body.get('section'))[:10], 'done': True})
                    return self.respond(200, result)
                if path == '/api/survey/dismiss':
                    self.event('survey', {'section': str(body.get('section'))[:10], 'done': False})
                    return self.respond(200, P.survey.dismiss(self.token, body.get('section')))
                if path == '/api/feedback':
                    session = store.get_session(self.token)
                    result = P.feedback.submit(self.token, session and session['user_id'], body, P.events.arm(self.token, 'rank'))
                    self.event('feedback', {'kind': str(body.get('kind'))[:10]})
                    return self.respond(200, result)
                if path == '/api/guide/retry':
                    return self.respond(200, self.guide_retry(body))
                platform_writes = {
                    '/api/email/send': P.accounts.send_verification, '/api/email/verify': P.accounts.verify_email,
                    '/api/account/notify': P.accounts.set_notify, '/api/graduate/apply': P.accounts.apply_graduate,
                    '/api/graduate/settings': P.accounts.update_graduate, '/api/block': P.accounts.block,
                    '/api/qna/ask': P.qna.ask, '/api/qna/answer': P.qna.answer, '/api/qna/delete': P.qna.delete}
                if path in platform_writes:
                    if path in ('/api/email/send',) and limited(attempts, 'mail:' + self.client_ip(), 10, 3600):
                        return self.respond(429, {'error': '요청이 많습니다. 잠시 후 다시 시도해 주세요.'})
                    result = platform_writes[path](self.token, body)
                    names = {'/api/qna/ask': 'qna_ask', '/api/qna/answer': 'qna_answer', '/api/graduate/apply': 'graduate_apply'}
                    if path in names:
                        self.event(names[path])
                    return self.respond(200, result)
                if path == '/api/coffeechat':
                    # One request from the lab page: the first message, optionally with proposed meeting times.
                    if body.get('share_consent') is not True:
                        raise ValueError('선배에게 이름·이메일·프로필이 전달되는 것에 동의해 주세요.')
                    started = community.contact(self.token, body)
                    meeting = body.get('meeting')
                    if isinstance(meeting, dict):
                        try:
                            community.request_meeting(self.token, {**meeting, 'thread_id': started['thread_id']})
                        except ValueError as exc:
                            return self.respond(200, {**started, 'meeting_error': str(exc)})
                    self.event('coffeechat', {'meeting': isinstance(meeting, dict)})
                    if isinstance(body.get('lab_id'), str):
                        P.feedback.signal(self.token, 'contact', catalog.resolve(body['lab_id']))
                    return self.respond(200, started)
                writes = {'/api/review': community.save_review, '/api/review/delete': community.delete_review,
                          '/api/contact': community.contact, '/api/reply': community.reply, '/api/meeting/request': community.request_meeting,
                          '/api/meeting/confirm': community.confirm_meeting, '/api/meeting/cancel': community.cancel_meeting}
                if path in writes:
                    if path == '/api/contact' and body.get('share_consent') is False:
                        raise ValueError('선배에게 이름·이메일·프로필이 전달되는 것에 동의해 주세요.')
                    result = writes[path](self.token, body)
                    names = {'/api/contact': 'contact', '/api/meeting/request': 'meeting_request', '/api/meeting/confirm': 'meeting_confirm'}
                    if path in names:
                        self.event(names[path])
                    return self.respond(200, result)
                if path not in ('/api/explore', '/api/guide', '/api/save'):
                    return self.respond(404, {'error': '찾을 수 없는 요청입니다.'})
                lab_id = body.get('lab_id')
                if not isinstance(lab_id, str):
                    raise ValueError('연구실을 선택해 주세요.')
                canonical = catalog.resolve(lab_id)
                if path == '/api/explore':
                    detail = P.guide.annotate(catalog.detail(canonical))
                    # The AI quota counts labs opened with new AI work; a lab past it still opens with what exists.
                    quota = P.quota.claim(self.token, self.user_id(), canonical) if P.llm.enabled() else 'ok'
                    if quota == 'ok':
                        prewarm_lab(canonical)
                    variant = guide_variant()
                    if variant == 'B':
                        detail = {**detail, 'research_papers': research_papers.recent(canonical)}
                    store.open_lab(self.token, canonical)
                    existing = next((r for r in store.snapshot(self.token)['explorations'] if r['lab_id'] == canonical), None)
                    if existing is None:
                        store.save_exploration(self.token, canonical, [], None, '', False)
                    else:
                        # A selection saved under an older course list may name courses no longer offered for this lab.
                        related = {c['id'] for c in detail['courses']}
                        kept = [x for x in existing.get('selected_ids', []) if x in related]
                        dropped = len(existing.get('selected_ids', [])) - len(kept)
                        if dropped:
                            store.save_exploration(self.token, canonical, kept, None, existing.get('note', ''), existing.get('saved', False))
                            existing = {**existing, 'selected_ids': kept, 'guide': None, 'stale_selection_dropped': dropped}
                    if existing and existing.get('guide') and existing['guide'].get('variant', 'A') != variant:
                        existing = {**existing, 'guide': None}
                    if research_papers:
                        store.count_guide_event(variant, 'explore')
                    rank = body.get('rank')
                    sid = body.get('sid')
                    self.event('explore', {'rank': rank if type(rank) is int else -1, 'from': str(body.get('from', ''))[:20], 'lab': canonical[:40],
                                           **({'sid': sid} if type(sid) is int else {}), **({'quota': quota} if quota != 'ok' else {})})
                    if body.get('from') == 'results':
                        P.feedback.signal(self.token, 'open', canonical, rank)
                    return self.respond(200, {'lab': detail, 'exploration': existing, 'guide_variant': variant,
                                              'ai_quota': {'status': quota, **P.quota.usage(self.token, self.user_id())}})
                selected = body.get('selected_ids', [])
                # Validate course IDs before allocating an anonymous exploration.
                if not isinstance(selected, list) or len(selected) > len(catalog.courses) or any(not isinstance(x, str) for x in selected):
                    raise ValueError('수강 과목 선택을 확인해 주세요.')
                related = {c['id'] for c in catalog.detail(canonical)['courses']}
                if any(x not in related for x in selected):
                    raise ValueError('제시된 연관 과목만 선택할 수 있습니다.')
                store.open_lab(self.token, canonical)
                existing = next((r for r in store.snapshot(self.token)['explorations'] if r['lab_id'] == canonical), {})
                if path == '/api/guide':
                    guide = catalog.guide(canonical, selected)
                    variant = guide_variant()
                    if variant == 'B':
                        guide['research'] = research_papers.guide(canonical, body.get('paper_ids', []))
                        if guide['research']['selected']:
                            guide['start_now'] = [
                                {'title': p['title'], 'difficulty': '논문 탐색',
                                 'basis': '선택한 논문의 연구 문제와 방법을 살펴보세요.',
                                 'steps': ['초록에서 연구 문제와 사용한 방법을 찾아봅니다.',
                                           '선택한 과목의 내용과 연결할 수 있는 부분이 있는지 확인합니다.',
                                           '논문 원문에서 결과와 한계를 확인합니다.'],
                                 'evidence': [{'topic': p['id'], 'label': p['title'],
                                               'text': p['abstract'] or p['title'], 'urls': [p['url']],
                                               'section': 'paper', 'role': 'paper'}], 'courses': []}
                                for p in guide['research']['selected']]
                            guide['insufficient_evidence'] = False
                    guide['variant'] = variant
                    attach_ai_guide(self.token, canonical, selected, guide, self.client_ip())
                    store.save_exploration(self.token, canonical, selected, guide, existing.get('note', ''), existing.get('saved', False))
                    if research_papers:
                        store.count_guide_event(variant, 'guide')
                    self.event('guide_request', {'arm': guide.get('arm') or '', 'ai': (guide.get('ai') or {}).get('status', '')})
                    if (guide.get('ai') or {}).get('status') == 'done':
                        self.event('guide_ready', {'arm': 'R', 'cached': True})
                    return self.respond(200, {'guide': guide})
                note, saved = body.get('note', ''), body.get('saved', False)
                if not isinstance(note, str) or len(note) > 2000 or not isinstance(saved, bool):
                    raise ValueError('메모는 2,000자 이내로 입력해 주세요.')
                guide = existing.get('guide') if set(existing.get('selected_ids', [])) == set(selected) else None
                store.save_exploration(self.token, canonical, selected, guide, note, saved)
                if saved and not existing.get('saved'):
                    sid = body.get('sid')
                    self.event('save', {'lab': canonical[:40], **({'sid': sid} if type(sid) is int else {})})
                    P.feedback.signal(self.token, 'save', canonical)
                return self.respond(200, {'ok': True})
            except Exception as exc:
                self.fail(exc)

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.platform = P
    return server
