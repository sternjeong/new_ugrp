#!/bin/bash
# 시험 서버에서 확인한 변경(후기 탭 더미 선배·후기·커피챗, 홈 정리, 문구, 머리글 로고 C)을 운영(~/app)에 반영한다.
# 하는 일: 운영 DB 백업 → 파일 복사 → 운영 서버 재시작(더미 시드 켬, 더미 계정은 로그인 불가).
# 더미 행은 모두 dummy=1이라 한 번에 지울 수 있다. 운영 DB에서 지우려면:  python3 tools/remove_demo_data.py
set -e
SRC="$HOME/3min_curri"; APP="$HOME/app"
mkdir -p "$APP/.local/backups"
BACKUP="$APP/.local/backups/curri-before-demo-$(date +%Y%m%d-%H%M%S).sqlite"
cp "$APP/.local/curri.sqlite" "$BACKUP" && echo "DB 백업: $BACKUP"
for f in curri/community.py curri/static/app.js curri/static/index.html curri/static/manifest.webmanifest curri/static/platform.js curri/static/styles.css curri/static/survey.js; do
  cp "$SRC/$f" "$APP/$f"
done
cp "$SRC/data/sunwoo/community_seed.json" "$APP/data/sunwoo/community_seed.json"
cp "$SRC/tools/build_community_seed.py" "$APP/tools/build_community_seed.py"
PID=$(ss -ltnp | grep ':8200' | grep -o 'pid=[0-9]*' | cut -d= -f2 || true)
if [ -n "$PID" ]; then kill "$PID"; sleep 2; fi
cd "$APP"
# 더미 계정의 비밀번호를 아무도 모르는 값으로 만든다(공개 주소라서 공개된 데모 비밀번호를 쓰지 않는다). 더미 선배에게는 실제 신청이 되지 않는다.
export CURRI_DEMO_PASSWORD="$(python3 -c 'import secrets;print(secrets.token_urlsafe(24))')"
(setsid nohup python3 -m curri --host 127.0.0.1 --port 8200 --secure-cookie > .local/server.log 2>&1 &)
sleep 6
tail -1 .local/server.log | cut -c1-120
python3 - <<'PY'
import sqlite3
c = sqlite3.connect('file:/home/ubuntu/app/.local/curri.sqlite?mode=ro', uri=True)
print('더미 선배·학생', c.execute("select role,count(*) from users where dummy=1 group by role").fetchall(),
      '| 더미 후기', c.execute("select count(*) from reviews where dummy=1").fetchone()[0],
      '| 실제 회원', c.execute("select count(*) from users where dummy=0").fetchone()[0])
PY
