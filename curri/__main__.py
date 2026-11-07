from contextlib import closing
import argparse
import sqlite3
from pathlib import Path
from .catalog import Catalog
from .community import Community
from .server import make_server
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
# The 4-department MVP DB (retired 2026-11-07). Its lab and course ids are not those of the campus data.
LEGACY_DB = ROOT / '.local/curri.sqlite'
DATASET = 'full'


def configuration(argv=None):
    parser = argparse.ArgumentParser(description='3분커리 로컬 프로토타입')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--db', type=Path, default=ROOT / '.local/curri-full.sqlite')
    parser.add_argument('--secure-cookie', action='store_true', help='HTTPS 프록시 환경에서 Secure 쿠키 사용')
    args = parser.parse_args(argv)
    if args.db.resolve() == LEGACY_DB.resolve():
        parser.error('기존 4개 학과 DB는 사용할 수 없습니다. 새 DB 경로를 지정하세요.')
    # Only DBs created for the campus data are reused; an unmarked DB is an older 4-department one.
    if args.db.exists():
        try:
            with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='catalog_dataset'").fetchone()
                mode = db.execute('SELECT name FROM catalog_dataset').fetchone() if exists else None
        except sqlite3.Error as exc:
            parser.error(f'DB 확인 실패: {exc}')
        if not mode or mode[0] != DATASET:
            parser.error('전체 데이터용 DB가 아닙니다. 새 DB 경로를 지정하세요.')
    return args


def main():
    args = configuration()
    try:
        catalog = Catalog(DATA)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    store = Store(args.db)
    with store.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS catalog_dataset (name TEXT PRIMARY KEY)')
        db.execute('INSERT OR IGNORE INTO catalog_dataset VALUES (?)', (DATASET,))
    server = make_server(args.host, args.port, catalog, store, args.secure_cookie, Community(store, catalog))
    print(f'3분커리: http://{args.host}:{server.server_port} · 연구실 {len(catalog.labs)}곳 · 과목 {len(catalog.courses)}개 (종료: Ctrl+C)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
