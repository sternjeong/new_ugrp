import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from curri.__main__ import configuration
from curri.store import Store

ROOT = Path(__file__).resolve().parents[1]


def mark(path, name):
    with Store(path).db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS catalog_dataset (name TEXT PRIMARY KEY)')
        db.execute('INSERT INTO catalog_dataset VALUES (?)', (name,))


class ConfigurationTests(unittest.TestCase):
    def refuses(self, argv):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            configuration(argv)

    def test_default_db_and_retired_options(self):
        self.assertEqual(configuration([]).db, ROOT / '.local/curri-full.sqlite')
        # The 4-department dataset and its engines were removed on 2026-11-07.
        for argv in (['--dataset', 'legacy'], ['--dataset', 'full'], ['--engine', 'profile'], ['--data-dir', 'data'], ['--no-demo-data']):
            self.refuses(argv)

    def test_old_databases_are_refused_and_left_untouched(self):
        self.refuses(['--db', str(ROOT / '.local/curri.sqlite')])
        with tempfile.TemporaryDirectory() as directory:
            unmarked, legacy, full = (Path(directory) / f'{n}.sqlite' for n in ('unmarked', 'legacy', 'full'))
            Store(unmarked)
            mark(legacy, 'legacy')
            mark(full, 'full')
            for path in (unmarked, legacy):
                before = path.read_bytes()
                self.refuses(['--db', str(path)])
                self.assertEqual(before, path.read_bytes())
            self.assertEqual(configuration(['--db', str(full)]).db, full)
