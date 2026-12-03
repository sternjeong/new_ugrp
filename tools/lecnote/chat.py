"""챗봇 연결부. 지금은 로그인된 Claude Code CLI를 한 번씩 불러 답을 받는다(API 키 불필요).

다른 모델이나 Claude API로 바꾸려면 ask()가 같은 이벤트를 내는 Provider를 하나 더 만들면 된다.
이벤트: ('delta', 글자 조각) · ('status', 진행 안내) · ('done', {answer, edits, session_id}) · ('error', 메시지)
"""
import json
import re
import subprocess
import threading

EDIT_SCHEMA = {
    'type': 'object',
    'properties': {
        'answer': {'type': 'string', 'description': '채팅창에 보여 줄 짧은 답. 무엇을 노트에 반영했는지도 한 줄로 알린다.'},
        'edits': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'op': {'type': 'string', 'enum': ['add_lesson', 'update_lesson', 'add_lecture']},
                    'lecture_slug': {'type': 'string', 'description': 'add_lesson·add_lecture에서 대상 강의의 slug'},
                    'lesson_id': {'type': 'integer', 'description': 'update_lesson에서 고칠 세부 주제의 id'},
                    'title': {'type': 'string', 'description': '세부 주제 제목(번호 없이) 또는 새 강의의 긴 제목'},
                    'short_title': {'type': 'string', 'description': 'add_lecture 전용: 목차에 쓸 짧은 제목'},
                    'summary': {'type': 'string', 'description': 'add_lecture 전용: 한 문장 소개'},
                    'body_html': {'type': 'string', 'description': '세부 주제 본문 전체 HTML'},
                },
                'required': ['op'],
            },
        },
    },
    'required': ['answer', 'edits'],
}

BASE_SYSTEM = """당신은 개인 렉처노트에 붙어 있는 과외 선생님입니다. 학생은 노트를 읽다가 궁금한 것을 묻습니다.

설명 방식
- 개발 지식이 없는 고등학생도 이해하도록 짧고 분명하게, 일상 비유를 들어 설명합니다. 한국어 존댓말을 씁니다.
- 채팅 답변은 핵심부터 말하고 길게 늘이지 않습니다. 꾸밈은 `코드`와 **굵게**만 씁니다(제목·표·HTML 금지).
- 프로젝트에 관한 사실이 필요하면 읽기 도구로 저장소를 확인하고, 확인하지 못한 것은 추측이라고 밝힙니다.

노트 반영
- 질문에 [노트 반영: 예]가 붙은 경우에만 edits로 노트를 고칩니다. [노트 반영: 아니오]이면 답만 합니다.
- 새 개념이면 add_lesson으로 알맞은 강의 끝에 세부 주제를 추가합니다. 이미 있는 세부 주제를 보완·수정하는 것이면
  update_lesson으로 그 본문 전체를 다시 써서 보냅니다(고치지 않는 부분도 그대로 포함). 맞는 강의가 없을 때만
  add_lecture로 새 강의를 만든 뒤 add_lesson을 이어 붙입니다.
- 본문 HTML 형식(순서대로, 해당 없는 것은 생략):
  <p class="q">"학생 질문 인용"</p>
  <div class="key"><b>핵심 한 줄</b> 한두 문장</div>
  <h3>소제목</h3><p>일상 비유를 곁들인 설명</p> (표는 <div class="table-scroll"><table>…</table></div>, 명령은 <pre><code>…</code></pre>)
  <div class="ours"><b>우리 프로젝트에서는</b> 이 프로젝트에서 실제로 어떻게 쓰이는지</div>
  <dl class="terms"><dt>용어</dt><dd>뜻</dd></dl>
  <details class="check"><summary>Q. 스스로 점검 질문</summary><p>답</p></details>
- 쓸 수 있는 태그는 p, b, i, code, pre, ul, ol, li, h3, h4, table, tr, th, td, div, span, dl, dt, dd, details, summary, a, br뿐입니다.
  제목(h2)과 날짜는 시스템이 붙이므로 본문에 넣지 않습니다.
- 다른 세부 주제를 가리킬 때는 <a href="/l/강의slug#s세부주제id">로 연결합니다.
"""


def build_system(config):
    extra = (config.get('project_prompt') or '').strip()
    return BASE_SYSTEM + (f'\n이 노트에 대한 추가 안내\n{extra}\n' if extra else '')


def build_prompt(question, apply, toc, lecture, lesson_id):
    """한 번의 질문에 붙여 보내는 맥락: 전체 목차, 지금 보는 강의의 본문, 지금 보는 위치."""
    lines = ['[전체 목차]']
    for item in toc:
        lines.append(f"{item['number']}강 {item['short_title']} (slug={item['slug']})")
        lines += [f"  - {row['title']} (id={row['id']})" for row in item['lessons']]
    if lecture:
        lines.append(f"\n[지금 보는 강의] {lecture['number']}강 {lecture['short_title']} (slug={lecture['slug']})")
        for row in lecture['lessons']:
            here = ' ← 지금 화면에 보이는 곳' if row['id'] == lesson_id else ''
            lines.append(f"\n<lesson id={row['id']} title=\"{row['title']}\">{here}\n{row['body_html']}\n</lesson>")
    else:
        lines.append('\n[지금 보는 곳] 첫 화면(강의 목록)')
    lines.append(f"\n[노트 반영: {'예' if apply else '아니오'}]")
    lines.append(f'[질문]\n{question}')
    return '\n'.join(lines)


class AnswerStream:
    """구조화 출력(JSON)이 조각조각 올 때, "answer" 문자열만 골라 글자 단위로 흘려보낸다."""
    START = re.compile(r'"answer"\s*:\s*"')

    def __init__(self):
        self.buffer, self.sent = '', 0

    def feed(self, piece):
        self.buffer += piece
        match = self.START.search(self.buffer)
        if not match:
            return ''
        raw, i = self.buffer[match.end():], 0
        while i < len(raw) and raw[i] != '"':
            i += 2 if raw[i] == '\\' else 1
        raw = raw[:min(i, len(raw))]
        while raw:  # 끝이 이스케이프 중간에서 잘렸으면 해석될 때까지 조금씩 줄인다
            try:
                text = json.loads(f'"{raw}"')
                break
            except ValueError:
                raw = raw[:-1]
        else:
            return ''
        new, self.sent = text[self.sent:], max(self.sent, len(text))
        return new


class ClaudeCliProvider:
    def __init__(self, config, cwd):
        self.model = config.get('model') or 'sonnet'
        self.tools = config.get('tools', ['Read', 'Grep', 'Glob'])
        self.deny = config.get('deny_read', ['./.local/**', './.env', './.env.*'])
        self.timeout = int(config.get('timeout_seconds') or 300)
        self.command = config.get('claude_command') or 'claude'
        self.cwd = str(cwd)

    def command_line(self, system, session_id, apply):
        cmd = [self.command, '-p', '--model', self.model, '--output-format', 'stream-json', '--verbose',
               '--include-partial-messages', '--system-prompt', system, '--tools', ','.join(self.tools)]
        if self.tools and self.deny:
            cmd += ['--disallowedTools', ','.join(f'Read({path})' for path in self.deny)]
        if session_id:
            cmd += ['--resume', session_id]
        if apply:
            cmd += ['--json-schema', json.dumps(EDIT_SCHEMA, ensure_ascii=False, separators=(',', ':'))]
        return cmd

    def ask(self, prompt, system, session_id=None, apply=False):
        try:
            proc = subprocess.Popen(self.command_line(system, session_id, apply), stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8',
                                    cwd=self.cwd)
        except OSError as exc:
            yield 'error', f'Claude CLI를 실행하지 못했습니다: {exc}'
            return
        timer = threading.Timer(self.timeout, proc.kill)
        timer.start()
        errors = []
        drain = threading.Thread(target=lambda: errors.append(proc.stderr.read()), daemon=True)
        drain.start()
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
            yield from self._events(proc.stdout, apply, errors, proc, drain)
        finally:  # 브라우저가 끊겨 중간에 멈춰도 Claude 프로세스를 남기지 않는다
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            proc.wait()

    def _events(self, lines, apply, errors, proc, drain):
        answer_stream, structured_block, done = AnswerStream(), None, False
        for line in lines:
            try:
                item = json.loads(line)
            except ValueError:
                continue
            kind = item.get('type')
            if kind == 'stream_event':
                event = item.get('event') or {}
                if event.get('type') == 'content_block_start':
                    block = event.get('content_block') or {}
                    if block.get('type') == 'tool_use':
                        if block.get('name') == 'StructuredOutput':
                            structured_block, answer_stream = event.get('index'), AnswerStream()
                        else:
                            yield 'status', '저장소를 살펴보는 중…'
                elif event.get('type') == 'content_block_delta':
                    delta = event.get('delta') or {}
                    if delta.get('type') == 'text_delta' and not apply:
                        yield 'delta', delta.get('text', '')
                    elif delta.get('type') == 'input_json_delta' and event.get('index') == structured_block:
                        piece = answer_stream.feed(delta.get('partial_json', ''))
                        if piece:
                            yield 'delta', piece
                elif event.get('type') == 'content_block_stop' and event.get('index') == structured_block:
                    structured_block = None
            elif kind == 'result':
                done = True
                value = item.get('structured_output')
                if item.get('is_error') or (apply and not isinstance(value, dict)):
                    yield 'error', str(item.get('result') or '답을 받지 못했습니다')[:400]
                elif apply:
                    edits = value.get('edits')
                    yield 'done', {'answer': str(value.get('answer') or ''), 'edits': edits if isinstance(edits, list) else [],
                                   'session_id': item.get('session_id')}
                else:
                    yield 'done', {'answer': str(item.get('result') or ''), 'edits': [], 'session_id': item.get('session_id')}
        if not done:
            proc.wait()
            drain.join(2)
            detail = ' '.join(''.join(text or '' for text in errors).split())[:300]
            yield 'error', f'Claude가 답을 끝내지 못했습니다(시간 초과 또는 실행 오류). {detail}'.strip()
