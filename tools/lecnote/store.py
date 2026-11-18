"""노트·채팅·수정 이력을 담는 SQLite 저장소. 모든 쓰기는 여기로만 지나간다."""
from contextlib import contextmanager
from datetime import date, datetime
import json
from pathlib import Path
import re
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS lectures(
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, short_title TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '', position INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS lessons(
  id INTEGER PRIMARY KEY, lecture_id INTEGER NOT NULL REFERENCES lectures(id), title TEXT NOT NULL,
  date TEXT NOT NULL, origin TEXT NOT NULL DEFAULT '', body_html TEXT NOT NULL, position INTEGER NOT NULL,
  updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS revisions(
  id INTEGER PRIMARY KEY, grp TEXT NOT NULL, kind TEXT NOT NULL, target_id INTEGER NOT NULL, action TEXT NOT NULL,
  before TEXT, after TEXT, created_at TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS revisions_grp ON revisions(grp);
CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY, session_id TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL REFERENCES chats(id), role TEXT NOT NULL, text TEXT NOT NULL,
  apply INTEGER NOT NULL DEFAULT 0, context TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

SLUG = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
LESSON_FIELDS = ('lecture_id', 'title', 'date', 'origin', 'body_html', 'position', 'updated_at')
LECTURE_FIELDS = ('slug', 'title', 'short_title', 'summary', 'position')


class NoteError(ValueError):
    """잘못된 편집 요청(없는 강의, 빈 제목 등). 메시지는 사용자에게 그대로 보여도 된다."""


def now():
    return datetime.now().isoformat(timespec='seconds')


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._tx() as db:
            db.executescript(SCHEMA)
            db.execute("INSERT OR IGNORE INTO meta VALUES('version', '0')")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    @contextmanager
    def _tx(self):
        """쓰기 트랜잭션. 중간에 실패하면 전부 취소된다."""
        with self._lock:
            db = self._connect()
            try:
                db.execute('BEGIN IMMEDIATE')
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise
            finally:
                db.close()

    def _read(self, sql, args=()):
        db = self._connect()
        try:
            return [dict(row) for row in db.execute(sql, args)]
        finally:
            db.close()

    # ---- 읽기 ----
    def version(self):
        return int(self._read("SELECT value FROM meta WHERE key='version'")[0]['value'])

    def toc(self):
        lectures = self._read('SELECT id, slug, title, short_title, summary FROM lectures ORDER BY position, id')
        lessons = self._read('SELECT id, lecture_id, title, date FROM lessons ORDER BY position, id')
        for number, lecture in enumerate(lectures, 1):
            lecture['number'] = number
            lecture['lessons'] = [{'id': row['id'], 'title': row['title'], 'date': row['date']}
                                  for row in lessons if row['lecture_id'] == lecture['id']]
        return lectures

    def lecture(self, slug):
        for lecture in self.toc():
            if lecture['slug'] == slug:
                lecture['lessons'] = self._read(
                    'SELECT id, title, date, origin, body_html, updated_at FROM lessons WHERE lecture_id=? '
                    'ORDER BY position, id', (lecture['id'],))
                # 보완·수정한 날짜를 쌓아서 보여 준다. 되돌린 수정과 가져오기 때의 주소 정리는 세지 않는다.
                edits = self._read(
                    "SELECT DISTINCT target_id, substr(created_at, 1, 10) AS day FROM revisions WHERE kind='lesson' "
                    "AND action='update' AND undone=0 AND grp!='import' ORDER BY day")
                for row in lecture['lessons']:
                    row['edited'] = [e['day'] for e in edits if e['target_id'] == row['id']]
                return lecture
        return None

    def lesson(self, lesson_id):
        rows = self._read('SELECT l.*, c.slug AS lecture_slug FROM lessons l JOIN lectures c ON c.id=l.lecture_id '
                          'WHERE l.id=?', (lesson_id,))
        return rows[0] if rows else None

    # ---- 노트 쓰기 ----
    def apply_edits(self, edits, grp):
        """편집 묶음을 한 번에 적용한다. 하나라도 잘못되면 아무것도 바뀌지 않는다.

        edits: [{'op': 'add_lecture'|'add_lesson'|'update_lesson'|'delete_lesson', ...}]
        돌려주는 값: 화면에 보여 줄 변경 목록.
        """
        changes = []
        with self._tx() as db:
            for edit in edits:
                op = edit.get('op')
                handler = {'add_lecture': self._add_lecture, 'add_lesson': self._add_lesson,
                           'update_lesson': self._update_lesson, 'delete_lesson': self._delete_lesson}.get(op)
                if not handler:
                    raise NoteError(f'알 수 없는 편집 종류: {op}')
                changes.append(handler(db, edit, grp))
            if changes:
                db.execute("UPDATE meta SET value=value+1 WHERE key='version'")
        return changes

    def _record(self, db, grp, kind, target_id, action, before, after):
        db.execute('INSERT INTO revisions(grp, kind, target_id, action, before, after, created_at) VALUES(?,?,?,?,?,?,?)',
                   (grp, kind, target_id, action, json.dumps(before, ensure_ascii=False) if before else None,
                    json.dumps(after, ensure_ascii=False) if after else None, now()))

    def _lecture_row(self, db, slug):
        row = db.execute('SELECT * FROM lectures WHERE slug=?', (slug or '',)).fetchone()
        if not row:
            raise NoteError(f'없는 강의: {slug}')
        return row

    def _lesson_row(self, db, lesson_id):
        row = db.execute('SELECT * FROM lessons WHERE id=?', (lesson_id,)).fetchone()
        if not row:
            raise NoteError(f'없는 세부 주제: {lesson_id}')
        return row

    def _add_lecture(self, db, edit, grp):
        slug, title = (edit.get('lecture_slug') or '').strip(), (edit.get('title') or '').strip()
        if not SLUG.match(slug):
            raise NoteError(f'강의 slug는 영문 소문자·숫자·하이픈만 씁니다: {slug!r}')
        if not title:
            raise NoteError('강의 제목이 비었습니다')
        if db.execute('SELECT 1 FROM lectures WHERE slug=?', (slug,)).fetchone():
            raise NoteError(f'이미 있는 강의: {slug}')
        position = db.execute('SELECT COALESCE(MAX(position), 0) + 1 FROM lectures').fetchone()[0]
        row = {'slug': slug, 'title': title, 'short_title': (edit.get('short_title') or title).strip(),
               'summary': (edit.get('summary') or '').strip(), 'position': position}
        cur = db.execute('INSERT INTO lectures(slug, title, short_title, summary, position) VALUES(?,?,?,?,?)',
                         tuple(row[f] for f in LECTURE_FIELDS))
        self._record(db, grp, 'lecture', cur.lastrowid, 'create', None, row)
        return {'op': 'add_lecture', 'lecture_slug': slug, 'lesson_id': None, 'title': row['short_title']}

    def _add_lesson(self, db, edit, grp):
        lecture = self._lecture_row(db, edit.get('lecture_slug'))
        title, body = (edit.get('title') or '').strip(), (edit.get('body_html') or '').strip()
        if not title or not body:
            raise NoteError('세부 주제의 제목과 본문이 모두 필요합니다')
        position = db.execute('SELECT COALESCE(MAX(position), 0) + 1 FROM lessons WHERE lecture_id=?',
                              (lecture['id'],)).fetchone()[0]
        row = {'lecture_id': lecture['id'], 'title': title, 'date': edit.get('date') or date.today().isoformat(),
               'origin': edit.get('origin') or '질문에서 나온 주제', 'body_html': body, 'position': position,
               'updated_at': now()}
        cur = db.execute('INSERT INTO lessons(lecture_id, title, date, origin, body_html, position, updated_at) '
                         'VALUES(?,?,?,?,?,?,?)', tuple(row[f] for f in LESSON_FIELDS))
        self._record(db, grp, 'lesson', cur.lastrowid, 'create', None, row)
        return {'op': 'add_lesson', 'lecture_slug': lecture['slug'], 'lesson_id': cur.lastrowid, 'title': title}

    def _update_lesson(self, db, edit, grp):
        old = self._lesson_row(db, edit.get('lesson_id'))
        before = {f: old[f] for f in LESSON_FIELDS}
        after = dict(before, updated_at=now())
        for field in ('title', 'body_html', 'date', 'origin'):
            value = (edit.get(field) or '').strip()
            if value:
                after[field] = value
        db.execute('UPDATE lessons SET title=?, date=?, origin=?, body_html=?, updated_at=? WHERE id=?',
                   (after['title'], after['date'], after['origin'], after['body_html'], after['updated_at'], old['id']))
        self._record(db, grp, 'lesson', old['id'], 'update', before, after)
        slug = db.execute('SELECT slug FROM lectures WHERE id=?', (old['lecture_id'],)).fetchone()[0]
        return {'op': 'update_lesson', 'lecture_slug': slug, 'lesson_id': old['id'], 'title': after['title']}

    def _delete_lesson(self, db, edit, grp):
        old = self._lesson_row(db, edit.get('lesson_id'))
        db.execute('DELETE FROM lessons WHERE id=?', (old['id'],))
        self._record(db, grp, 'lesson', old['id'], 'delete', {f: old[f] for f in LESSON_FIELDS}, None)
        slug = db.execute('SELECT slug FROM lectures WHERE id=?', (old['lecture_id'],)).fetchone()[0]
        return {'op': 'delete_lesson', 'lecture_slug': slug, 'lesson_id': old['id'], 'title': old['title']}

    # ---- 되돌리기 ----
    def last_group(self):
        rows = self._read('SELECT grp FROM revisions WHERE undone=0 ORDER BY id DESC LIMIT 1')
        return rows[0]['grp'] if rows else None

    def undo(self, grp):
        """한 묶음(채팅 답변 하나, CLI 명령 하나)의 변경을 거꾸로 되돌린다. 되돌린 건수를 돌려준다."""
        with self._tx() as db:
            rows = db.execute('SELECT * FROM revisions WHERE grp=? AND undone=0 ORDER BY id DESC', (grp,)).fetchall()
            for row in rows:
                before = json.loads(row['before']) if row['before'] else None
                table, fields = ('lessons', LESSON_FIELDS) if row['kind'] == 'lesson' else ('lectures', LECTURE_FIELDS)
                if row['action'] == 'create':
                    if table == 'lectures' and db.execute('SELECT 1 FROM lessons WHERE lecture_id=?',
                                                          (row['target_id'],)).fetchone():
                        raise NoteError('이 강의에 나중에 추가된 세부 주제가 있어 되돌릴 수 없습니다')
                    db.execute(f'DELETE FROM {table} WHERE id=?', (row['target_id'],))
                elif row['action'] == 'update':
                    sets = ', '.join(f'{f}=?' for f in fields)
                    db.execute(f'UPDATE {table} SET {sets} WHERE id=?', (*[before[f] for f in fields], row['target_id']))
                else:  # delete → 같은 id로 되살린다
                    cols = ', '.join(('id',) + fields)
                    marks = ', '.join('?' * (len(fields) + 1))
                    db.execute(f'INSERT INTO {table}({cols}) VALUES({marks})',
                               (row['target_id'], *[before[f] for f in fields]))
                db.execute('UPDATE revisions SET undone=1 WHERE id=?', (row['id'],))
            if rows:
                db.execute("UPDATE meta SET value=value+1 WHERE key='version'")
            return len(rows)

    # ---- 채팅 ----
    def new_chat(self):
        with self._tx() as db:
            return db.execute('INSERT INTO chats(created_at) VALUES(?)', (now(),)).lastrowid

    def chat(self, chat_id):
        rows = self._read('SELECT * FROM chats WHERE id=?', (chat_id,))
        return rows[0] if rows else None

    def set_session(self, chat_id, session_id):
        with self._tx() as db:
            db.execute('UPDATE chats SET session_id=? WHERE id=?', (session_id, chat_id))

    def add_message(self, chat_id, role, text, apply=False, context=None):
        with self._tx() as db:
            return db.execute('INSERT INTO messages(chat_id, role, text, apply, context, created_at) VALUES(?,?,?,?,?,?)',
                              (chat_id, role, text, int(bool(apply)),
                               json.dumps(context, ensure_ascii=False) if context else None, now())).lastrowid

    def messages(self, chat_id):
        return self._read('SELECT id, role, text, apply, created_at FROM messages WHERE chat_id=? ORDER BY id', (chat_id,))
