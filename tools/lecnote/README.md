# lecnote: 질문하면 자라는 렉처노트

개발하다 궁금했던 것을 강의 노트처럼 쌓아 두고, 브라우저에서 읽으면서 바로 챗봇(Claude)에게 묻는 도구다.

- 왼쪽: 스크롤해도 따라오는 목차(강의와 세부 주제). 지금 읽는 곳이 강조된다.
- 가운데: 노트 본문.
- 오른쪽: 질문 창. **"노트에 반영"을 켠 질문만** 노트를 고치고, 고친 내용은 되돌릴 수 있다.

파이썬 기본 기능만 쓴다(설치할 것 없음). 챗봇은 이 컴퓨터에 로그인된 Claude Code CLI(`claude`)를 부른다. API 키는 필요 없고, 로그인한 요금제의 사용량을 쓴다.

## 실행

```bash
python3 tools/lecnote serve          # http://127.0.0.1:8010 (Codespaces에서는 포트 탭의 8010)
```

끄려면 `Ctrl+C`. 노트 DB는 기본으로 `.local/lecnote/notes.sqlite`에 생긴다(`--db`로 변경). `.local/`은 Git에 올라가지 않으므로 노트 내용은 나만 본다.

## 명령

모든 명령 앞에 `--db 경로`를 붙일 수 있다.

| 명령 | 하는 일 |
| --- | --- |
| `serve [--port 8010] [--project .]` | 서버를 켠다. `--project`는 챗봇이 읽어 볼 수 있는 저장소 폴더 |
| `list` | 강의와 세부 주제 목록(id 포함) |
| `show ID` | 세부 주제 본문 HTML 출력 |
| `add-lecture --slug S --title T [--short-title] [--summary]` | 새 강의 |
| `add-lesson --lecture S --title T --body 파일\|-` | 강의 끝에 세부 주제 추가 |
| `update-lesson ID [--title T] [--body 파일\|-]` | 세부 주제 수정 |
| `delete-lesson ID` | 세부 주제 삭제 |
| `undo [묶음]` | 마지막 변경(또는 지정한 묶음)을 되돌린다 |
| `import-html 폴더` | 예전 HTML 노트 폴더를 빈 DB로 옮긴다 |

터미널에서 노트를 바꾸면 열려 있는 브라우저 화면도 1초 안에 따라 바뀐다. 코딩 에이전트(Claude Code, Codex 등)가 노트를 추가할 때는 이 명령을 쓴다.

```bash
python3 tools/lecnote add-lesson --lecture git --title "rebase가 뭔가요?" --body - <<'HTML'
<p class="q">"rebase가 뭐야?"</p>
<div class="key"><b>핵심 한 줄</b> …</div>
HTML
```

## 설정: `config.json`

DB와 같은 폴더의 `config.json`(처음 실행할 때 자동 생성)에 저장소마다 달라지는 것을 적는다.

| 키 | 뜻 | 기본값 |
| --- | --- | --- |
| `course_title`, `tagline` | 화면에 보이는 노트 이름과 소개 | 렉처노트 |
| `project_prompt` | 챗봇에게 주는 이 프로젝트 소개와 추가 지시 | 없음 |
| `model` | 챗봇 모델 | `sonnet` |
| `tools` | 챗봇이 쓸 수 있는 도구 | `["Read", "Grep", "Glob"]` (읽기 전용) |
| `deny_read` | 챗봇이 읽지 못하게 막는 경로 | `["./.local/**", "./.env", "./.env.*"]` |
| `timeout_seconds` | 답변 제한 시간 | 300 |

## 구조

```
cli.py       명령줄
store.py     SQLite: 강의·세부 주제·수정 이력·채팅. 모든 쓰기가 지나가는 곳
server.py    화면과 API (ThreadingHTTPServer)
chat.py      챗봇 연결부(Provider)와 프롬프트
sanitize.py  챗봇이 쓴 HTML에서 허용한 태그만 남긴다
importer.py  예전 HTML 노트 가져오기
static/      화면(app.js, style.css)
tests/       python3 -m unittest discover tools/lecnote/tests
```

지켜지는 약속:

- 챗봇은 파일이나 DB를 직접 만지지 않는다. "무엇을 어떻게 고칠지"만 돌려주고, 서버가 검사한 뒤 한 번에 적용한다. 하나라도 잘못되면 아무것도 바뀌지 않는다.
- "노트에 반영"이 꺼진 질문은 어떤 경우에도 노트를 바꾸지 않는다. 챗봇은 삭제를 할 수 없다.
- 모든 변경은 `revisions` 표에 전·후 내용이 남아 되돌릴 수 있다.
- 서버는 127.0.0.1에만 열리고, 쓰기 요청은 이 화면에서 보낸 것만 받는다.
- 브라우저를 열 때마다 새 대화가 시작된다. 한 대화 안에서는 앞 질문을 기억한다(Claude 세션을 이어 씀). 대화 기록은 DB의 `chats`, `messages`에 남는다.

## 다른 저장소에서 쓰기

1. 이 `lecnote/` 폴더를 통째로 복사한다(폴더 이름은 `lecnote` 그대로).
2. 그 저장소 루트에서 `python3 <복사한 위치>/lecnote serve`를 실행한다.
3. 생긴 `.local/lecnote/config.json`에 노트 이름과 `project_prompt`를 적는다. `.local/`을 `.gitignore`에 넣는다.

## 챗봇을 바꾸려면

`chat.py`의 `ClaudeCliProvider`와 같은 모양의 클래스를 만든다. `ask(prompt, system, session_id, apply)`가 `('delta', 글자)`, `('status', 안내)`, `('done', {answer, edits, session_id})`, `('error', 메시지)`를 차례로 내면 된다. Claude API나 다른 모델로 옮길 때 이 부분만 바꾼다.
