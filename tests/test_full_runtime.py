import tempfile
import unittest
from pathlib import Path
from curri.__main__ import configuration
from curri.full_catalog import FullCatalog
import test_http
from curri.store import Store
from curri.server import make_server
import threading
import urllib.request
import http.cookiejar

ROOT = Path(__file__).resolve().parents[1]


class RuntimeTests(unittest.TestCase):
    def test_dataset_paths_and_conflicts(self):
        self.assertEqual(configuration([]).dataset, 'full')
        args = configuration(['--dataset', 'full'])
        self.assertEqual(args.db, ROOT / '.local/curri-full.sqlite')
        self.assertEqual(configuration(['--dataset', 'legacy']).db, ROOT / '.local/curri.sqlite')
        with self.assertRaises(SystemExit): configuration(['--dataset', 'full', '--engine', 'profile'])
        with self.assertRaises(SystemExit): configuration(['--dataset', 'full', '--db', str(ROOT / '.local/curri.sqlite')])
        with tempfile.TemporaryDirectory() as directory:
            old = Path(directory) / 'old.sqlite'
            Store(old)
            before = old.read_bytes()
            with self.assertRaises(SystemExit): configuration(['--dataset', 'full', '--db', str(old)])
            self.assertEqual(before, old.read_bytes())


class FullHttpTests(unittest.TestCase):
    request = test_http.HttpTests.request

    def test_full_flow(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = FullCatalog(ROOT / 'data')
            server = make_server('127.0.0.1', 0, catalog, Store(Path(directory) / 'full.sqlite'))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            self.url = f'http://127.0.0.1:{server.server_port}'
            self.client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            status, found = self.request('/api/search', {'interests': '양자'})
            self.assertEqual(status, 200)
            first, second = [r['id'] for r in found['labs'][:2]]
            status, detail = self.request('/api/explore', {'lab_id': first})
            self.assertEqual(status, 200)
            selected = [detail['lab']['courses'][0]['id']]
            self.assertEqual(self.request('/api/guide', {'lab_id': first, 'selected_ids': selected})[0], 200)
            self.assertEqual(self.request('/api/save', {'lab_id': first, 'selected_ids': selected, 'note': '메모', 'saved': True})[0], 200)
            self.assertEqual(self.request('/api/explore', {'lab_id': second})[0], 401)
            account = {'real_name': '홍길동', 'nickname': '전체시험', 'school': 'POSTECH', 'interest_text': '양자'}
            self.assertEqual(self.request('/api/register', {'email': 'full@example.com', 'password': 'valid-password', 'account': account})[0], 200)
            self.assertEqual(self.request('/api/explore', {'lab_id': second})[0], 200)
            self.assertEqual(self.request('/api/explore', {'lab_id': first})[1]['exploration']['note'], '메모')
            self.assertEqual(self.request('/api/guide', {'lab_id': first, 'selected_ids': ['forged']})[0], 400)
            empty = next(lid for lid in catalog.labs if not catalog.labs[lid]['topics'])
            self.assertEqual(self.request('/api/explore', {'lab_id': empty})[1]['lab']['courses'], [])
            self.assertTrue(self.request('/api/guide', {'lab_id': empty})[1]['guide']['insufficient_evidence'])
