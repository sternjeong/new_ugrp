"""LLM worker for the AI research guide and paper summaries. Runs in a tmux session on a machine where the
Claude Code CLI is logged in, so no API key is needed:

    tmux new -d -s curri-llm 'python3 tools/llm_worker/worker.py --config .local/llm_worker.json'

It long-polls the service for a job, runs it as an isolated, tool-less `claude -p` call with the job's JSON schema,
and posts the structured result back. The service validates every answer before showing it.
Config: {"base_url": "https://3mincurri.duckdns.org", "token": "<same as server .local/llm_worker_token>"}
"""
import argparse
import json
import os
import tempfile
from pathlib import Path
import subprocess
import threading
import time
import urllib.error
import urllib.request

CALL_TIMEOUT = 420


def http(method, url, token, body=None, timeout=40):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method,
                                     headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read() or b'{}')


def run_claude(job):
    cmd = ['claude', '-p', '--model', job.get('model', 'sonnet'), '--effort', job.get('effort', 'medium'), '--tools', '',
           '--no-session-persistence', '--system-prompt', job['system'], '--output-format', 'json',
           '--json-schema', json.dumps(job['schema'], separators=(',', ':'))]
    start = time.time()
    proc = subprocess.run(cmd, input=job['prompt'], text=True, capture_output=True, cwd='/tmp', timeout=CALL_TIMEOUT)
    parsed = json.loads(proc.stdout)
    value = parsed.get('structured_output')
    ok = proc.returncode == 0 and not parsed.get('is_error') and isinstance(value, dict)
    return {'ok': ok, 'result': value if ok else None, 'error': None if ok else str(parsed.get('result') or proc.stderr)[:300],
            'seconds': round(time.time() - start, 1), 'cost': parsed.get('total_cost_usd'), 'engine': 'claude',
            'usage': claude_usage(parsed.get('usage'))}


def claude_usage(usage):
    usage = usage if isinstance(usage, dict) else {}
    return {'input': (usage.get('input_tokens') or 0) + (usage.get('cache_creation_input_tokens') or 0),
            'cached': usage.get('cache_read_input_tokens') or 0, 'output': usage.get('output_tokens') or 0}


def codex_usage(stdout):
    """The last turn.completed event of `codex exec --json` carries the token counts; there is no price, so cost stays None."""
    usage = None
    for line in (stdout or '').splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get('type') == 'turn.completed' and isinstance(event.get('usage'), dict):
            usage = event['usage']
    if not usage:
        return None
    return {'input': usage.get('input_tokens') or 0, 'cached': usage.get('cached_input_tokens') or 0,
            'output': (usage.get('output_tokens') or 0) + (usage.get('reasoning_output_tokens') or 0)}


def strict_schema(node):
    """OpenAI structured output wants every object closed and every property required."""
    if isinstance(node, dict):
        node = {k: strict_schema(v) for k, v in node.items()}
        if node.get('type') == 'object' and 'properties' in node:
            node['additionalProperties'] = False
            node['required'] = list(node['properties'])
    elif isinstance(node, list):
        node = [strict_schema(v) for v in node]
    return node


CODEX_MODEL = os.environ.get('CURRI_CODEX_MODEL', 'gpt-6.2-sol')
CODEX_EFFORT = {'low': 'low', 'medium': 'medium', 'high': 'high'}


def run_codex(job):
    """The same job through `codex exec`: read-only sandbox, no session kept, the answer constrained by the job's schema."""
    start = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        schema, out = Path(tmp, 'schema.json'), Path(tmp, 'out.json')
        schema.write_text(json.dumps(strict_schema(job['schema'])))
        cmd = ['codex', 'exec', '-m', CODEX_MODEL, '-c', f"model_reasoning_effort=\"{CODEX_EFFORT.get(job.get('effort'), 'low')}\"",
               '-s', 'read-only', '--ephemeral', '--json', '--skip-git-repo-check', '--ignore-user-config', '--ignore-rules', '-C', tmp,
               '--output-schema', str(schema), '-o', str(out), '-']
        proc = subprocess.run(cmd, input=job['system'] + '\n\n' + job['prompt'], text=True, capture_output=True, timeout=CALL_TIMEOUT)
        try:
            value = json.loads(out.read_text())
        except (OSError, ValueError):
            value = None
    ok = proc.returncode == 0 and isinstance(value, dict)
    return {'ok': ok, 'result': value if ok else None, 'error': None if ok else (proc.stderr or proc.stdout)[-300:],
            'seconds': round(time.time() - start, 1), 'cost': None, 'engine': 'codex', 'usage': codex_usage(proc.stdout)}


ENGINES = {'claude': run_claude, 'codex': run_codex}


def serve(base, token, once, name, engine='claude'):
    backoff = 5
    while True:
        try:
            job = http('GET', f'{base}/api/llm/poll?wait=25', token).get('job')
            backoff = 5
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            print(f'[{name}] 서버 연결 실패({type(exc).__name__}), {backoff}초 뒤 재시도', flush=True)
            time.sleep(backoff)
            backoff = min(backoff * 2, 120)
            continue
        if not job:
            if once:
                return
            continue
        print(f"[{name}] 작업 {job['id']} ({job['kind']}) 처리 중…", flush=True)
        try:
            answer = ENGINES[engine](job)
        except (subprocess.TimeoutExpired, ValueError, OSError) as exc:
            answer = {'ok': False, 'error': type(exc).__name__}
        try:
            reply = http('POST', f'{base}/api/llm/answer', token, {'job_id': job['id'], **answer})
            print(f"[{name}] 작업 {job['id']}: {'성공' if answer['ok'] else '실패 ' + str(answer.get('error'))[:80]} → {reply.get('status')} "
                  f"({answer.get('seconds', '?')}초)", flush=True)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            print(f"[{name}] 작업 {job['id']} 결과 전송 실패: {type(exc).__name__}", flush=True)
        if once:
            return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, default=Path('.local/llm_worker.json'))
    parser.add_argument('--once', action='store_true', help='한 작업만 처리하고 끝냄(점검용)')
    parser.add_argument('--workers', type=int, default=3, help='동시에 처리할 작업 수. 학생이 기다리는 작업 앞에 미리 만드는 작업이 쌓이지 않게 한다')
    parser.add_argument('--engine', choices=sorted(ENGINES), default='claude', help='작업을 처리할 CLI')
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    base, token = cfg['base_url'].rstrip('/'), cfg['token']
    count = 1 if args.once else max(1, min(args.workers, 6))
    print(f'LLM 워커 시작: {base} (동시 {count}개, {args.engine})', flush=True)
    threads = [threading.Thread(target=serve, args=(base, token, args.once, f'w{i + 1}', args.engine), daemon=True) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


if __name__ == '__main__':
    main()
