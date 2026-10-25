import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import build_repo_map as m  # noqa: E402


class FakeRepo:
    def __init__(self, files):
        self.files = {k: v.encode() if isinstance(v, str) else v for k, v in files.items()}
        self.paths = sorted(self.files)

    def read(self, path):
        return self.files.get(path)

    def text(self, path):
        raw = self.read(path)
        return raw.decode() if raw is not None else None


SOURCE = b'{"a": 1}\n'
FRESH = {
    'docs/README.md': '- [계획](plans/2026-10-25-x.md)\n- [결과](team/result.pdf)\n',
    'docs/plans/2026-10-25-x.md': '# x\n',
    'docs/team/README.md': '| [결과](result.pdf) |\n',
    'docs/team/result.pdf': b'%PDF',
    'docs/team/src/result.html': '<html></html>',
    'data/README.md': f'## 1. 파일 목록\n\n| `final.jsonl` | `{hashlib.sha256(SOURCE).hexdigest()[:16]}` |\n\n## 2. 공통\n',
    'data/final.jsonl': SOURCE,
    'docs/DEVELOPMENT.md': '```bash\npython3 tools/run_me.py\n```\n',
    'tools/run_me.py': "if __name__ == '__main__':\n    pass\n",
    'tools/helper.py': 'def f():\n    pass\n',
    'docs/STATUS.md': '- 기준일: 2026-10-25\n\n| 단위·HTTP 테스트 `x` | 1건 통과 | 2026-10-25 |\n',
    'docs/DEVLOG.md': '## YYYY-MM-DD · 양식\n<!-- 새 항목은 이 줄 아래 -->\n\n## 2026-10-25 · 일\n',
    'tests/test_x.py': 'class T:\n    def test_a(self):\n        pass\n',
}


class FreshnessTest(unittest.TestCase):
    def problems(self, **changes):
        files = {**FRESH, **changes}
        return m.freshness_problems(FakeRepo({k: v for k, v in files.items() if v is not None}))

    def test_fresh_repo_has_no_problems(self):
        self.assertEqual(self.problems(), [])

    def test_plan_missing_from_document_map(self):
        self.assertIn('계획 문서가 목록에 없음', ' '.join(self.problems(**{'docs/README.md': '- [결과](team/result.pdf)\n'})))

    def test_team_pdf_missing_from_lists(self):
        out = ' '.join(self.problems(**{'docs/team/README.md': '목록 없음\n'}))
        self.assertIn('팀 공유 문서가 목록에 없음: docs/team/result.pdf → docs/team/README.md', out)

    def test_team_source_without_pdf(self):
        out = self.problems(**{'docs/team/src/new.html': '<html></html>'})
        self.assertTrue(any('PDF가 없음' in p for p in out))

    def test_source_changed_without_new_hash(self):
        self.assertIn('원본 해시가 다름', ' '.join(self.problems(**{'data/final.jsonl': b'{"a": 2}\n'})))

    def test_runnable_tool_without_run_command(self):
        out = self.problems(**{'docs/DEVELOPMENT.md': '없음\n'})
        self.assertTrue(any('실행 방법' in p and 'run_me.py' in p for p in out))
        self.assertFalse(any('helper.py' in p for p in out))  # a module without __main__ is not a command

    def test_status_older_than_devlog(self):
        out = self.problems(**{'docs/STATUS.md': '- 기준일: 2026-10-13\n\n| 단위·HTTP 테스트 `x` | 1건 통과 | |\n'})
        self.assertTrue(any('STATUS 기준일' in p for p in out))

    def test_status_test_count_differs(self):
        out = self.problems(**{'tests/test_y.py': 'class T:\n    def test_b(self):\n        pass\n'})
        self.assertTrue(any('단위 테스트 수(1건)가 실제(2건)' in p for p in out))


if __name__ == '__main__':
    unittest.main()
