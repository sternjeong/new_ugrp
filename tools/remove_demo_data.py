"""운영 DB에서 더미 커뮤니티 데이터(dummy=1)를 한 번에 지운다. 실제 회원·후기는 건드리지 않는다.
    python3 tools/remove_demo_data.py [DB 경로, 기본 ~/app/.local/curri.sqlite]   (실행 전에 서버를 멈추고 백업할 것)
"""
import sqlite3
import sys
from pathlib import Path

db = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / 'app' / '.local' / 'curri.sqlite'
c = sqlite3.connect(db)
c.execute('PRAGMA foreign_keys=OFF')
threads = [r[0] for r in c.execute('SELECT id FROM threads WHERE dummy=1')]
for t in threads:
    c.execute('DELETE FROM meetings WHERE thread_id=?', (t,))
    c.execute('DELETE FROM messages WHERE thread_id=?', (t,))
c.execute('DELETE FROM threads WHERE dummy=1')
c.execute('DELETE FROM reviews WHERE dummy=1')
ids = [r[0] for r in c.execute('SELECT id FROM users WHERE dummy=1')]
for table in ('sessions', 'consents'):
    try:
        c.executemany(f'DELETE FROM {table} WHERE user_id=?', [(i,) for i in ids])
    except sqlite3.OperationalError:
        pass
c.execute('DELETE FROM users WHERE dummy=1')
c.commit()
print('지운 더미 대화', len(threads), '· 더미 계정', len(ids))
