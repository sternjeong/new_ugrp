"""렉처노트 화면과 API. 파이썬 기본 HTTP 서버만 쓴다. 혼자 쓰는 도구라 127.0.0.1에만 연다."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from urllib.parse import unquote, urlsplit

from .chat import build_prompt, build_system
from .sanitize import clean_html
from .store import NoteError

STATIC = Path(__file__).parent / 'static'
STATIC_TYPES = {'app.js': 'text/javascript; charset=utf-8', 'style.css': 'text/css; charset=utf-8'}
CHAT_OPS = {'add_lesson', 'update_lesson', 'add_lecture'}  # 챗봇은 지우기를 할 수 없다
MAX_BODY = 64 * 1024
MAX_QUESTION = 4000

SHELL = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>렉처노트</title>
<link rel="stylesheet" href="/static/style.css">
</head>
<body>
<div class="app" id="app">
  <aside class="side" id="side" aria-label="강의 목차"></aside>
  <main class="wrap" id="main"><p class="loading">불러오는 중…</p></main>
  <aside class="chat" id="chat" aria-label="질문하기">
    <div class="chat-head"><b>질문하기</b>
      <span><button type="button" id="chatNew" title="앞 대화를 잊고 새로 시작">새 대화</button>
      <button type="button" id="chatClose" aria-label="질문 창 닫기">닫기</button></span></div>
    <div class="chat-log" id="chatLog" aria-live="polite"></div>
    <form class="chat-form" id="chatForm">
      <div class="chat-where" id="chatWhere"></div>
      <textarea id="chatInput" rows="3" placeholder="읽다가 궁금한 점을 물어보세요" maxlength="4000" required></textarea>
      <div class="chat-row">
        <label class="apply"><input type="checkbox" id="chatApply"> 노트에 반영</label>
        <button type="submit" id="chatSend">보내기</button>
      </div>
    </form>
  </aside>
</div>
<button type="button" class="fab fab-side" id="openSide">목차</button>
<button type="button" class="fab fab-chat" id="openChat">질문하기</button>
<div class="scrim" id="scrim"></div>
<script src="/static/app.js"></script>
</body>
</html>
"""


class App:
    def __init__(self, store, provider, config):
        self.store, self.provider, self.config = store, provider, config
        self.busy = set()
        self.busy_lock = threading.Lock()

    def course(self):
        return {'title': self.config.get('course_title') or '렉처노트',
                'tagline': self.config.get('tagline') or '질문할 때마다 내용이 늘어나는 강의 노트입니다.'}

    def chat_events(self, body):
        """질문 하나를 처리하며 브라우저로 보낼 (이벤트 이름, 내용)을 차례로 낸다."""
        chat_id, question = body.get('chat_id'), str(body.get('question') or '').strip()
        apply, slug, lesson_id = bool(body.get('apply')), body.get('lecture_slug'), body.get('lesson_id')
        chat = self.store.chat(chat_id) if isinstance(chat_id, int) else None
        if not chat or not question or len(question) > MAX_QUESTION:
            yield 'error', {'message': '질문을 보낼 수 없습니다. 페이지를 새로 고친 뒤 다시 해 보세요.'}
            return
        with self.busy_lock:
            if chat_id in self.busy:
                yield 'error', {'message': '앞 질문에 답하는 중입니다. 끝난 뒤 다시 보내 주세요.'}
                return
            self.busy.add(chat_id)
        try:
            lecture = self.store.lecture(slug) if isinstance(slug, str) else None
            question_id = self.store.add_message(chat_id, 'user', question, apply,
                                                 {'lecture_slug': slug, 'lesson_id': lesson_id})
            prompt = build_prompt(question, apply, self.store.toc(), lecture, lesson_id)
            for kind, value in self.provider.ask(prompt, build_system(self.config), chat['session_id'], apply):
                if kind in ('delta', 'status'):
                    yield kind, {'text': value}
                elif kind == 'error':
                    self.store.add_message(chat_id, 'error', value)
                    yield 'error', {'message': value}
                elif kind == 'done':
                    if value.get('session_id'):
                        self.store.set_session(chat_id, value['session_id'])
                    group, changes, problem = f'chat-{question_id}', [], None
                    if apply and value['edits']:
                        try:
                            changes = self.store.apply_edits(self.checked(value['edits']), group)
                        except NoteError as exc:
                            problem = f'노트에 반영하지 못했습니다: {exc}'
                    self.store.add_message(chat_id, 'assistant', value['answer'], apply, {'changes': changes})
                    yield 'done', {'answer': value['answer'], 'changes': changes, 'group': group if changes else None,
                                   'problem': problem}
        finally:
            with self.busy_lock:
                self.busy.discard(chat_id)

    @staticmethod
    def checked(edits):
        safe = []
        for edit in edits:
            if not isinstance(edit, dict) or edit.get('op') not in CHAT_OPS:
                raise NoteError('허용되지 않은 편집입니다')
            edit = {key: edit.get(key) for key in ('op', 'lecture_slug', 'lesson_id', 'title', 'short_title', 'summary',
                                                    'body_html')}
            if edit['body_html']:
                edit['body_html'] = clean_html(str(edit['body_html']))
            edit['origin'] = '질문에서 나온 주제'
            safe.append(edit)
        return safe


class Handler(BaseHTTPRequestHandler):
    app = None
    server_version = 'lecnote'

    def log_message(self, fmt, *args):
        pass

    def send_json(self, value, status=200):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def send_bytes(self, data, content_type):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(data)

    def start_stream(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        self.send_header('Cache-Control', 'no-cache, no-transform')
        self.send_header('X-Accel-Buffering', 'no')
        self.end_headers()

    def send_event(self, name, value):
        self.wfile.write(f'event: {name}\ndata: {json.dumps(value, ensure_ascii=False)}\n\n'.encode())
        self.wfile.flush()

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        store = self.app.store
        if path == '/' or path.startswith('/l/'):
            self.send_bytes(SHELL.encode(), 'text/html; charset=utf-8')
        elif path.startswith('/static/') and path[8:] in STATIC_TYPES:
            self.send_bytes((STATIC / path[8:]).read_bytes(), STATIC_TYPES[path[8:]])
        elif path == '/api/toc':
            self.send_json({'course': self.app.course(), 'lectures': store.toc(), 'version': store.version()})
        elif path.startswith('/api/lecture/'):
            lecture = store.lecture(path[len('/api/lecture/'):])
            self.send_json(lecture or {'error': '없는 강의입니다'}, 200 if lecture else 404)
        elif path == '/api/events':
            self.watch_version()
        else:
            self.send_json({'error': '없는 주소입니다'}, 404)

    def watch_version(self):
        """노트가 바뀌면(채팅 반영이든 터미널 명령이든) 열려 있는 화면에 알린다."""
        self.start_stream()
        seen, quiet = None, 0
        try:
            while True:
                current = self.app.store.version()
                if current != seen:
                    seen, quiet = current, 0
                    self.send_event('version', {'version': current})
                elif quiet >= 15:
                    quiet = 0
                    self.wfile.write(b': keep-alive\n\n')
                    self.wfile.flush()
                time.sleep(1)
                quiet += 1
        except OSError:
            pass

    def do_POST(self):
        path = urlsplit(self.path).path
        # 다른 사이트의 페이지는 이 머리말을 붙여 보낼 수 없다(브라우저가 막는다). 몰래 보내는 요청을 걸러낸다.
        if self.headers.get('X-Lecnote') != '1':
            return self.send_json({'error': '허용되지 않은 요청입니다'}, 403)
        try:
            length = int(self.headers.get('Content-Length') or 0)
            if length > MAX_BODY:
                return self.send_json({'error': '요청이 너무 깁니다'}, 413)
            body = json.loads(self.rfile.read(length) or b'{}')
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self.send_json({'error': '요청 형식이 잘못되었습니다'}, 400)
        store = self.app.store
        if path == '/api/chat/new':
            self.send_json({'chat_id': store.new_chat()})
        elif path == '/api/undo':
            try:
                count = store.undo(str(body.get('group') or ''))
            except NoteError as exc:
                return self.send_json({'error': str(exc)}, 409)
            self.send_json({'undone': count})
        elif path == '/api/chat':
            self.start_stream()
            events = self.app.chat_events(body)
            try:
                for name, value in events:
                    self.send_event(name, value)
            except OSError:
                pass  # 브라우저가 창을 닫았다
            finally:
                events.close()
        else:
            self.send_json({'error': '없는 주소입니다'}, 404)


def make_server(store, provider, config, host='127.0.0.1', port=8010):
    handler = type('LecnoteHandler', (Handler,), {'app': App(store, provider, config)})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server
