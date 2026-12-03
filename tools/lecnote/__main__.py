"""`python3 tools/lecnote ...`로 실행한다. 폴더 이름(lecnote)을 패키지로 불러오기 위해 상위 폴더를 경로에 넣는다."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lecnote.cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main())
