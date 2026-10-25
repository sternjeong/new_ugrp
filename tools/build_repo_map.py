"""Build docs/repo-map.html: a one-page visual map of this repository.

File list, line counts, module/data dependencies, API routes, test counts and data record
counts are read from the repository itself. Human-written descriptions come from
docs/repo-map.json; current status comes from docs/STATUS.md and docs/DEVLOG.md.
The output is deterministic (no timestamps), so `--check` can tell whether it is stale.

    python3 tools/build_repo_map.py                  # write, from the working tree
    python3 tools/build_repo_map.py --staged         # write, from the git index (next commit)
    python3 tools/build_repo_map.py --check --staged # verify only; used by .githooks/pre-commit

Standard library only, so any person or AI tool can run it.
"""
import argparse
import fnmatch
import hashlib
import html
import json
import posixpath
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = 'docs/repo-map.html'
SPEC = 'docs/repo-map.json'
STATUS_CHIPS = {'완료': 'done', '1차 완료': 'done', '완료(형식)': 'done', '적용': 'done',
                '진행 중': 'doing', '프로토타입': 'doing', '대기': 'todo', '보류': 'hold'}


def git(*args, data=None):
    return subprocess.run(['git', *args], cwd=ROOT, input=data, capture_output=True, check=True).stdout


class Repo:
    """Files as they are in the working tree, or as staged in the index."""

    def __init__(self, staged):
        self.staged = staged
        if staged:
            self.blobs = {}
            for row in git('ls-files', '-s', '-z').split(b'\0'):
                if row:
                    meta, path = row.decode().split('\t', 1)
                    self.blobs[path] = meta.split()[1]
            self.paths = sorted(self.blobs)
            self._cache = self._read_blobs()
        else:
            names = git('ls-files', '--cached', '--others', '--exclude-standard', '-z').decode().split('\0')
            self.paths = sorted(p for p in set(names) if p and (ROOT / p).is_file())

    def _read_blobs(self):
        shas = list(dict.fromkeys(self.blobs.values()))
        out, pos, found = git('cat-file', '--batch', data=''.join(s + '\n' for s in shas).encode()), 0, {}
        for sha in shas:
            header_end = out.index(b'\n', pos)
            size = int(out[pos:header_end].split()[2])
            found[sha] = out[header_end + 1:header_end + 1 + size]
            pos = header_end + 1 + size + 1
        return {path: found[sha] for path, sha in self.blobs.items()}

    def read(self, path):
        if self.staged:
            return self._cache.get(path)
        f = ROOT / path
        return f.read_bytes() if f.is_file() else None

    def text(self, path):
        raw = self.read(path)
        try:
            return raw.decode('utf-8') if raw is not None else None
        except UnicodeDecodeError:
            return None


# ---------- facts read from the repository ----------

def line_count(text):
    return 0 if not text else text.count('\n') + (not text.endswith('\n'))


def match_entry(path, entries):
    if path in entries:
        return path
    for key in sorted(entries):
        if '*' in key and fnmatch.fnmatchcase(path, key):
            return key
    return None


def dependencies(repo, spec, nodes):
    """Edges between diagram nodes: imports, data file mentions, static links, spec extras."""
    files, edges = set(repo.paths), {}
    data_files = {posixpath.basename(p): p for p in repo.paths if p.startswith('data/') and p.endswith(('.json', '.jsonl'))}

    def node_of(path):
        return path if path in nodes else match_entry(path, {k: 1 for k in nodes if '*' in k})

    def add(src, dst, label):
        a, b = node_of(src), node_of(dst)
        if a and b and a != b:
            edges.setdefault((a, b), label)

    for path in repo.paths:
        text = repo.text(path) if path.endswith(('.py', '.cjs', '.js', '.html', '.css')) else None
        if text is None:
            continue
        for mod in re.findall(r'^from \.(\w+) import', text, re.M) + re.findall(r'^from curri\.(\w+) import', text, re.M):
            add(path, f'curri/{mod}.py', 'import')
        for mod in re.findall(r'^from (test_\w+) import', text, re.M):
            add(path, f'tests/{mod}.py', 'import')
        if path.endswith(('.py', '.cjs')):
            for name, target in sorted(data_files.items()):
                if re.search(r'(?<![\w.])' + re.escape(name), text):
                    add(path, target, '데이터 참조')
        if path.endswith('.html') and path.startswith('curri/static/'):
            for ref in re.findall(r'(?:src|href)="/([\w.-]+)"', text):
                if f'curri/static/{ref}' in files:
                    add(path, f'curri/static/{ref}', '불러옴')
        if path == 'curri/static/fonts.css' and 'woff2' in text:
            add(path, next((p for p in repo.paths if p.endswith('.woff2')), ''), '글꼴 선언')
        if path == 'curri/static/app.js' and 'api(' in text:
            add(path, 'curri/server.py', 'API 호출')
    for e in spec.get('edges', []):
        add(e['from'], e['to'], e['label'])
    return [{'from': a, 'to': b, 'label': label} for (a, b), label in sorted(edges.items())]


def api_routes(repo):
    text = repo.text('curri/server.py') or ''
    get_part, _, post_part = text.partition('def do_POST')
    routes = {('GET', p) for p in re.findall(r"'(/api/[a-z0-9_/-]+)'", get_part)}
    routes |= {('POST', p) for p in re.findall(r"'(/api/[a-z0-9_/-]+)'", post_part)}
    return sorted(routes, key=lambda r: (r[1], r[0]))


def api_docs(repo):
    """Rows of the API table in docs/DEVELOPMENT.md -> {(method, path): description}."""
    text = repo.text('docs/DEVELOPMENT.md') or ''
    section = text.split('## API', 1)[1].split('\n## ', 1)[0] if '## API' in text else ''
    docs = {}
    for row in section.splitlines():
        cells = [c.strip() for c in row.strip().strip('|').split('|')]
        if len(cells) >= 2 and '/api/' in cells[0]:
            for method, path in re.findall(r'(GET|POST) (/api/[a-z0-9_/-]+)', cells[0]):
                docs[(method, path)] = cells[1]
    return docs


def frontend_calls(repo):
    text = repo.text('curri/static/app.js') or ''
    return lambda path: bool(re.search(r"""api\(['`]""" + re.escape(path[5:]) + r"""[`'?]|'""" + re.escape(path[5:]) + "'", text))


def data_stats(repo, path):
    text = repo.text(path)
    if text is None:
        return ''
    if path.endswith('.jsonl'):
        return f'{sum(1 for line in text.splitlines() if line.strip())}건'
    try:
        value = json.loads(text)
    except ValueError:
        return ''
    if isinstance(value, list):
        return f'{len(value)}건'
    lists = [(k, len(v)) for k, v in value.items() if isinstance(v, list)]
    return ' · '.join(f'{k} {n}' for k, n in lists) if lists else f'항목 {len(value)}개'


def md_section(text, heading):
    if not text or f'\n## {heading}' not in '\n' + text:
        return ''
    return ('\n' + text).split(f'\n## {heading}', 1)[1].split('\n## ', 1)[0]


def md_table(section):
    rows = [r for r in section.splitlines() if r.strip().startswith('|')]
    rows = [[c.strip() for c in r.strip().strip('|').split('|')] for r in rows]
    return (rows[0], [r for r in rows[2:]]) if len(rows) >= 2 else ([], [])


def md_links(repo, path):
    text = repo.text(path) or ''
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    text = re.sub(r'`[^`\n]*`', '', text)
    bad = []
    for target in re.findall(r'\]\(([^)\s]+)\)', text):
        if re.match(r'[a-z]+:', target) or target.startswith('#'):
            continue
        rel = posixpath.normpath(posixpath.join(posixpath.dirname(path), target.split('#')[0]))
        if rel not in repo.paths and not any(p.startswith(rel.rstrip('/') + '/') for p in repo.paths):
            bad.append(target)
    return bad


# ---------- checks ----------

def collect_problems(repo, spec):
    entries, problems = spec['entries'], []
    dirs = sorted({posixpath.dirname(p) for p in repo.paths if '/' in p})
    dirs = sorted({'/'.join(d.split('/')[:i + 1]) for d in dirs for i in range(d.count('/') + 1)})
    for path in repo.paths:
        if not match_entry(path, entries):
            problems.append(f'설명 없음: {path} → {SPEC}의 entries에 추가하세요')
    for d in dirs:
        if d + '/' not in entries:
            problems.append(f'설명 없음: {d}/ (폴더) → {SPEC}의 entries에 추가하세요')
    for key in sorted(entries):
        if not any(p == key or p.startswith(key) or ('*' in key and fnmatch.fnmatchcase(p, key)) for p in repo.paths):
            problems.append(f'없는 파일의 설명: {key} → {SPEC}에서 지우거나 경로를 고치세요')
    for path in repo.paths:
        if path.endswith('.md'):
            for target in md_links(repo, path):
                problems.append(f'깨진 링크: {path} → {target}')
    routes, documented = api_routes(repo), api_docs(repo)
    for route in routes:
        if route not in documented:
            problems.append(f'API 문서 누락: {" ".join(route)} → docs/DEVELOPMENT.md의 API 표에 추가하세요')
    for route in sorted(set(documented) - set(routes)):
        problems.append(f'없는 API가 문서에 있음: {" ".join(route)} (docs/DEVELOPMENT.md)')
    return problems + freshness_problems(repo)


RUN_DOCS = ('docs/DEVELOPMENT.md', 'data/README.md', 'docs/team/README.md', 'docs/README.md', 'AGENTS.md')


def linked(repo, doc, target):
    """Whether the markdown file `doc` links to the repository path `target`."""
    text = re.sub(r'```.*?```', '', repo.text(doc) or '', flags=re.S)
    base = posixpath.dirname(doc)
    return any(posixpath.normpath(posixpath.join(base, t.split('#')[0])) == target
               for t in re.findall(r'\]\(([^)\s]+)\)', text) if not re.match(r'[a-z]+:', t))


def freshness_problems(repo):
    """Documents that must follow the repository: lists of plans and team documents, the source hashes in the
    data README, how to run each tool, and the date and test count in STATUS. These are the parts that were
    left stale before (DEVLOG 2026-10-25, docs freshness check)."""
    problems = []
    for path in repo.paths:
        if re.fullmatch(r'docs/plans/[^/]+\.md', path) and not linked(repo, 'docs/README.md', path):
            problems.append(f'계획 문서가 목록에 없음: {path} → docs/README.md의 "현재 계획 문서"에 상태와 함께 추가하세요')
        if re.fullmatch(r'docs/team/[^/]+\.pdf', path):
            for doc in ('docs/team/README.md', 'docs/README.md'):
                if not linked(repo, doc, path):
                    problems.append(f'팀 공유 문서가 목록에 없음: {path} → {doc}에 추가하세요')
        m = re.fullmatch(r'docs/team/src/([^/]+)\.html', path)
        if m and f'docs/team/{m.group(1)}.pdf' not in repo.paths:
            problems.append(f'팀 공유 문서의 PDF가 없음: {path} → node tools/build_team_docs.cjs {m.group(1)}')
    # Source files are kept as imported (data README G-05); any change must be recorded with its new hash in 1.1.
    for name, digest in re.findall(r'^\| `([\w.-]+\.jsonl)` \| `([0-9a-f]{16})`', md_section(repo.text('data/README.md'), '1. 파일 목록'), re.M):
        raw = repo.read('data/' + name)
        if raw is not None and hashlib.sha256(raw).hexdigest()[:16] != digest:
            problems.append(f'원본 해시가 다름: data/{name} → 원본은 고치지 않아요(G-05). 허용된 예외라면 data/README.md 1.1절 해시와 9절 변경 기록을 고치세요')
    run_docs = '\n'.join(repo.text(d) or '' for d in RUN_DOCS)
    for path in repo.paths:
        runnable = path.endswith('.cjs') or (path.endswith('.py') and "__name__ == '__main__'" in (repo.text(path) or ''))
        if re.fullmatch(r'tools/[^/]+\.(py|cjs)', path) and runnable and posixpath.basename(path) not in run_docs:
            problems.append(f'실행 방법이 문서에 없음: {path} → docs/DEVELOPMENT.md(또는 data/README.md)에 명령을 적으세요')
    status, devlog = repo.text('docs/STATUS.md') or '', repo.text('docs/DEVLOG.md') or ''
    base = re.search(r'^- 기준일: (\d{4}-\d{2}-\d{2})', status, re.M)
    latest = max(re.findall(r'^## (\d{4}-\d{2}-\d{2})', devlog.split('새 항목은 이 줄 아래', 1)[-1], re.M), default=None)
    if base and latest and base.group(1) < latest:
        problems.append(f'STATUS 기준일({base.group(1)})이 DEVLOG 최신 항목({latest})보다 이전이에요 → docs/STATUS.md를 지금 상태로 고치세요')
    tests = sum(len(re.findall(r'^\s+def test_', repo.text(p) or '', re.M)) for p in repo.paths if re.fullmatch(r'tests/test_[^/]+\.py', p))
    noted = re.search(r'^\| 단위·HTTP 테스트 .*?\| (\d+)건', status, re.M)
    if noted and int(noted.group(1)) != tests:
        problems.append(f'STATUS 검증 현황의 단위 테스트 수({noted.group(1)}건)가 실제({tests}건)와 달라요 → 테스트를 실행하고 docs/STATUS.md 검증 현황을 고치세요')
    return problems


def staged_change_problems():
    """Structural changes need a DEVLOG entry; code changes without docs only warn."""
    rows = [r.split('\t') for r in git('diff', '--cached', '--name-status', '-M').decode().splitlines() if r]
    changed = {r[-1] for r in rows}
    structural = [r[-1] for r in rows if r[0][0] in 'ADR' and r[-1] != OUT]
    problems, warnings = [], []
    if structural and 'docs/DEVLOG.md' not in changed:
        problems.append('파일을 추가·삭제·이동했는데 docs/DEVLOG.md가 스테이징되지 않았어요: ' + ', '.join(structural[:5]) + (' 외' if len(structural) > 5 else ''))
    code = [p for p in changed if p.startswith(('curri/', 'tools/', 'tests/', 'data/'))]
    if code and not {'docs/DEVLOG.md', 'docs/STATUS.md'} & changed:
        warnings.append('코드·데이터가 바뀌었는데 DEVLOG·STATUS가 그대로예요. 작은 수정이 아니라면 갱신하세요.')
    return problems, warnings


# ---------- rendering ----------

def esc(value):
    return html.escape(str(value), quote=True)


def inline(md, base='docs'):
    """Minimal inline markdown: code, bold, links (relative to the source document)."""
    out = esc(md)
    out = re.sub(r'`([^`]+)`', r'<code>\1</code>', out)
    out = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', out)

    def link(m):
        target = html.unescape(m.group(2))
        if not re.match(r'[a-z]+:', target) and not target.startswith('#'):
            path, _, anchor = target.partition('#')
            target = posixpath.relpath(posixpath.normpath(posixpath.join(base, path)), 'docs') + ('#' + anchor if anchor else '')
        return f'<a href="{esc(target)}">{m.group(1)}</a>'
    return re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, out)


def size_label(n):
    if n < 1024:
        return f'{n} B'
    return f'{n / 1024:.1f} KB' if n < 1024 * 1024 else f'{n / 1024 / 1024:.1f} MB'


def chip(status):
    return f'<span class="chip chip-{STATUS_CHIPS.get(status, "todo")}">{esc(status)}</span>'


def href(path):
    return esc(posixpath.relpath(path, 'docs'))


def build(repo, spec):
    entries, kinds = spec['entries'], spec['kinds']
    status, devlog = repo.text('docs/STATUS.md') or '', repo.text('docs/DEVLOG.md') or ''
    files = []
    for path in repo.paths:
        key = match_entry(path, entries) or ''
        entry = entries.get(key, {})
        raw = repo.read(path) if path != OUT else None
        text = repo.text(path) if path != OUT else None
        files.append({'path': path, 'key': key, 'desc': entry.get('desc', '설명 없음'), 'kind': entry.get('kind', ''),
                      'collapse': entry.get('collapse', False), 'size': len(raw) if raw is not None else None,
                      'lines': line_count(text) if text is not None else None})

    # diagram nodes: files whose entry has a layer, plus virtual nodes
    nodes = {}
    for f in files:
        entry = entries.get(f['key'], {})
        if entry.get('layer') and f['key'] not in nodes:
            nodes[f['key']] = {'layer': entry['layer'], 'desc': entry['desc'].replace('`', ''),
                               'label': posixpath.basename(f['key']) if not entry.get('collapse') else posixpath.basename(f['key']).replace('*', 'subset.*')}
    for key, v in spec.get('virtual', {}).items():
        nodes[key] = {'layer': v['layer'], 'desc': v['desc'].replace('`', ''), 'label': posixpath.basename(key), 'virtual': True}
    edges = dependencies(repo, spec, nodes)

    code_lines = sum(f['lines'] or 0 for f in files if f['kind'] in ('code', 'ui', 'tool', 'test') and not f['collapse'] and not f['path'].endswith('fonts.css'))
    test_counts = {f['path']: len(re.findall(r'^\s+def test_', repo.text(f['path']) or '', re.M)) for f in files if re.match(r'tests/test_.*\.py$', f['path'])}
    routes, documented, called = api_routes(repo), api_docs(repo), frontend_calls(repo)
    base_date = (re.search(r'^- 기준일: *(.+)$', status, re.M) or [None, '미기재'])[1]
    devlog_body = devlog.rsplit('<!-- 새 항목은 이 줄 아래 -->', 1)[-1]  # the header mentions the marker too
    recent = re.findall(r'^## (.+)\n((?:- .*\n?)*)', devlog_body, re.M)[:4]

    p = []
    w = p.append
    w(HEAD)
    w('<header class="top"><div class="wrap top-in"><a class="brand" href="#overview"><span class="mark" aria-hidden="true">3</span>3분커리 <span class="brand-sub">저장소 지도</span></a>'
      '<nav aria-label="목차"><a href="#status">현황</a><a href="#diagram">구조도</a><a href="#files">파일</a><a href="#api">API</a><a href="#data">데이터</a><a href="#tests">테스트</a><a href="#docs">문서</a></nav></div></header>')
    w('<main class="wrap" id="overview">')
    w(f'<p class="eyebrow">자동 생성 · STATUS 기준일 <span class="mono">{esc(base_date)}</span></p>')
    w('<h1>저장소 지도</h1>')
    w('<p class="lede">3분커리 저장소의 구성과 현재 상태를 한 화면에 모았어요. 이 페이지는 <code>python3 tools/build_repo_map.py</code>로 만들어요. 설명은 <a href="repo-map.json">repo-map.json</a>, 상태는 <a href="STATUS.md">STATUS.md</a>에서 고쳐요.</p>')
    stats = [(len(repo.paths), '파일', '개'), (code_lines, '코드', '줄'), (sum(test_counts.values()), '단위 테스트', '개'),
             (len(routes), 'API 경로', '개'), (sum(1 for f in files if f['path'].startswith('data/') and f['kind'] == 'data'), '데이터 파일', '개')]
    w('<dl class="stats">' + ''.join(f'<div><dt>{label}</dt><dd><span class="mono">{n:,}</span>{unit}</dd></div>' for n, label, unit in stats) + '</dl>')

    # status
    w('<section id="status"><p class="eyebrow">STEP 01</p><h2>현재 현황</h2>')
    summary = [line[2:] for line in md_section(status, '요약').splitlines() if line.startswith('- ')]
    if summary:
        w('<ul class="summary">' + ''.join(f'<li>{inline(s)}</li>' for s in summary) + '</ul>')
    head, rows = md_table(md_section(status, '구현 상태'))
    if rows:
        w('<h3>구현 상태</h3><div class="table-wrap"><table><thead><tr><th>영역</th><th>상태</th><th>내용</th><th>위치</th></tr></thead><tbody>')
        for r in rows:
            r += [''] * (4 - len(r))
            w(f'<tr><td class="strong">{inline(r[0])}</td><td>{chip(r[1])}</td><td>{inline(r[2])}</td><td>{inline(r[3])}</td></tr>')
        w('</tbody></table></div>')
    head, rows = md_table(md_section(status, '다음 할 일'))
    if rows:
        w('<h3>다음 할 일</h3><ol class="todo">')
        for r in rows:
            r += [''] * (5 - len(r))
            w(f'<li><span class="mono todo-n">{esc(r[0])}</span><div><p class="strong">{inline(r[1])} {chip(r[2])}</p><p class="caption">{inline(r[3])}</p></div></li>')
        w('</ol>')
    if recent:
        w('<h3>최근 작업 <span class="caption">DEVLOG</span></h3><ol class="log">')
        for title, body in recent:
            did = next((line[len('- 한 일: '):] for line in body.splitlines() if line.startswith('- 한 일: ')), '')
            who = next((line[len('- 작업: '):] for line in body.splitlines() if line.startswith('- 작업: ')), '')
            w(f'<li><p class="strong">{inline(title)}</p><p class="caption">{inline(who)}</p><p>{inline(did)}</p></li>')
        w('</ol><p class="caption"><a href="DEVLOG.md">전체 개발 로그 보기 →</a></p>')
    w('</section>')

    # diagram
    w('<section id="diagram"><p class="eyebrow">STEP 02</p><h2>구조도</h2>'
      '<p class="sub">상자를 누르면 그 파일이 쓰는 것과 그 파일을 쓰는 곳이 표시돼요. 연결은 import, 데이터 파일 참조, 정적 파일 연결을 코드에서 자동으로 읽은 결과예요.</p>'
      '<label class="toggle"><input type="checkbox" id="show-support"> 도구·테스트 연결도 보기</label>'
      '<div class="diagram" id="diagram-board"><svg class="edges" id="edges" aria-hidden="true"></svg>')
    for layer in spec['layers']:
        members = sorted((k for k, v in nodes.items() if v['layer'] == layer['id']), key=lambda k: (k.count('/'), k))
        w(f'<div class="col" data-layer="{esc(layer["id"])}"><p class="col-head"><span>{esc(layer["label"])}</span><span class="caption">{esc(layer["hint"])}</span></p>')
        for k in members:
            v = nodes[k]
            w(f'<button type="button" class="node{" virtual" if v.get("virtual") else ""}" data-id="{esc(k)}"><span class="node-name mono">{esc(v["label"])}</span><span class="node-desc">{esc(v["desc"])}</span></button>')
        w('</div>')
    w('</div><div class="detail" id="detail" aria-live="polite"><p class="caption">상자를 하나 고르면 여기에 연결이 나와요.</p></div></section>')

    # files
    w('<section id="files"><p class="eyebrow">STEP 03</p><h2>파일</h2>'
      f'<p class="sub">Git이 관리하는 파일과 새로 추가한 파일 {len(repo.paths)}개예요. 실행 DB(<code>.local/</code>)처럼 무시하는 파일은 빠져 있어요.</p>'
      '<div class="legend">' + ''.join(f'<span class="kind kind-{esc(k)}">{esc(v)}</span>' for k, v in kinds.items()) + '</div>'
      '<input type="search" id="file-filter" class="filter" placeholder="파일 이름이나 설명으로 찾기" aria-label="파일 찾기">')
    groups = {}
    for f in files:
        groups.setdefault(posixpath.dirname(f['path']), []).append(f)
    for d in sorted(groups, key=lambda d: (d != '', d)):
        group = groups[d]
        entry = entries.get(d + '/', {}) if d else {'desc': '저장소 최상위'}
        total = sum(f['lines'] or 0 for f in group if f['kind'] not in ('asset', 'generated'))
        w(f'<details class="dir" open><summary><span class="mono dir-name">{esc(d + "/" if d else "./")}</span><span class="dir-desc">{inline(entry.get("desc", "설명 없음"))}</span>'
          f'<span class="caption mono">{len(group)} files · {total:,} lines</span></summary><ul class="rows">')
        collapsed = {}
        for f in group:
            if f['collapse']:
                collapsed.setdefault(f['key'], []).append(f)
                continue
            lines = f'{f["lines"]:,} lines' if f['lines'] is not None and f['kind'] != 'generated' else ('—' if f['kind'] == 'generated' else 'binary')
            size = size_label(f['size']) if f['size'] is not None else '자동 생성'
            w(f'<li class="row" data-search="{esc((f["path"] + " " + f["desc"]).lower())}"><a class="mono row-name" href="{href(f["path"])}">{esc(posixpath.basename(f["path"]))}</a>'
              f'<span class="kind kind-{esc(f["kind"])}">{esc(kinds.get(f["kind"], f["kind"]))}</span><span class="row-desc">{inline(f["desc"])}</span>'
              f'<span class="mono caption num">{lines}</span><span class="mono caption num">{size}</span></li>')
        for key, items in sorted(collapsed.items()):
            f = items[0]
            w(f'<li class="row" data-search="{esc((key + " " + f["desc"]).lower())}"><span class="mono row-name">{esc(posixpath.basename(key))} × {len(items)}</span>'
              f'<span class="kind kind-{esc(f["kind"])}">{esc(kinds.get(f["kind"], f["kind"]))}</span><span class="row-desc">{inline(f["desc"])}</span>'
              f'<span class="mono caption num">binary</span><span class="mono caption num">{size_label(sum(i["size"] or 0 for i in items))}</span></li>')
        w('</ul></details>')
    w('</section>')

    # api
    w('<section id="api"><p class="eyebrow">STEP 04</p><h2>API 경로</h2>'
      f'<p class="sub"><code>curri/server.py</code>에서 읽은 경로 {len(routes)}개예요. 설명은 <a href="DEVELOPMENT.md#api">DEVELOPMENT.md의 API 표</a>에서 가져와요.</p>'
      '<div class="table-wrap"><table><thead><tr><th>메서드</th><th>경로</th><th>역할</th><th>화면에서 호출</th></tr></thead><tbody>')
    for method, path in routes:
        w(f'<tr><td class="mono">{method}</td><td class="mono">{esc(path)}</td><td>{inline(documented.get((method, path), "문서 없음"))}</td><td>{"예" if called(path) else "아니요"}</td></tr>')
    w('</tbody></table></div></section>')

    # data
    users = {}
    for e in edges:
        users.setdefault(e['to'], []).append(e['from'])
    w('<section id="data"><p class="eyebrow">STEP 05</p><h2>데이터</h2><p class="sub">레코드 수는 파일에서 직접 셌어요. 필드 설명은 <a href="../data/README.md">data/README.md</a>에 있어요.</p>'
      '<div class="table-wrap"><table><thead><tr><th>파일</th><th>내용</th><th>레코드</th><th>크기</th><th>쓰는 곳</th></tr></thead><tbody>')
    for f in files:
        if f['path'].startswith('data/') and f['kind'] == 'data':
            used = ', '.join(f'<code>{esc(posixpath.basename(u))}</code>' for u in sorted(users.get(f['path'], [])))
            w(f'<tr><td class="mono"><a href="{href(f["path"])}">{esc(posixpath.basename(f["path"]))}</a></td><td>{inline(f["desc"])}</td>'
              f'<td class="mono">{esc(data_stats(repo, f["path"]))}</td><td class="mono">{size_label(f["size"] or 0)}</td><td>{used or "—"}</td></tr>')
    w('</tbody></table></div></section>')

    # tests
    targets = {}
    for e in edges:
        if e['from'].startswith('tests/'):
            targets.setdefault(e['from'], []).append(e['to'])
    w('<section id="tests"><p class="eyebrow">STEP 06</p><h2>테스트</h2><p class="sub">실행: <code>python3 -m unittest discover -s tests</code>. 브라우저 테스트 방법은 <a href="DEVELOPMENT.md#테스트">DEVELOPMENT.md</a>에 있어요.</p>'
      '<div class="table-wrap"><table><thead><tr><th>파일</th><th>검증 내용</th><th>테스트</th><th>대상</th></tr></thead><tbody>')
    for f in files:
        if f['path'].startswith('tests/') and f['kind'] == 'test':
            count = f'{test_counts[f["path"]]}개' if f['path'] in test_counts else '시나리오'
            tgt = ', '.join(f'<code>{esc(posixpath.basename(t))}</code>' for t in sorted(targets.get(f['path'], [])))
            w(f'<tr><td class="mono"><a href="{href(f["path"])}">{esc(posixpath.basename(f["path"]))}</a></td><td>{inline(f["desc"])}</td><td class="mono">{count}</td><td>{tgt or "—"}</td></tr>')
    w('</tbody></table></div></section>')

    # docs
    w('<section id="docs"><p class="eyebrow">STEP 07</p><h2>문서</h2><p class="sub">역할별 갱신 방법은 <a href="README.md">문서 지도</a>에 있어요.</p><div class="doc-groups">')
    for kind in ('doc-current', 'doc-ref', 'doc-plan', 'doc-guide', 'doc-archive'):
        docs = [f for f in files if f['kind'] == kind and f['path'].endswith(('.md', '.html', '.json'))]
        if docs:
            w(f'<div class="doc-group"><h3>{esc(kinds[kind])} <span class="mono caption">{len(docs)}</span></h3><ul>')
            for f in docs:
                w(f'<li><a class="mono" href="{href(f["path"])}">{esc(f["path"])}</a><p class="caption">{inline(f["desc"])}</p></li>')
            w('</ul></div>')
    w('</div></section>')
    w('<footer class="foot caption">이 파일은 <code>tools/build_repo_map.py</code>가 만들어요. 직접 고치지 말고 설명은 <code>docs/repo-map.json</code>, 상태는 <code>docs/STATUS.md</code>에서 고친 뒤 다시 생성해요.</footer></main>')
    graph = {'nodes': {k: {'label': v['label'], 'desc': v['desc'], 'layer': v['layer']} for k, v in sorted(nodes.items())}, 'edges': edges}
    w('<script type="application/json" id="graph">' + json.dumps(graph, ensure_ascii=False, sort_keys=True).replace('</', '<\\/') + '</script>')
    w(SCRIPT)
    w('</body></html>\n')
    return '\n'.join(p)


HEAD = '''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>3분커리 저장소 지도</title>
<meta name="description" content="3분커리 저장소의 파일 구성, 모듈 관계, API, 데이터, 테스트와 현재 개발 현황(자동 생성)">
<style>
/* Tokens copied from DESIGN.md. Change DESIGN.md first. */
:root{--paper:#FBFBF7;--surface:#FFFFFF;--surface-muted:#F1F4F2;--line:#E1E6E3;--line-strong:#B9C4C1;--ink-900:#12292D;--ink-700:#34474B;--ink-500:#5B6E72;--ink-400:#8A9A9D;--brand:#0A5C66;--brand-ink:#083D44;--brand-50:#E5F0EF;--danger:#B42318;
--font-sans:"Pretendard Variable",Pretendard,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif;--font-mono:"SF Mono",ui-monospace,Menlo,Consolas,"D2Coding",monospace;
--r-sm:6px;--r-md:10px;--r-lg:14px;--r-full:999px;--ease-standard:cubic-bezier(0.4,0,0.2,1);--dur-fast:120ms;--gutter:40px;color-scheme:light}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink-700);font-family:var(--font-sans);font-size:15px;line-height:24px;letter-spacing:-.01em;word-break:keep-all;overflow-wrap:break-word}
h1,h2,h3,p,ul,ol,dl,dd{margin:0}h1,h2,h3{color:var(--ink-900);font-weight:700}
h1{font-size:30px;line-height:40px;letter-spacing:-.02em;margin-bottom:12px}h2{font-size:22px;line-height:32px;letter-spacing:-.015em;margin-bottom:8px}h3{font-size:17px;line-height:26px;font-weight:650;margin:32px 0 12px}
a{color:var(--brand);text-underline-offset:3px}:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
code{font-family:var(--font-mono);font-size:.88em;background:var(--surface-muted);padding:1px 5px;border-radius:4px;letter-spacing:0}
.mono{font-family:var(--font-mono);font-variant-numeric:tabular-nums;letter-spacing:0}.strong{font-weight:600;color:var(--ink-900)}
.caption{font-size:13px;line-height:20px;color:var(--ink-500)}.sub{color:var(--ink-500);max-width:42rem;margin-bottom:24px}
.eyebrow{font-size:12px;line-height:16px;font-weight:600;letter-spacing:.04em;color:var(--brand);margin-bottom:8px}
.wrap{max-width:1120px;margin:0 auto;padding:0 var(--gutter)}
.top{background:var(--surface);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.top-in{display:flex;align-items:center;gap:32px;height:64px}
.brand{display:flex;align-items:center;gap:8px;white-space:nowrap;color:var(--ink-900);font-weight:700;text-decoration:none}
.mark{display:inline-grid;place-items:center;width:24px;height:24px;border-radius:var(--r-sm);background:var(--brand);color:#fff;font-family:var(--font-mono);font-size:13px}
.brand-sub{color:var(--ink-500);font-weight:400}
nav{display:flex;gap:20px;overflow-x:auto;font-size:14px}nav a{color:var(--ink-700);text-decoration:none;white-space:nowrap}nav a:hover{color:var(--ink-900)}
main{padding-top:40px;padding-bottom:72px}.lede{font-size:17px;line-height:28px;max-width:42rem;margin-bottom:24px}
.stats{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border:1px solid var(--line);border-radius:var(--r-md);background:var(--surface)}
.stats div{padding:16px 20px;border-left:1px solid var(--line)}.stats div:first-child{border-left:0}
.stats dt{font-size:13px;color:var(--ink-500)}.stats dd{font-size:22px;line-height:32px;font-weight:700;color:var(--ink-900)}.stats dd .mono{margin-right:2px}
section{margin-top:72px;scroll-margin-top:80px}
.summary{padding-left:20px;max-width:42rem}.summary li{margin:6px 0}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:var(--r-md);background:var(--surface)}
table{width:100%;border-collapse:collapse;font-size:14px;line-height:22px}th{text-align:left;font-size:12px;font-weight:600;color:var(--ink-500);background:var(--surface-muted);letter-spacing:.02em}
th,td{padding:12px 16px;border-bottom:1px solid var(--line);vertical-align:top}tr:last-child td{border-bottom:0}
.chip{display:inline-block;font-size:12px;line-height:16px;font-weight:600;padding:2px 8px;border-radius:var(--r-full);white-space:nowrap;vertical-align:1px}
.chip-done{background:var(--brand-50);color:var(--brand-ink)}.chip-doing{background:var(--surface);color:var(--brand);box-shadow:inset 0 0 0 1px var(--brand)}
.chip-todo{background:var(--surface-muted);color:var(--ink-700)}.chip-hold{background:var(--surface-muted);color:var(--ink-500)}
.todo,.log{list-style:none;padding:0;border-top:1px solid var(--line)}.todo li,.log li{display:grid;grid-template-columns:32px 1fr;gap:12px;padding:12px 0;border-bottom:1px solid var(--line)}
.log li{grid-template-columns:1fr}.todo-n{font-weight:600;color:var(--brand)}
.toggle{display:inline-flex;gap:8px;align-items:center;font-size:14px;margin-bottom:12px;cursor:pointer}.toggle input{accent-color:var(--brand);width:16px;height:16px}
.diagram{position:relative;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:32px;padding:20px;border:1px solid var(--line);border-radius:var(--r-lg);background:var(--surface)}
.edges{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
.edges path{fill:none;stroke:var(--line-strong);stroke-width:1.25;transition:stroke var(--dur-fast) var(--ease-standard),opacity var(--dur-fast) var(--ease-standard)}
.edges path.on{stroke:var(--brand);stroke-width:2}.edges path.off{opacity:.12}
.col{display:flex;flex-direction:column;gap:8px;position:relative;z-index:1}.col-head{display:flex;flex-direction:column;margin-bottom:4px}.col-head span:first-child{font-size:12px;font-weight:600;letter-spacing:.04em;color:var(--brand)}
.node{display:flex;flex-direction:column;gap:2px;text-align:left;font:inherit;background:var(--surface);border:1px solid var(--line);border-radius:var(--r-sm);padding:8px 10px;cursor:pointer;color:var(--ink-700);transition:border-color var(--dur-fast) var(--ease-standard),background var(--dur-fast) var(--ease-standard),opacity var(--dur-fast) var(--ease-standard)}
.node:hover{border-color:var(--line-strong)}.node.virtual{border-style:dashed}
.node-name{font-size:12px;line-height:16px;font-weight:600;color:var(--ink-900);overflow-wrap:anywhere}.node-desc{font-size:12px;line-height:16px;color:var(--ink-500);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.node.sel{border-color:var(--brand);background:var(--brand-50)}.node.rel{border-color:var(--brand)}.node.dim{opacity:.4}
.detail{margin-top:16px;padding:16px 20px;border:1px solid var(--line);border-radius:var(--r-md);background:var(--surface-muted);font-size:14px}
.detail h3{margin:0 0 4px}.detail ul{margin:4px 0 0;padding-left:18px}.detail .cols{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:12px}
.legend{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.kind{display:inline-block;font-size:12px;line-height:16px;padding:2px 6px;border-radius:4px;background:var(--surface-muted);color:var(--ink-700);white-space:nowrap}
.kind-code,.kind-ui{background:var(--brand-50);color:var(--brand-ink)}.kind-doc-current{background:var(--brand);color:#fff}.kind-generated{background:var(--surface);color:var(--ink-500);box-shadow:inset 0 0 0 1px var(--line-strong)}
.filter{width:100%;max-width:420px;height:44px;padding:0 12px;border:1px solid var(--line);border-radius:var(--r-sm);background:var(--surface);font:inherit;margin-bottom:16px}.filter:hover{border-color:var(--line-strong)}
.dir{border:1px solid var(--line);border-radius:var(--r-md);background:var(--surface);margin-bottom:12px}
.dir summary{display:grid;grid-template-columns:200px 1fr auto;gap:16px;align-items:baseline;padding:12px 16px;cursor:pointer}
.dir-name{font-weight:600;color:var(--ink-900)}.dir-desc{font-size:14px;color:var(--ink-700)}.dir[open] summary{border-bottom:1px solid var(--line)}
.rows{list-style:none;padding:0}.row{display:grid;grid-template-columns:200px 84px 1fr 88px 72px;gap:12px;align-items:baseline;padding:8px 16px;border-bottom:1px solid var(--line);font-size:14px}.row:last-child{border-bottom:0}
.row-name{color:var(--ink-900);font-size:13px;overflow-wrap:anywhere}.row .kind{justify-self:start}.num{text-align:right}
.doc-groups{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}.doc-group{border:1px solid var(--line);border-radius:var(--r-md);background:var(--surface);padding:20px}
.doc-group h3{margin:0 0 8px}.doc-group ul{list-style:none;padding:0}.doc-group li{padding:8px 0;border-top:1px solid var(--line)}.doc-group a{font-size:13px}
.foot{margin-top:72px;padding-top:20px;border-top:1px solid var(--line)}
@media(max-width:1250px){.wrap{--gutter:40px}}
@media(max-width:960px){.diagram{grid-template-columns:1fr;gap:20px}.edges{display:none}.row{grid-template-columns:1fr auto;}.row .row-desc{grid-column:1/-1}.row .num{display:none}.dir summary{grid-template-columns:1fr}}
@media(max-width:850px){.wrap{--gutter:24px}.stats{grid-template-columns:repeat(3,minmax(0,1fr))}.stats div:nth-child(4){border-left:0}.stats div:nth-child(n+4){border-top:1px solid var(--line)}.detail .cols{grid-template-columns:1fr}.top-in{gap:20px}}
@media(max-width:620px){.wrap{--gutter:16px}h1{font-size:26px;line-height:36px}main{padding-top:24px}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}.stats div{border-left:0;border-top:1px solid var(--line)}.stats div:first-child,.stats div:nth-child(2){border-top:0}.stats div:nth-child(even){border-left:1px solid var(--line)}.brand-sub{display:none}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body>'''

SCRIPT = '''<script>
(() => {
  const graph = JSON.parse(document.getElementById('graph').textContent);
  const board = document.getElementById('diagram-board'), svg = document.getElementById('edges');
  const detail = document.getElementById('detail'), support = document.getElementById('show-support');
  const nodes = [...board.querySelectorAll('.node')], byId = Object.fromEntries(nodes.map(n => [n.dataset.id, n]));
  const order = Object.fromEntries([...board.querySelectorAll('.col')].map((c, i) => [c.dataset.layer, i]));
  let selected = null;
  const isSupport = id => graph.nodes[id] && graph.nodes[id].layer === 'support';
  const visible = e => byId[e.from] && byId[e.to] && (support.checked || selected && (e.from === selected || e.to === selected) || !(isSupport(e.from) || isSupport(e.to)));
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function draw() {
    if (getComputedStyle(svg).display === 'none') return;
    const box = board.getBoundingClientRect();
    svg.setAttribute('viewBox', `0 0 ${box.width} ${box.height}`);
    svg.innerHTML = graph.edges.filter(visible).map(e => {
      const a = byId[e.from].getBoundingClientRect(), b = byId[e.to].getBoundingClientRect();
      const ca = order[graph.nodes[e.from].layer], cb = order[graph.nodes[e.to].layer];
      const ay = a.top + a.height / 2 - box.top, by = b.top + b.height / 2 - box.top;
      let d;
      if (ca === cb) { const x = a.right - box.left, x2 = b.right - box.left, bend = Math.max(x, x2) + 18; d = `M${x} ${ay} C${bend} ${ay} ${bend} ${by} ${x2} ${by}`; }
      else { const fwd = ca < cb, x = (fwd ? a.right : a.left) - box.left, x2 = (fwd ? b.left : b.right) - box.left, m = (x + x2) / 2; d = `M${x} ${ay} C${m} ${ay} ${m} ${by} ${x2} ${by}`; }
      const cls = !selected ? '' : (e.from === selected || e.to === selected ? 'on' : 'off');
      return `<path class="${cls}" d="${d}"><title>${esc(e.from)} → ${esc(e.to)} (${esc(e.label)})</title></path>`;
    }).join('');
  }
  function select(id) {
    selected = selected === id ? null : id;
    const related = new Set();
    graph.edges.forEach(e => { if (e.from === selected) related.add(e.to); if (e.to === selected) related.add(e.from); });
    nodes.forEach(n => { n.classList.toggle('sel', n.dataset.id === selected); n.classList.toggle('rel', related.has(n.dataset.id)); n.classList.toggle('dim', !!selected && n.dataset.id !== selected && !related.has(n.dataset.id)); n.setAttribute('aria-pressed', n.dataset.id === selected); });
    if (!selected) { detail.innerHTML = '<p class="caption">상자를 하나 고르면 여기에 연결이 나와요.</p>'; draw(); return; }
    const out = graph.edges.filter(e => e.from === selected), inn = graph.edges.filter(e => e.to === selected);
    const list = (items, key) => items.length ? '<ul>' + items.map(e => `<li><code>${esc(e[key])}</code> <span class="caption">${esc(e.label)}</span></li>`).join('') + '</ul>' : '<p class="caption">없음</p>';
    detail.innerHTML = `<h3 class="mono">${esc(selected)}</h3><p>${esc(graph.nodes[selected].desc)}</p><div class="cols"><div><p class="strong">이 파일이 쓰는 것 <span class="mono caption">${out.length}</span></p>${list(out, 'to')}</div><div><p class="strong">이 파일을 쓰는 곳 <span class="mono caption">${inn.length}</span></p>${list(inn, 'from')}</div></div>`;
    draw();
  }
  nodes.forEach(n => n.addEventListener('click', () => select(n.dataset.id)));
  support.addEventListener('change', draw);
  addEventListener('resize', draw);
  if (document.fonts) document.fonts.ready.then(draw);
  draw();
  const filter = document.getElementById('file-filter');
  filter.addEventListener('input', () => {
    const q = filter.value.trim().toLowerCase();
    document.querySelectorAll('.dir').forEach(dir => {
      let shown = 0;
      dir.querySelectorAll('.row').forEach(row => { const hit = !q || row.dataset.search.includes(q); row.hidden = !hit; shown += hit; });
      dir.hidden = !shown; if (q && shown) dir.open = true;
    });
  });
})();
</script>'''


def main():
    parser = argparse.ArgumentParser(description='3분커리 저장소 지도(docs/repo-map.html) 생성·검사')
    parser.add_argument('--staged', action='store_true', help='작업 트리 대신 git 인덱스(다음 커밋 내용)를 기준으로 해요')
    parser.add_argument('--check', action='store_true', help='파일을 쓰지 않고 최신 여부와 문서 규칙만 검사해요')
    args = parser.parse_args()
    repo = Repo(args.staged)
    spec_text = repo.text(SPEC)
    if spec_text is None:
        sys.exit(f'{SPEC}가 없어요.')
    spec = json.loads(spec_text)
    if OUT not in repo.paths:
        repo.paths = sorted(repo.paths + [OUT])
    output = build(repo, spec)
    problems = collect_problems(repo, spec)
    warnings = []
    if args.staged:
        more, warnings = staged_change_problems()
        problems += more
    if args.check:
        current = repo.text(OUT)
        if current != output:
            problems.insert(0, f'{OUT}가 최신이 아니에요 → python3 tools/build_repo_map.py{" --staged" if args.staged else ""} 실행 후 스테이징하세요')
    else:
        target = ROOT / OUT
        if not target.exists() or target.read_text(encoding='utf-8') != output:
            target.write_text(output, encoding='utf-8')
            print(f'{OUT}를 다시 만들었어요.')
        else:
            print(f'{OUT}는 이미 최신이에요.')
    for w in warnings:
        print('경고: ' + w, file=sys.stderr)
    for p in problems:
        print('문제: ' + p, file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
