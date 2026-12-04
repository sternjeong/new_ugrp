"""Operating statistics for the admin console (docs/plans/2026-12-03-admin-and-llm-cost.md).

- RequestStats: every HTTP request counted per minute and route (count, status class, time, bytes) in memory and
  written to `api_minutes` once a minute; the client is a keyed hash of its IP, kept per day in `api_clients`.
- The search log: each search's text, what was read from it, the labs shown and how long it took (`search_log`),
  joined with the explore, save and feedback rows that name the same search for satisfaction per search.
- AI quotas: how many labs a guest or a member may open with AI content per day (`ai_usage`, `.local/ai_limits.json`).
- The console's aggregations: traffic, usage by screen and button, labs, retention, the login wall and LLM cost.

Nothing here stores an IP address, a session token, an email or a user id: sessions and clients are keyed hashes
(accounts.session_hash), and a search row says only whether a member made it. Search text is kept with the
pseudonymous session and purged after SEARCH_RETENTION like the events (privacy.py lists both).
"""
from collections import defaultdict, deque
import hashlib
import hmac
import json
from pathlib import Path
import threading
import time

from .accounts import session_hash

SEARCH_RETENTION = 365 * 86400
MINUTE_RETENTION = 90 * 86400
CLIENT_RETENTION = 90 * 86400
SLOW_MS = 1000
LIVE_WINDOW = 15 * 60
DEFAULT_LIMITS = {'enabled': True, 'guest_labs': 5, 'member_labs': 10}
# Prices per million tokens for the console's API estimate (Claude API list prices, 2026-10; claude-api skill
# table): the closed beta runs on a subscription, so these say what the open beta would pay through the API.
PRICES = {'sonnet': {'model': 'claude-sonnet-5-5', 'in': 2.0, 'cached': 0.20, 'out': 10.0},
          'haiku': {'model': 'claude-haiku-5-5', 'in': 0.10, 'cached': 0.01, 'out': 0.50},
          'opus': {'model': 'claude-opus-5-5', 'in': 4.0, 'cached': 0.40, 'out': 20.0}}
# The AI work one student causes by opening one lab and reading it through (summary, evidence notes, one-liner and
# guide per lab; wiki pages per tap). Shared jobs (all but the guide) are made once per lab for every student.
FLOW_KINDS = ('summary', 'evidence', 'oneliner', 'guide', 'wiki')
KST = 9 * 3600


def day_of(ts):
    return time.strftime('%Y-%m-%d', time.gmtime(ts + KST))


def route_of(path):
    """A short, bounded name for a request path: API paths as they are, the app's pages and assets grouped."""
    if path.startswith('/api/admin/'):
        return '/api/admin'
    if path.startswith('/api/'):
        return path[:40]
    if path.startswith(('/fonts/', '/brand/')) or path.endswith(('.js', '.css', '.png', '.svg', '.woff2', '.json', '.webmanifest')):
        return 'static'
    return 'page'


class RequestStats:
    """Per-minute request counters. record() is called for every response and only touches memory."""

    def __init__(self, store, secret):
        self.store, self.secret = store, secret
        self.lock = threading.Lock()
        self.buckets = defaultdict(lambda: [0, 0.0, 0.0, 0, 0])  # (minute, route, class) -> n, ms_sum, ms_max, slow, bytes
        self.clients = set()                                       # (day, client hash)
        self.live = deque(maxlen=20000)                            # (ts, route, status, ms) for the last minutes
        self.started = time.time()
        with store.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS api_minutes (
                minute INTEGER NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, n INTEGER NOT NULL, ms_sum REAL NOT NULL,
                ms_max REAL NOT NULL, slow INTEGER NOT NULL, bytes INTEGER NOT NULL, PRIMARY KEY(minute, route, status));
            CREATE TABLE IF NOT EXISTS api_clients (day TEXT NOT NULL, client TEXT NOT NULL, member INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(day, client));
            ''')
            db.execute('DELETE FROM api_minutes WHERE minute<?', (int((time.time() - MINUTE_RETENTION) // 60),))
            db.execute('DELETE FROM api_clients WHERE day<?', (day_of(time.time() - CLIENT_RETENTION),))

    def client(self, ip):
        return hmac.new(self.secret.encode(), ('ip:' + (ip or '')).encode(), hashlib.sha256).hexdigest()[:16]

    def record(self, path, status, ms, size, ip=None):
        now = time.time()
        route = route_of(path)
        with self.lock:
            b = self.buckets[(int(now // 60), route, status // 100)]
            b[0] += 1
            b[1] += ms
            b[2] = max(b[2], ms)
            b[3] += ms >= SLOW_MS
            b[4] += size
            if ip and route != 'static':
                self.clients.add((day_of(now), self.client(ip)))
            self.live.append((now, route, status, ms))

    def flush(self):
        with self.lock:
            buckets, self.buckets = self.buckets, defaultdict(lambda: [0, 0.0, 0.0, 0, 0])
            clients, self.clients = self.clients, set()
        if not buckets and not clients:
            return
        with self.store.db() as db:
            for (minute, route, klass), (n, ms_sum, ms_max, slow, size) in buckets.items():
                db.execute('INSERT INTO api_minutes(minute,route,status,n,ms_sum,ms_max,slow,bytes) VALUES (?,?,?,?,?,?,?,?) '
                           'ON CONFLICT(minute,route,status) DO UPDATE SET n=n+excluded.n, ms_sum=ms_sum+excluded.ms_sum, '
                           'ms_max=MAX(ms_max,excluded.ms_max), slow=slow+excluded.slow, bytes=bytes+excluded.bytes',
                           (minute, route, klass, n, ms_sum, ms_max, slow, size))
            db.executemany('INSERT OR IGNORE INTO api_clients(day,client) VALUES (?,?)', sorted(clients))

    def start(self, every=60):
        def loop():
            while True:
                time.sleep(every)
                try:
                    self.flush()
                except Exception as exc:  # statistics must never stop the service
                    print(f'request stats flush error: {type(exc).__name__}', flush=True)
        threading.Thread(target=loop, daemon=True, name='request-stats').start()

    def live_view(self, window=LIVE_WINDOW):
        """Per route over the last minutes, from memory: count, errors and p50/p95/max response time."""
        since = time.time() - window
        with self.lock:
            rows = [r for r in self.live if r[0] >= since]
        by = defaultdict(list)
        for _, route, status, ms in rows:
            by[route].append((ms, status))
        out = []
        for route, items in by.items():
            times = sorted(ms for ms, _ in items)
            pick = lambda q: round(times[min(len(times) - 1, int(q * len(times)))], 1)
            out.append({'route': route, 'n': len(items), 'errors': sum(s >= 500 for _, s in items), 'client_errors': sum(400 <= s < 500 for _, s in items),
                        'p50': pick(0.5), 'p95': pick(0.95), 'max': round(times[-1], 1)})
        return {'window_s': window, 'per_minute': round(len(rows) / (window / 60), 2), 'routes': sorted(out, key=lambda r: -r['n'])}


class Quota:
    """Labs a session may open with new AI work per day: guests up to guest_labs, members up to member_labs.

    A lab whose AI pages already exist (made for another student) costs nothing and is always shown; the quota only
    decides whether this student's visit may queue new LLM jobs. Kept per day (KST) in ai_usage."""

    def __init__(self, store, secret, path=None):
        self.store, self.secret = store, secret
        self.path = Path(path) if path else None
        self.memory = None  # the limits when there is no file to keep them in (tests, a server without .local)
        with store.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS ai_usage (day TEXT NOT NULL, who TEXT NOT NULL, lab_id TEXT NOT NULL, member INTEGER NOT NULL,
                ts REAL NOT NULL, PRIMARY KEY(day, who, lab_id));
            ''')
            db.execute('DELETE FROM ai_usage WHERE day<?', (day_of(time.time() - 60 * 86400),))

    def limits(self):
        if self.memory is not None:
            return dict(self.memory)
        if self.path and self.path.is_file():
            try:
                return {**DEFAULT_LIMITS, **json.loads(self.path.read_text())}
            except ValueError:
                pass
        return dict(DEFAULT_LIMITS)

    def set_limits(self, value):
        if not isinstance(value, dict):
            raise ValueError('한도 설정 형식을 확인해 주세요.')
        clean = {**self.limits()}
        if 'enabled' in value:
            if not isinstance(value['enabled'], bool):
                raise ValueError('enabled는 true/false여야 해요.')
            clean['enabled'] = value['enabled']
        for key in ('guest_labs', 'member_labs'):
            if key in value:
                if type(value[key]) is not int or not 0 <= value[key] <= 1000:
                    raise ValueError(f'{key}는 0~1000 사이 정수여야 해요.')
                clean[key] = value[key]
        if self.path:
            self.path.write_text(json.dumps(clean))
        else:
            self.memory = clean
        return clean

    def who(self, token, user_id):
        return f'u{user_id}' if user_id else 's' + session_hash(token, self.secret)

    def claim(self, token, user_id, lab_id):
        """'ok' when this lab may get new AI work today (and records it), else 'login_required' or 'limited'."""
        limits = self.limits()
        if not limits['enabled']:
            return 'ok'
        who, day = self.who(token, user_id), day_of(time.time())
        with self.store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM ai_usage WHERE day=? AND who=? AND lab_id=?', (day, who, lab_id)).fetchone():
                return 'ok'
            used = db.execute('SELECT COUNT(*) FROM ai_usage WHERE day=? AND who=?', (day, who)).fetchone()[0]
            if used >= (limits['member_labs'] if user_id else limits['guest_labs']):
                return 'limited' if user_id else 'login_required'
            db.execute('INSERT INTO ai_usage(day,who,lab_id,member,ts) VALUES (?,?,?,?,?)', (day, who, lab_id, int(bool(user_id)), time.time()))
        return 'ok'

    def gate(self, token, user_id, lab_id):
        """None when new AI work for this lab may be queued for this student, else the status to show instead."""
        status = self.claim(token, user_id, lab_id)
        return None if status == 'ok' else status

    def usage(self, token, user_id):
        limits = self.limits()
        with self.store.db() as db:
            used = db.execute('SELECT COUNT(*) FROM ai_usage WHERE day=? AND who=?', (day_of(time.time()), self.who(token, user_id))).fetchone()[0]
        return {'used': used, 'limit': limits['member_labs'] if user_id else limits['guest_labs'], 'enabled': limits['enabled']}


class SearchLog:
    def __init__(self, store, secret):
        self.store, self.secret = store, secret
        with store.db() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS search_log (
                id INTEGER PRIMARY KEY, ts REAL NOT NULL, session TEXT NOT NULL, member INTEGER NOT NULL DEFAULT 0, text TEXT NOT NULL, query_key TEXT,
                intent TEXT, parser TEXT, likes TEXT NOT NULL DEFAULT '[]', dislikes TEXT NOT NULL DEFAULT '[]',
                labs TEXT NOT NULL DEFAULT '[]', n INTEGER NOT NULL DEFAULT 0, ms INTEGER, mode TEXT, arm TEXT, excluded INTEGER);
            CREATE INDEX IF NOT EXISTS search_log_ts ON search_log(ts);
            ''')
            db.execute('DELETE FROM search_log WHERE ts<?', (time.time() - SEARCH_RETENTION,))

    def record(self, token, user_id, text, found, ms, query_key=None, arm=None):
        read = found.get('interpretation') or {}
        labs = [l['id'] for l in found.get('labs', [])][:10]
        with self.store.db() as db:
            return db.execute('INSERT INTO search_log(ts,session,member,text,query_key,intent,parser,likes,dislikes,labs,n,ms,mode,arm,excluded) '
                              'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                              (time.time(), session_hash(token, self.secret), int(bool(user_id)), text[:500], query_key, found.get('intent'),
                               found.get('parser') or 'rules', json.dumps(read.get('likes', []), ensure_ascii=False),
                               json.dumps(read.get('dislikes', []), ensure_ascii=False), json.dumps(labs), len(found.get('labs', [])),
                               int(ms), found.get('mode'), arm, found.get('excluded'))).lastrowid


class Analytics:
    """The console's read-only aggregations over events, search_log, api_minutes, feedback and llm_jobs."""

    def __init__(self, store, catalog, requests, searches, quota):
        self.store, self.catalog, self.requests, self.searches, self.quota = store, catalog, requests, searches, quota

    def _lab(self, lab_id):
        try:
            card = self.catalog.card(lab_id)
            return f"{', '.join(card['professors'])} · {card['department']}"
        except KeyError:
            return lab_id

    # ---- traffic and API calls ----
    def traffic(self, hours=48, days=30):
        self.requests.flush()
        now = time.time()
        since = int((now - hours * 3600) // 60)
        with self.store.db() as db:
            rows = db.execute('SELECT minute, route, status, n, ms_sum, ms_max, slow, bytes FROM api_minutes WHERE minute>=?', (since,)).fetchall()
            clients = db.execute('SELECT day, COUNT(*) n FROM api_clients WHERE day>=? GROUP BY day ORDER BY day', (day_of(now - days * 86400),)).fetchall()
        hourly, routes = {}, {}
        for r in rows:
            hour = time.strftime('%m-%d %H시', time.gmtime(r['minute'] * 60 + KST))
            hb = hourly.setdefault(hour, {'hour': hour, 'n': 0, 'errors': 0, 'client_errors': 0, 'ms_sum': 0.0, 'bytes': 0})
            hb['n'] += r['n']
            hb['errors'] += r['n'] if r['status'] == 5 else 0
            hb['client_errors'] += r['n'] if r['status'] == 4 else 0
            hb['ms_sum'] += r['ms_sum']
            hb['bytes'] += r['bytes']
            rb = routes.setdefault(r['route'], {'route': r['route'], 'n': 0, 'errors': 0, 'client_errors': 0, 'ms_sum': 0.0, 'ms_max': 0.0, 'slow': 0, 'bytes': 0})
            rb['n'] += r['n']
            rb['errors'] += r['n'] if r['status'] == 5 else 0
            rb['client_errors'] += r['n'] if r['status'] == 4 else 0
            rb['ms_sum'] += r['ms_sum']
            rb['ms_max'] = max(rb['ms_max'], r['ms_max'])
            rb['slow'] += r['slow']
            rb['bytes'] += r['bytes']
        for x in [*hourly.values(), *routes.values()]:
            x['ms_avg'] = round(x.pop('ms_sum') / x['n'], 1) if x['n'] else 0
        total = sum(x['n'] for x in routes.values())
        errors = sum(x['errors'] for x in routes.values())
        day_req = sum(r['n'] for r in rows if r['minute'] >= (now - 86400) // 60)
        return {'hours': hours, 'total': total, 'errors': errors, 'error_rate': round(errors / total, 4) if total else 0,
                'last_24h': day_req, 'bytes': sum(x['bytes'] for x in routes.values()),
                'hourly': sorted(hourly.values(), key=lambda x: x['hour']),
                'routes': sorted(routes.values(), key=lambda x: -x['n']),
                'clients_by_day': [dict(c) for c in clients], 'live': self.requests.live_view(),
                'uptime_s': round(now - self.requests.started)}

    # ---- people, screens, buttons and labs ----
    def usage(self, days=30):
        since = time.time() - days * 86400
        with self.store.db() as db:
            rows = db.execute('SELECT ts, session, member, name, props FROM events WHERE ts>=? ORDER BY ts', (since,)).fetchall()
            signups = db.execute('SELECT COUNT(*) FROM users WHERE created>=? AND dummy=0', (since,)).fetchone()[0]
        by_day, first_seen, days_of = {}, {}, defaultdict(set)
        screens, taps, labs = {}, {}, {}
        dwell_sessions = defaultdict(lambda: defaultdict(int))
        for r in rows:
            day = day_of(r['ts'])
            d = by_day.setdefault(day, {'day': day, 'sessions': set(), 'members': set(), 'searches': 0, 'explores': 0, 'saves': 0, 'active_s': 0})
            d['sessions'].add(r['session'])
            if r['member']:
                d['members'].add(r['session'])
            first_seen.setdefault(r['session'], day)
            days_of[r['session']].add(day)
            props = json.loads(r['props'])
            name = r['name']
            if name == 'search':
                d['searches'] += 1
            elif name == 'explore':
                d['explores'] += 1
                lab = labs.setdefault(props.get('lab', ''), {'opened': 0, 'saved': 0, 'contact': 0, 'sessions': set()})
                lab['opened'] += 1
                lab['sessions'].add(r['session'])
            elif name == 'save':
                d['saves'] += 1
                labs.setdefault(props.get('lab', ''), {'opened': 0, 'saved': 0, 'contact': 0, 'sessions': set()})['saved'] += 1
            elif name == 'dwell':
                sec = min(int(props.get('sec', 0) or 0), 3600)
                screen = str(props.get('screen', '')).split(':')[0] or 'home'
                s = screens.setdefault(screen, {'screen': screen, 'sec': 0, 'sessions': set()})
                s['sec'] += sec
                s['sessions'].add(r['session'])
                dwell_sessions[screen][r['session']] += sec
                d['active_s'] += sec
            elif name == 'tap':
                key = (str(props.get('a', '')), str(props.get('view', '')).split(':')[0])
                t = taps.setdefault(key, {'action': key[0], 'screen': key[1], 'n': 0, 'sessions': set()})
                t['n'] += 1
                t['sessions'].add(r['session'])
        daily = []
        for day in sorted(by_day):
            d = by_day[day]
            daily.append({'day': day, 'sessions': len(d['sessions']), 'members': len(d['members']), 'new': sum(1 for s in d['sessions'] if first_seen[s] == day),
                          'searches': d['searches'], 'explores': d['explores'], 'saves': d['saves'],
                          'active_min': round(d['active_s'] / 60, 1)})
        now_day = day_of(time.time())
        active = lambda n: len({s for s, ds in days_of.items() if any(x >= day_of(time.time() - (n - 1) * 86400) for x in ds)})
        # Returning: sessions seen on a later day than their first, among those first seen at least 1 / 7 days ago.
        def returned(after):
            base = [s for s, first in first_seen.items() if first <= day_of(time.time() - after * 86400)]
            back = [s for s in base if len(days_of[s]) > 1]
            return {'base': len(base), 'returned': len(back), 'rate': round(len(back) / len(base), 3) if base else None}
        median = lambda xs: sorted(xs)[len(xs) // 2] if xs else 0
        screen_rows = [{'screen': s['screen'], 'total_min': round(s['sec'] / 60, 1), 'sessions': len(s['sessions']),
                        'avg_s': round(s['sec'] / len(s['sessions'])) if s['sessions'] else 0,
                        'median_s': median(list(dwell_sessions[s['screen']].values()))} for s in screens.values()]
        lab_rows = [{'lab': lid, 'name': self._lab(lid), 'opened': v['opened'], 'people': len(v['sessions']), 'saved': v['saved']}
                    for lid, v in labs.items() if lid]
        return {'days': days, 'today': now_day, 'dau': active(1), 'wau': active(7), 'mau': active(30), 'signups': signups,
                'returning_1d': returned(1), 'returning_7d': returned(7), 'daily': daily,
                'screens': sorted(screen_rows, key=lambda x: -x['total_min']),
                'taps': sorted(({**{k: v for k, v in t.items() if k != 'sessions'}, 'people': len(t['sessions'])} for t in taps.values()), key=lambda x: -x['n'])[:60],
                'labs': sorted(lab_rows, key=lambda x: (-x['opened'], -x['saved']))[:50]}

    # ---- the search log ----
    def search_rows(self, days=7, q='', intent='', limit=300):
        since = time.time() - days * 86400
        sql, args = 'SELECT * FROM search_log WHERE ts>=?', [since]
        if q:
            sql += ' AND text LIKE ?'
            args.append(f'%{q[:60]}%')
        if intent:
            sql += ' AND intent=?'
            args.append(intent[:20])
        with self.store.db() as db:
            rows = db.execute(sql + ' ORDER BY id DESC LIMIT ?', (*args, min(int(limit), 2000))).fetchall()
            events = db.execute("SELECT name, props, session, ts FROM events WHERE ts>=? AND name IN ('explore','save','result_open')", (since,)).fetchall()
            ratings = db.execute("SELECT session, query_key, rating, helpful, kind, lab_id FROM feedback WHERE ts>=? AND kind IN ('search','result')", (since,)).fetchall()
        opened, saved = defaultdict(set), defaultdict(set)
        for e in events:
            props = json.loads(e['props'])
            sid = props.get('sid')
            if type(sid) is int:
                (opened if e['name'] in ('explore', 'result_open') else saved)[sid].add(props.get('lab', ''))
        rated = {}
        for f in ratings:
            x = rated.setdefault((f['session'], f['query_key']), {'rating': None, 'up': 0, 'down': 0})
            if f['kind'] == 'search' and f['rating']:
                x['rating'] = f['rating']
            elif f['helpful'] is not None:
                x['up' if f['helpful'] else 'down'] += 1
        out = []
        for r in rows:
            labs = json.loads(r['labs'])
            fb = rated.get((r['session'], r['query_key'])) or {}
            out.append({'id': r['id'], 'ts': r['ts'], 'session': r['session'][:10], 'member': bool(r['member']), 'text': r['text'],
                        'intent': r['intent'], 'parser': r['parser'], 'likes': json.loads(r['likes']), 'dislikes': json.loads(r['dislikes']),
                        'n': r['n'], 'ms': r['ms'], 'mode': r['mode'], 'arm': r['arm'], 'excluded': r['excluded'],
                        'top': [self._lab(l) for l in labs[:3]], 'labs': labs, 'opened': len(opened[r['id']]), 'saved': len(saved[r['id']]),
                        'opened_ranks': sorted(labs.index(l) + 1 for l in opened[r['id']] if l in labs),
                        'rating': fb.get('rating'), 'up': fb.get('up', 0), 'down': fb.get('down', 0)})
        searches = [x for x in out if x['intent'] == 'search']
        clicked = [x for x in searches if x['opened']]
        rated_rows = [x for x in out if x['rating']]
        ms = sorted(x['ms'] for x in out if x['ms'] is not None)
        return {'days': days, 'rows': out,
                'summary': {'n': len(out), 'searches': len(searches), 'zero': sum(1 for x in searches if not x['n']),
                            'refused': len(out) - len(searches), 'llm_parsed': sum(1 for x in out if x['parser'] == 'llm'),
                            'ctr': round(len(clicked) / len(searches), 3) if searches else None,
                            'mrr': round(sum(1 / min(x['opened_ranks']) for x in clicked if x['opened_ranks']) / len(searches), 3) if searches else None,
                            'satisfied': round(sum(1 for x in rated_rows if x['rating'] >= 4) / len(rated_rows), 3) if rated_rows else None,
                            'rated': len(rated_rows), 'p50_ms': ms[len(ms) // 2] if ms else None,
                            'p95_ms': ms[min(len(ms) - 1, int(len(ms) * 0.95))] if ms else None}}

    # ---- the login wall (AI quota) ----
    def login_wall(self, days=30):
        since = time.time() - days * 86400
        with self.store.db() as db:
            rows = db.execute("SELECT ts, session, name, props FROM events WHERE ts>=? AND name IN ('login_wall','register','login') ORDER BY ts", (since,)).fetchall()
            last = {r['session']: r['ts'] for r in db.execute('SELECT session, MAX(ts) ts FROM events WHERE ts>=? GROUP BY session', (since,))}
            usage = db.execute('SELECT member, COUNT(DISTINCT who) people, COUNT(*) labs FROM ai_usage WHERE day>=? GROUP BY member', (day_of(since),)).fetchall()
        walls = {}
        for r in rows:
            if r['name'] != 'login_wall':
                continue
            p = json.loads(r['props'])
            w = walls.setdefault(str(p.get('w') or r['session']), {'shown': None, 'session': r['session'], 'done': False, 'dismissed': False, 'from': p.get('from', '')})
            step = p.get('step')
            if step == 'shown' and w['shown'] is None:
                w['shown'] = r['ts']
            elif step == 'done':
                w['done'] = True
            elif step == 'dismiss':
                w['dismissed'] = True
        shown = [w for w in walls.values() if w['shown']]
        done = [w for w in shown if w['done']]
        # Left: no login and nothing more from that session within 30 minutes of the wall.
        left = [w for w in shown if not w['done'] and last.get(w['session'], 0) <= w['shown'] + 60]
        by_from = {}
        for w in shown:
            f = by_from.setdefault(w['from'] or '기타', {'from': w['from'] or '기타', 'shown': 0, 'done': 0, 'left': 0})
            f['shown'] += 1
            f['done'] += w['done']
            f['left'] += w in left
        return {'days': days, 'shown': len(shown), 'logged_in': len(done), 'dismissed': sum(1 for w in shown if w['dismissed'] and not w['done']),
                'left': len(left), 'conversion': round(len(done) / len(shown), 3) if shown else None,
                'leave_rate': round(len(left) / len(shown), 3) if shown else None, 'by_from': list(by_from.values()),
                'usage': [{'member': bool(u['member']), 'people': u['people'], 'labs': u['labs']} for u in usage],
                'limits': self.quota.limits()}

    # ---- LLM tokens and cost ----
    def llm_cost(self, days=30):
        since = time.time() - days * 86400
        with self.store.db() as db:
            jobs = db.execute("SELECT kind, status, created, seconds, cost, engine, tokens_in, tokens_cached, tokens_out, "
                              "json_extract(payload, '$.model') model FROM llm_jobs WHERE created>=?", (since,)).fetchall()
            events = {r['name']: r['n'] for r in db.execute("SELECT name, COUNT(*) n FROM events WHERE ts>=? AND name IN ('explore','wiki_view','summary_view','guide_request') GROUP BY name", (since,))}
            labs_total = len(self.catalog.profiles)
            coverage = {r['kind']: r['n'] for r in db.execute("SELECT kind, COUNT(*) n FROM llm_jobs WHERE status='done' AND kind IN ('summary','evidence','oneliner') GROUP BY kind")}
        kinds, daily = {}, {}
        for j in jobs:
            k = kinds.setdefault(j['kind'], {'kind': j['kind'], 'jobs': 0, 'done': 0, 'failed': 0, 'measured': 0, 'tokens_in': 0, 'tokens_cached': 0, 'tokens_out': 0,
                                             'cost': 0.0, 'priced': 0, 'seconds': 0.0, 'timed': 0, 'model': j['model'] or 'sonnet', 'engines': {}})
            k['jobs'] += 1
            k['done'] += j['status'] == 'done'
            k['failed'] += j['status'] == 'failed'
            if j['engine']:
                k['engines'][j['engine']] = k['engines'].get(j['engine'], 0) + 1
            if j['tokens_in'] is not None:
                k['measured'] += 1
                k['tokens_in'] += j['tokens_in'] or 0
                k['tokens_cached'] += j['tokens_cached'] or 0
                k['tokens_out'] += j['tokens_out'] or 0
            if j['cost'] is not None:
                k['priced'] += 1
                k['cost'] += j['cost']
            if j['seconds'] is not None:
                k['timed'] += 1
                k['seconds'] += j['seconds']
            day = day_of(j['created'])
            dd = daily.setdefault(day, {'day': day, 'jobs': 0, 'tokens': 0, 'cost': 0.0})
            dd['jobs'] += 1
            dd['tokens'] += (j['tokens_in'] or 0) + (j['tokens_cached'] or 0) + (j['tokens_out'] or 0)
            dd['cost'] += j['cost'] or 0.0
        rows = []
        for k in kinds.values():
            m = max(k['measured'], 1)
            price = PRICES.get(str(k['model']).split('-')[0] if k['model'] else 'sonnet', PRICES['sonnet'])
            avg = {'in': k['tokens_in'] / m, 'cached': k['tokens_cached'] / m, 'out': k['tokens_out'] / m}
            api = (avg['in'] * price['in'] + avg['cached'] * price['cached'] + avg['out'] * price['out']) / 1e6
            rows.append({**{x: v for x, v in k.items() if x not in ('tokens_in', 'tokens_cached', 'tokens_out', 'cost', 'seconds')},
                         'avg_in': round(avg['in']), 'avg_cached': round(avg['cached']), 'avg_out': round(avg['out']),
                         'avg_cost': round(k['cost'] / k['priced'], 5) if k['priced'] else None,
                         'avg_seconds': round(k['seconds'] / k['timed'], 1) if k['timed'] else None,
                         'api_model': price['model'], 'api_cost': round(api, 5), 'total_cost': round(k['cost'], 3),
                         'total_tokens': k['tokens_in'] + k['tokens_cached'] + k['tokens_out']})
        by = {r['kind']: r for r in rows}
        explores = events.get('explore', 0)
        wiki_per_explore = (events.get('wiki_view', 0) / explores) if explores else 0.0
        # One student opening one lab and reading it through: the lab's shared pages when they are new, their guide,
        # and the wiki pages they tap. Shared pages are paid once per lab, so their cost per visit falls with reuse.
        flow = []
        for kind in FLOW_KINDS:
            r = by.get(kind)
            if not r:
                continue
            times = wiki_per_explore if kind == 'wiki' else 1.0
            tokens = (r['avg_in'] + r['avg_cached'] + r['avg_out']) * times
            flow.append({'kind': kind, 'times': round(times, 2), 'tokens': round(tokens), 'api_cost': round(r['api_cost'] * times, 5),
                         'shared': kind != 'guide'})
        new_shared = sum(by.get(k, {}).get('jobs', 0) for k in ('summary', 'evidence'))
        return {'days': days, 'kinds': sorted(rows, key=lambda r: -r['total_tokens']), 'daily': sorted(daily.values(), key=lambda d: d['day']),
                'flow': flow, 'flow_tokens': sum(f['tokens'] for f in flow), 'flow_api_cost': round(sum(f['api_cost'] for f in flow), 4),
                # a lab another student already opened: its shared pages exist, only the guide is new
                'flow_api_cost_reused': round(sum(f['api_cost'] for f in flow if not f['shared']), 4),
                'explores': explores, 'wiki_per_explore': round(wiki_per_explore, 2), 'guide_requests': events.get('guide_request', 0),
                'shared_reuse': round(1 - new_shared / (2 * explores), 3) if explores else None,
                'coverage': {k: {'done': coverage.get(k, 0), 'labs': labs_total} for k in ('summary', 'evidence', 'oneliner')},
                'prices': PRICES}
