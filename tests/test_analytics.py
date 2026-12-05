import json
import time
import unittest

from test_platform import CATALOG, PlatformBase


@unittest.skipUnless(CATALOG, 'curated data is needed')
class AnalyticsTests(PlatformBase):
    def test_requests_and_searches_reach_the_console(self):
        call = self.client()
        call('/api/session')
        status, found = call('/api/search', {'interests': '로봇 비전', 'goal': 'explore'})
        self.assertEqual(status, 200)
        self.assertIsInstance(found['search_id'], int)
        lab = found['labs'][0]['id']
        call('/api/explore', {'lab_id': lab, 'from': 'results', 'rank': 0, 'sid': found['search_id']})
        call('/api/event', {'name': 'dwell', 'props': {'screen': 'results', 'sec': 12}})
        call('/api/event', {'name': 'tap', 'props': {'a': 'explore', 'view': 'results'}})
        status, traffic = self.admin('GET', 'traffic')
        self.assertEqual(status, 200)
        routes = {r['route']: r for r in traffic['routes']}
        self.assertGreaterEqual(routes['/api/search']['n'], 1)
        self.assertIn('/api/search', {r['route'] for r in traffic['live']['routes']})
        self.assertGreaterEqual(sum(c['n'] for c in traffic['clients_by_day']), 1)
        status, log = self.admin('GET', 'searches?days=1')
        row = log['rows'][0]
        self.assertEqual((row['text'], row['opened'], row['opened_ranks']), ('로봇 비전', 1, [1]))
        self.assertEqual(log['summary']['ctr'], 1.0)
        status, usage = self.admin('GET', 'usage?days=7')
        self.assertEqual(usage['dau'], 1)
        self.assertEqual(usage['screens'][0]['screen'], 'results')
        self.assertEqual(usage['labs'][0]['lab'], lab)
        self.assertIn('explore', {t['action'] for t in usage['taps']})

    def test_guests_open_up_to_the_limit_and_members_have_their_own_ai_quota(self):
        self.platform.quota.set_limits({'guest_labs': 2, 'member_labs': 2})
        self.platform.llm.last_poll = time.time()  # a worker is online
        call = self.client()
        call('/api/session')
        labs = list(self.catalog.profiles)[:4]
        self.assertEqual(call('/api/explore', {'lab_id': labs[0]})[1]['ai_quota']['status'], 'ok')
        self.assertEqual(call('/api/explore', {'lab_id': labs[1]})[1]['ai_quota'], {'status': 'ok', 'used': 2, 'limit': 2, 'enabled': True})
        status, third = call('/api/explore', {'lab_id': labs[2]})
        self.assertEqual((status, third['code']), (401, 'login_required'))  # the login wall
        call('/api/event', {'name': 'login_wall', 'props': {'step': 'shown', 'from': 'explore', 'w': 'abc'}})
        self.register(call)
        call('/api/event', {'name': 'login_wall', 'props': {'step': 'done', 'w': 'abc'}})
        self.assertEqual(call('/api/explore', {'lab_id': labs[2]})[1]['ai_quota']['status'], 'ok')  # a member's own quota
        self.assertEqual(call('/api/explore', {'lab_id': labs[0]})[1]['ai_quota']['status'], 'ok')
        over = call('/api/explore', {'lab_id': labs[3]})[1]
        self.assertEqual(over['ai_quota']['status'], 'limited')  # the lab still opens, without new AI work
        self.assertEqual(call(f'/api/summary?lab_id={labs[3]}')[1]['status'], 'limited')
        self.assertEqual(call(f'/api/summary?lab_id={labs[1]}')[1]['status'], 'queued')  # queued for the guest visit: shared, free
        self.assertNotIn(call(f'/api/summary?lab_id={labs[2]}')[1]['status'], ('limited', 'login_required'))
        status, wall = self.admin('GET', 'limits')
        self.assertEqual((wall['shown'], wall['logged_in'], wall['conversion']), (1, 1, 1.0))
        self.assertEqual(self.admin('POST', 'limits', {'limits': {'guest_labs': -1}})[0], 400)

    def test_llm_cost_counts_tokens_per_kind_and_flow(self):
        llm = self.platform.llm
        for kind in ('summary', 'guide'):
            llm.submit(kind, f'k-{kind}', {'system': 's', 'prompt': 'p', 'schema': {}, 'model': 'sonnet'})
            with self.store.db() as db:
                db.execute("UPDATE llm_jobs SET status='done', tokens_in=1000, tokens_cached=0, tokens_out=500, cost=0.01, seconds=3 WHERE cache_key=?", (f'k-{kind}',))
        status, cost = self.admin('GET', 'llm/cost')
        self.assertEqual(status, 200)
        kinds = {k['kind']: k for k in cost['kinds']}
        self.assertEqual((kinds['guide']['avg_in'], kinds['guide']['avg_out']), (1000, 500))
        self.assertAlmostEqual(kinds['guide']['api_cost'], (1000 * 2.0 + 500 * 10.0) / 1e6)
        self.assertEqual(cost['flow_tokens'], 3000)
        self.assertEqual(cost['coverage']['summary']['done'], 1)


if __name__ == '__main__':
    unittest.main()
