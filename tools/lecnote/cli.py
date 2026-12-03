"""명령줄 진입점. `python3 tools/lecnote <명령>`으로 부른다."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

from .chat import ClaudeCliProvider
from .importer import import_folder
from .server import make_server
from .store import NoteError, Store

DEFAULT_DB = '.local/lecnote/notes.sqlite'
DEFAULT_CONFIG = {
    'course_title': '렉처노트',
    'tagline': '질문할 때마다 내용이 늘어나는 강의 노트입니다.',
    'model': 'sonnet',
    'project_prompt': '',
}


def load_config(db_path):
    """설정 파일은 DB 옆의 config.json. 없으면 기본값으로 만들어 둔다."""
    path = Path(db_path).parent / 'config.json'
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return {**DEFAULT_CONFIG, **json.loads(path.read_text(encoding='utf-8'))}


def read_body(source):
    return sys.stdin.read() if source == '-' else Path(source).read_text(encoding='utf-8')


def cli_group():
    return 'cli-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f')


def main(argv=None):
    parser = argparse.ArgumentParser(prog='lecnote', description='질문하면 자라는 렉처노트')
    parser.add_argument('--db', default=DEFAULT_DB, help=f'노트 DB 위치 (기본 {DEFAULT_DB})')
    sub = parser.add_subparsers(dest='command', required=True)

    serve = sub.add_parser('serve', help='브라우저로 볼 수 있게 서버를 켠다')
    serve.add_argument('--host', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8010)
    serve.add_argument('--project', default='.', help='챗봇이 읽어 볼 수 있는 저장소 폴더 (기본: 현재 폴더)')

    imp = sub.add_parser('import-html', help='예전 HTML 노트 폴더를 빈 DB로 옮긴다')
    imp.add_argument('folder')

    sub.add_parser('list', help='강의와 세부 주제 목록')

    show = sub.add_parser('show', help='세부 주제 하나의 본문 HTML을 출력한다')
    show.add_argument('lesson_id', type=int)

    lecture = sub.add_parser('add-lecture', help='새 강의를 만든다')
    lecture.add_argument('--slug', required=True)
    lecture.add_argument('--title', required=True)
    lecture.add_argument('--short-title')
    lecture.add_argument('--summary', default='')

    add = sub.add_parser('add-lesson', help='강의 끝에 세부 주제를 추가한다')
    add.add_argument('--lecture', required=True, help='강의 slug')
    add.add_argument('--title', required=True)
    add.add_argument('--body', required=True, help='본문 HTML 파일, 또는 - (표준 입력)')
    add.add_argument('--date')
    add.add_argument('--origin')

    update = sub.add_parser('update-lesson', help='세부 주제의 제목이나 본문을 바꾼다')
    update.add_argument('lesson_id', type=int)
    update.add_argument('--title')
    update.add_argument('--body', help='본문 HTML 파일, 또는 - (표준 입력)')

    delete = sub.add_parser('delete-lesson', help='세부 주제를 지운다 (undo로 되살릴 수 있음)')
    delete.add_argument('lesson_id', type=int)

    undo = sub.add_parser('undo', help='마지막 변경(또는 지정한 묶음)을 되돌린다')
    undo.add_argument('group', nargs='?')

    args = parser.parse_args(argv)
    store = Store(args.db)
    try:
        return run(args, store)
    except NoteError as exc:
        print(f'오류: {exc}', file=sys.stderr)
        return 1


def run(args, store):
    if args.command == 'serve':
        config = load_config(args.db)
        provider = ClaudeCliProvider(config, Path(args.project).resolve())
        server = make_server(store, provider, config, args.host, args.port)
        print(f'렉처노트: http://{args.host}:{args.port}  (끄려면 Ctrl+C)', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('\n서버를 껐습니다.')
    elif args.command == 'import-html':
        load_config(args.db)
        changes = import_folder(store, args.folder)
        lectures = sum(1 for change in changes if change['op'] == 'add_lecture')
        print(f'강의 {lectures}개, 세부 주제 {len(changes) - lectures}개를 가져왔습니다.')
    elif args.command == 'list':
        for lecture in store.toc():
            print(f"{lecture['number']}강 [{lecture['slug']}] {lecture['short_title']}")
            for number, lesson in enumerate(lecture['lessons'], 1):
                print(f"    {number}. {lesson['title']}  (id={lesson['id']}, {lesson['date']})")
    elif args.command == 'show':
        lesson = store.lesson(args.lesson_id)
        if not lesson:
            raise NoteError(f'없는 세부 주제: {args.lesson_id}')
        print(lesson['body_html'])
    else:
        edit = {
            'add-lecture': lambda: {'op': 'add_lecture', 'lecture_slug': args.slug, 'title': args.title,
                                    'short_title': args.short_title, 'summary': args.summary},
            'add-lesson': lambda: {'op': 'add_lesson', 'lecture_slug': args.lecture, 'title': args.title,
                                   'body_html': read_body(args.body), 'date': args.date, 'origin': args.origin},
            'update-lesson': lambda: {'op': 'update_lesson', 'lesson_id': args.lesson_id, 'title': args.title,
                                      'body_html': read_body(args.body) if args.body else None},
            'delete-lesson': lambda: {'op': 'delete_lesson', 'lesson_id': args.lesson_id},
        }.get(args.command)
        if edit:
            group = cli_group()
            change = store.apply_edits([edit()], group)[0]
            where = f" (id={change['lesson_id']})" if change['lesson_id'] else ''
            print(f"{change['op']}: [{change['lecture_slug']}] {change['title']}{where}  · 되돌리기: undo {group}")
        else:  # undo
            group = args.group or store.last_group()
            count = store.undo(group) if group else 0
            print(f'{count}건을 되돌렸습니다.' if count else '되돌릴 변경이 없습니다.')
    return 0
