import argparse
from pathlib import Path
from .catalog import Catalog
from .community import Community
from .profile_catalog import ProfileCatalog
from .server import make_server
from .store import Store


def main():
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description='3분커리 로컬 프로토타입')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--data-dir', type=Path, default=root / 'data' / 'legacy' / 'mvp-4dept')
    parser.add_argument('--db', type=Path, default=root / '.local' / 'curri.sqlite')
    parser.add_argument('--secure-cookie', action='store_true', help='HTTPS 프록시 환경에서 Secure 쿠키 사용')
    parser.add_argument('--no-demo-data', action='store_true', help='더미 선배·후기·쪽지 시드를 넣지 않음(이미 넣은 데이터는 유지)')
    parser.add_argument('--engine', choices=['profile', 'rules'], default='profile', help='추천 엔진: 프로필 기반(기본) 또는 이전 규칙 기반')
    args = parser.parse_args()
    try:
        catalog = ProfileCatalog(args.data_dir) if args.engine == 'profile' else Catalog(args.data_dir)
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    store = Store(args.db)
    community = Community(store, catalog, args.data_dir, seed=not args.no_demo_data)
    server = make_server(args.host, args.port, catalog, store, args.secure_cookie, community)
    print(f'3분커리: http://{args.host}:{server.server_port} · 엔진 {args.engine} (종료: Ctrl+C)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
