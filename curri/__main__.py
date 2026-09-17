import argparse
from pathlib import Path
from .catalog import Catalog
from .profile_catalog import ProfileCatalog
from .server import make_server
from .store import Store


def main():
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description='3분커리 로컬 프로토타입')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--data-dir', type=Path, default=root / 'data')
    parser.add_argument('--db', type=Path, default=root / '.local' / 'curri.sqlite')
    parser.add_argument('--secure-cookie', action='store_true', help='HTTPS 프록시 환경에서 Secure 쿠키 사용')
    parser.add_argument('--engine', choices=['profile', 'rules'], default='profile', help='추천 엔진: 프로필 기반(기본) 또는 이전 규칙 기반')
    args = parser.parse_args()
    try:
        catalog = ProfileCatalog(args.data_dir) if args.engine == 'profile' else Catalog(args.data_dir)
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    server = make_server(args.host, args.port, catalog, Store(args.db), args.secure_cookie)
    print(f'3분커리: http://{args.host}:{server.server_port} · 엔진 {args.engine} (종료: Ctrl+C)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
