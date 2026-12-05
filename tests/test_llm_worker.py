import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'llm_worker'))
import worker  # noqa: E402


class FakeAnthropic:
    """Just enough of the SDK surface run_api uses."""

    def __init__(self, stop='end_turn', text='{"a": 1}'):
        self.calls = []
        usage = types.SimpleNamespace(input_tokens=100, cache_creation_input_tokens=0, cache_read_input_tokens=50, output_tokens=20)
        response = types.SimpleNamespace(usage=usage, stop_reason=stop, content=[types.SimpleNamespace(type='text', text=text)])
        create = lambda **kw: self.calls.append(kw) or response
        client = types.SimpleNamespace(messages=types.SimpleNamespace(create=create), beta=types.SimpleNamespace(messages=types.SimpleNamespace(create=create)))
        error = lambda name: type(name, (Exception,), {})
        self.module = types.SimpleNamespace(Anthropic=lambda **kw: client, RateLimitError=error('RateLimitError'),
                                            APIStatusError=error('APIStatusError'), APIConnectionError=error('APIConnectionError'))


class WorkerTests(unittest.TestCase):
    def run_api(self, fake, **job):
        sys.modules['anthropic'] = fake.module
        worker._api = None
        self.addCleanup(sys.modules.pop, 'anthropic', None)
        return worker.run_api({'system': 's', 'prompt': 'p', 'schema': {'type': 'object', 'properties': {'a': {'type': 'integer'}}}, **job})

    def test_api_engine_sends_a_closed_schema_and_reports_tokens_and_cost(self):
        fake = FakeAnthropic()
        answer = self.run_api(fake, model='haiku', effort='low')
        self.assertEqual((answer['ok'], answer['result'], answer['usage']), (True, {'a': 1}, {'input': 100, 'cached': 50, 'output': 20}))
        self.assertAlmostEqual(answer['cost'], (100 * 0.10 + 50 * 0.01 + 20 * 0.50) / 1e6)
        call = fake.calls[-1]
        self.assertEqual(call['model'], 'claude-haiku-5-5')
        self.assertEqual(call['output_config']['format']['schema']['required'], ['a'])
        self.assertNotIn('fallbacks', call)

    def test_sonnet_jobs_use_the_default_refusal_fallback_and_a_refusal_fails(self):
        fake = FakeAnthropic(stop='refusal')
        answer = self.run_api(fake, model='sonnet')
        self.assertEqual((answer['ok'], answer['error']), (False, 'refusal'))
        self.assertEqual((fake.calls[-1]['fallbacks'], fake.calls[-1]['betas']), ('default', ['server-side-fallback-2026-07-01']))

    def test_the_pool_grows_with_a_backlog_up_to_its_ceiling_and_shrinks_to_its_floor(self):
        pool, started = worker.Pool(1, 3), []
        pool.running = 1
        for _ in range(4):
            pool.grow(5, started.append)
        pool.grow(0, started.append)
        self.assertEqual((started, pool.running), (['x1', 'x2'], 3))
        self.assertTrue(pool.leave())
        self.assertTrue(pool.leave())
        self.assertFalse(pool.leave())


if __name__ == '__main__':
    unittest.main()
