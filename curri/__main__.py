from contextlib import closing
import argparse
import sqlite3
from pathlib import Path
from .catalog import Catalog
from .full_catalog import FullCatalog
from .community import Community
from .profile_catalog import ProfileCatalog
from .server import make_server
from .store import Store


def configuration(argv=None):
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description='3분커리 로컬 프로토타입')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--dataset', choices=['legacy', 'full'], default='full')
    parser.add_argument('--data-dir', type=Path)
    parser.add_argument('--db', type=Path)
    parser.add_argument('--secure-cookie', action='store_true', help='HTTPS 프록시 환경에서 Secure 쿠키 사용')
    parser.add_argument('--no-demo-data', action='store_true', help='더미 선배·후기·쪽지 시드를 넣지 않음(이미 넣은 데이터는 유지)')
    parser.add_argument('--engine', choices=['profile', 'rules'], default=None, help='추천 엔진: 프로필 기반(기본) 또는 이전 규칙 기반')
    args = parser.parse_args(argv)
    if args.dataset == 'full' and (args.engine is not None or args.data_dir is not None):
        parser.error('--dataset full은 --engine/--data-dir과 함께 사용할 수 없습니다.')
    args.data_dir = args.data_dir or (root / 'data' if args.dataset == 'full' else root / 'data/legacy/mvp-4dept')
    args.engine = args.engine or ('rules' if args.dataset == 'full' else 'profile')
    args.db = args.db or root / '.local' / ('curri-full.sqlite' if args.dataset == 'full' else 'curri.sqlite')
    if args.dataset == 'full' and args.db.resolve() == (root / '.local/curri.sqlite').resolve():
        parser.error('기존 사용자 DB는 전체 데이터 모드에서 사용할 수 없습니다.')
    if args.db.exists():
        try:
            with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='catalog_dataset'").fetchone()
                mode = db.execute('SELECT name FROM catalog_dataset').fetchone() if exists else None
            stored = mode[0] if mode else 'legacy'
            if stored != args.dataset:
                parser.error('다른 데이터셋의 DB입니다. 새 DB 경로를 지정하세요.')
        except sqlite3.Error as exc:
            parser.error(f'DB 확인 실패: {exc}')
    return args


def main():
    args = configuration()
    try:
        catalog = FullCatalog(args.data_dir) if args.dataset == 'full' else (ProfileCatalog(args.data_dir) if args.engine == 'profile' else Catalog(args.data_dir))
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    store = Store(args.db)
    with store.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS catalog_dataset (name TEXT PRIMARY KEY)')
        db.execute('INSERT OR IGNORE INTO catalog_dataset VALUES (?)', (args.dataset,))
    community = Community(store, catalog, args.data_dir, seed=not args.no_demo_data)
    server = make_server(args.host, args.port, catalog, store, args.secure_cookie, community)
    print(f'3분커리: http://{args.host}:{server.server_port} · 데이터 {args.dataset} · 엔진 {args.engine} (종료: Ctrl+C)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
