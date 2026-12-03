// 렉처노트 화면: 왼쪽 목차, 가운데 본문, 오른쪽 질문 창. 페이지를 새로 받지 않고 내용만 갈아 끼운다.
(() => {
  const $ = (id) => document.getElementById(id);
  const side = $('side'), main = $('main'), log = $('chatLog');
  const state = { course: {}, lectures: [], lecture: null, activeLesson: null, version: null, chatId: null,
                  busy: false, opened: new Set() };

  const el = (tag, attrs = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === 'class') node.className = value;
      else if (key === 'html') node.innerHTML = value;  // 본문 HTML은 서버가 걸러서 저장한 것만 온다
      else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value);
    }
    for (const child of children) node.append(child);
    return node;
  };
  const getJson = async (url) => {
    const response = await fetch(url);
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || '불러오지 못했습니다');
    return response.json();
  };
  const post = (url, body) => fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Lecnote': '1' }, body: JSON.stringify(body) });
  const slugFromPath = () => (location.pathname.match(/^\/l\/([^/]+)/) || [])[1] || null;
  const label = (lecture) => `${lecture.number}강 · ${lecture.short_title}`;

  // ---------- 왼쪽 목차 ----------
  function renderSide() {
    const current = state.lecture && state.lecture.slug;
    side.replaceChildren(el('a', { class: 'home', href: '/' }, state.course.title));
    for (const lecture of state.lectures) {
      const open = lecture.slug === current || state.opened.has(lecture.slug);
      const box = el('div', { class: `lec${lecture.slug === current ? ' current' : ''}${open ? ' open' : ''}` });
      const fold = el('button', { class: 'fold', type: 'button', 'aria-expanded': String(open),
        'aria-label': `${label(lecture)} 세부 주제 ${open ? '접기' : '펼치기'}`,
        onclick: () => {
          const now = !box.classList.contains('open');
          box.classList.toggle('open', now);
          fold.textContent = now ? '▾' : '▸';
          fold.setAttribute('aria-expanded', String(now));
          if (now) state.opened.add(lecture.slug); else state.opened.delete(lecture.slug);
        } }, open ? '▾' : '▸');
      box.append(el('div', { class: 'lec-row' }, el('a', { href: `/l/${lecture.slug}` }, label(lecture)), fold));
      const list = el('ol');
      lecture.lessons.forEach((lesson, i) => list.append(el('li', {},
        el('a', { href: `/l/${lecture.slug}#s${lesson.id}`, 'data-lesson': lesson.id }, `${i + 1}. ${lesson.title}`))));
      box.append(list);
      side.append(box);
    }
    markActive();
  }

  function markActive() {
    let active = null;
    for (const section of main.querySelectorAll('section.lesson')) {
      if (section.getBoundingClientRect().top <= 140) active = section;
    }
    const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
    const sections = main.querySelectorAll('section.lesson');
    if (atBottom && sections.length) active = sections[sections.length - 1];
    state.activeLesson = active ? Number(active.dataset.lesson) : null;
    for (const link of side.querySelectorAll('a[data-lesson]')) {
      const on = state.lecture && Number(link.dataset.lesson) === state.activeLesson;
      if (on !== link.classList.contains('active')) {
        link.classList.toggle('active', on);
        if (on) link.scrollIntoView({ block: 'nearest' });
      }
    }
    const where = $('chatWhere');
    if (!state.lecture) where.textContent = '보는 곳: 강의 목록';
    else {
      const lesson = state.lecture.lessons.find((row) => row.id === state.activeLesson);
      where.textContent = `보는 곳: ${label(state.lecture)}${lesson ? ' › ' + lesson.title : ''}`;
    }
  }

  // ---------- 가운데 본문 ----------
  function renderHome() {
    document.title = state.course.title;
    const cards = el('div', { class: 'cards' });
    for (const lecture of state.lectures) {
      const list = el('ul');
      lecture.lessons.forEach((lesson) => list.append(el('li', {}, lesson.title)));
      cards.append(el('div', { class: 'card' }, el('h3', {}, el('a', { href: `/l/${lecture.slug}` }, label(lecture))), list));
    }
    const byDate = new Map();
    for (const lecture of state.lectures) for (const lesson of lecture.lessons) {
      if (!byDate.has(lesson.date)) byDate.set(lesson.date, []);
      byDate.get(lesson.date).push([lecture, lesson]);
    }
    const dated = el('div');
    for (const date of [...byDate.keys()].sort().reverse()) {
      const list = el('ul', { class: 'bydate' });
      for (const [lecture, lesson] of byDate.get(date)) {
        list.append(el('li', {}, el('a', { href: `/l/${lecture.slug}#s${lesson.id}` }, lesson.title), ` · ${lecture.short_title}`));
      }
      dated.append(el('p', {}, el('b', {}, date)), list);
    }
    main.replaceChildren(
      el('header', { class: 'course' }, el('div', { class: 'label' }, 'LECTURE NOTES · 나만 보는 노트'),
        el('h1', {}, state.course.title), el('p', {}, state.course.tagline)),
      el('h3', {}, '주제별로 보기'), cards, el('h3', {}, '날짜별로 보기'), dated);
    if (!state.lectures.length) main.append(el('p', { class: 'loading' }, '아직 강의가 없습니다. 오른쪽 질문 창에서 "노트에 반영"을 켜고 물어보면 첫 강의가 생깁니다.'));
  }

  // 보완·수정한 날짜를 한 줄 안에 짧게: 최근 3번만 보이고, 나머지는 "외 N번"으로 줄인다(전체는 마우스를 올리면 보인다).
  function editedNote(lesson) {
    const days = lesson.edited || [];
    if (!days.length) return [];
    const short = (day) => (day.slice(0, 4) === lesson.date.slice(0, 4) ? day.slice(5) : day);
    const shown = days.slice(-3).map(short).join(', ');
    const more = days.length > 3 ? ` 외 ${days.length - 3}번` : '';
    return [el('span', { class: 'edited', title: `수정한 날: ${days.join(', ')}` }, `· 수정 ${shown}${more}`)];
  }

  function renderLecture() {
    const lecture = state.lecture;
    document.title = `${label(lecture)} · ${state.course.title}`;
    const nodes = [el('header', { class: 'course' },
      el('div', { class: 'label' }, `${state.course.title} · 제${lecture.number}강`),
      el('h1', {}, lecture.title), el('p', {}, lecture.summary))];
    lecture.lessons.forEach((lesson, i) => {
      nodes.push(el('section', { class: 'lesson', id: `s${lesson.id}`, 'data-lesson': lesson.id },
        el('h2', {}, `${i + 1}. ${lesson.title}`),
        el('div', { class: 'meta' }, el('span', { class: 'date' }, lesson.date), ` ${lesson.origin}`, ...editedNote(lesson)),
        el('div', { class: 'body', html: lesson.body_html })));
    });
    const index = state.lectures.findIndex((row) => row.slug === lecture.slug);
    const prev = state.lectures[index - 1], next = state.lectures[index + 1];
    nodes.push(el('nav', { class: 'pager' },
      prev ? el('a', { href: `/l/${prev.slug}` }, `← ${label(prev)}`) : el('span'),
      next ? el('a', { href: `/l/${next.slug}` }, `${label(next)} →`) : el('span')));
    main.replaceChildren(...nodes);
  }

  function goToHash(flash) {
    const target = location.hash && document.getElementById(location.hash.slice(1));
    if (!target) return false;
    target.scrollIntoView();
    if (flash) {
      target.classList.remove('flash');
      void target.offsetWidth;
      target.classList.add('flash');
    }
    return true;
  }

  // 지금 주소에 맞는 내용을 불러와 그린다. keepScroll이면 읽던 위치를 지킨다(다른 곳에서 노트가 바뀌었을 때).
  async function load({ keepScroll = false, flash = false } = {}) {
    const slug = slugFromPath();
    const y = window.scrollY;
    try {
      const toc = await getJson('/api/toc');
      Object.assign(state, { course: toc.course, lectures: toc.lectures, version: toc.version });
      state.lecture = slug ? await getJson(`/api/lecture/${encodeURIComponent(slug)}`) : null;
    } catch (error) {
      state.lecture = null;
      renderSide();
      main.replaceChildren(el('p', { class: 'loading' }, `${error.message}. `), el('a', { href: '/' }, '강의 목록으로'));
      return;
    }
    if (state.lecture) renderLecture(); else renderHome();
    renderSide();
    if (keepScroll) window.scrollTo(0, y);
    else if (!goToHash(flash)) window.scrollTo(0, 0);
    markActive();
  }

  function navigate(href, options) {
    const url = new URL(href, location.href);
    const samePage = url.pathname === location.pathname;
    history.pushState(null, '', url);
    closeDrawers();
    if (samePage && !options) { if (!goToHash(false)) window.scrollTo(0, 0); markActive(); }
    else load(options);
  }

  document.addEventListener('click', (event) => {
    const link = event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey) return;
    const url = new URL(link.href, location.href);
    if (url.origin !== location.origin || !(url.pathname === '/' || url.pathname.startsWith('/l/'))) return;
    event.preventDefault();
    navigate(url.href);
  });
  window.addEventListener('popstate', () => load());
  let ticking = false;
  window.addEventListener('scroll', () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => { ticking = false; markActive(); });
  }, { passive: true });

  // 다른 창이나 터미널에서 노트가 바뀌면 따라 그린다.
  function watch() {
    const source = new EventSource('/api/events');
    source.addEventListener('version', (event) => {
      const { version } = JSON.parse(event.data);
      if (state.version !== null && version !== state.version && !state.busy) load({ keepScroll: true });
    });
  }

  // ---------- 오른쪽 질문 창 ----------
  function closeDrawers() { document.body.classList.remove('chat-open', 'side-open'); }
  $('openChat').addEventListener('click', () => { document.body.classList.add('chat-open'); $('chatInput').focus(); });
  $('openSide').addEventListener('click', () => document.body.classList.add('side-open'));
  $('chatClose').addEventListener('click', closeDrawers);
  $('scrim').addEventListener('click', closeDrawers);
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') closeDrawers(); });

  // 질문 창 왼쪽 가장자리를 끌어 너비를 바꾼다. 방향키로도 되고, 두 번 누르면 기본 너비로 돌아간다.
  (() => {
    const chat = $('chat'), KEY = 'lecnote.chatWidth', MIN = 280;
    const max = () => Math.max(MIN, Math.min(900, window.innerWidth - 80, Math.round(window.innerWidth * 0.5)));
    const handle = el('div', { class: 'chat-resize', role: 'separator', tabindex: '0', 'aria-orientation': 'vertical',
      'aria-label': '질문 창 너비 조절', title: '끌어서 너비 조절 · 두 번 눌러 기본 너비' });
    const read = () => { try { return Number(localStorage.getItem(KEY)) || null; } catch (error) { return null; } };
    const save = (width) => { try { if (width) localStorage.setItem(KEY, String(width)); else localStorage.removeItem(KEY); } catch (error) { /* 저장 못 해도 동작은 한다 */ } };
    const set = (width) => {
      if (!width) { document.documentElement.style.removeProperty('--chat-w'); return null; }
      const fitted = Math.round(Math.max(MIN, Math.min(max(), width)));
      document.documentElement.style.setProperty('--chat-w', `${fitted}px`);
      handle.setAttribute('aria-valuenow', String(fitted));
      return fitted;
    };
    let dragging = false;
    handle.addEventListener('pointerdown', (event) => {
      dragging = true;
      handle.setPointerCapture(event.pointerId);
      document.body.classList.add('resizing');
      event.preventDefault();
    });
    handle.addEventListener('pointermove', (event) => { if (dragging) set(window.innerWidth - event.clientX); });
    const stop = () => {
      if (!dragging) return;
      dragging = false;
      document.body.classList.remove('resizing');
      save(Math.round(chat.getBoundingClientRect().width));
    };
    handle.addEventListener('pointerup', stop);
    handle.addEventListener('pointercancel', stop);
    handle.addEventListener('dblclick', () => { set(null); save(null); });
    handle.addEventListener('keydown', (event) => {
      const step = { ArrowLeft: 24, ArrowRight: -24 }[event.key];
      if (!step) return;
      event.preventDefault();
      save(set(chat.getBoundingClientRect().width + step));
    });
    window.addEventListener('resize', () => { const saved = read(); if (saved) set(saved); });
    chat.prepend(handle);
    set(read());
  })();

  function hint() {
    log.replaceChildren(el('p', { class: 'hint' },
      '읽다가 궁금한 점을 물어보세요. 지금 보고 있는 강의 내용을 함께 전달합니다.'),
      el('p', { class: 'hint' }, '"노트에 반영"을 켜고 보낸 질문만 노트를 고칩니다. 반영한 내용은 되돌릴 수 있습니다.'));
  }
  function addMessage(node) {
    log.querySelectorAll('.hint').forEach((item) => item.remove());
    log.append(node);
    log.scrollTop = log.scrollHeight;
    return node;
  }
  // 답변 글: `코드`와 **굵게**만 꾸미고 나머지는 글자 그대로 보여 준다.
  function fillText(node, text) {
    node.replaceChildren();
    for (const part of text.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/)) {
      if (part.startsWith('`') && part.endsWith('`') && part.length > 2) node.append(el('code', {}, part.slice(1, -1)));
      else if (part.startsWith('**') && part.endsWith('**') && part.length > 4) node.append(el('b', {}, part.slice(2, -2)));
      else node.append(part);
    }
  }
  function setBusy(busy) {
    state.busy = busy;
    $('chatSend').disabled = busy;
    $('chatSend').textContent = busy ? '답하는 중…' : '보내기';
  }

  function appliedBox(changes, group) {
    const list = el('ul');
    for (const change of changes) {
      const lecture = state.lectures.find((row) => row.slug === change.lecture_slug);
      const verb = { add_lesson: '추가', update_lesson: '수정', add_lecture: '새 강의' }[change.op] || change.op;
      const href = change.lesson_id ? `/l/${change.lecture_slug}#s${change.lesson_id}` : `/l/${change.lecture_slug}`;
      list.append(el('li', {}, `${verb}: `, el('a', { href }, `${lecture ? lecture.number + '강 · ' : ''}${change.title}`)));
    }
    const box = el('div', { class: 'applied' }, el('b', {}, '노트에 반영했습니다'), list);
    const button = el('button', { type: 'button', onclick: async () => {
      button.disabled = true;
      const response = await post('/api/undo', { group });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) { button.disabled = false; alert(result.error || '되돌리지 못했습니다'); return; }
      box.classList.add('undone');
      box.replaceChildren(el('span', {}, '반영을 되돌렸습니다.'));
      load({ keepScroll: true });
    } }, '되돌리기');
    box.append(button);
    return box;
  }

  async function ask(question, apply) {
    setBusy(true);
    addMessage(el('div', { class: 'msg user' }, ...(apply ? [el('span', { class: 'tag' }, '노트 반영'), el('br')] : []), question));
    const text = el('p'), status = el('div', { class: 'status' }, apply ? '답을 쓰고 노트를 고치는 중…' : '생각하는 중…');
    const bubble = addMessage(el('div', { class: 'msg bot' }, text, status));
    let answer = '';
    const fail = (message) => { bubble.className = 'msg error'; bubble.replaceChildren(message); };
    const handle = (name, data) => {
      if (name === 'delta') { answer += data.text; fillText(text, answer); }
      else if (name === 'status') status.textContent = data.text;
      else if (name === 'error') fail(data.message);
      else if (name === 'done') {
        fillText(text, data.answer || answer);
        status.remove();
        if (data.problem) bubble.append(el('div', { class: 'msg error' }, data.problem));
        if (data.changes && data.changes.length) {
          const first = data.changes.find((change) => change.lesson_id) || data.changes[0];
          const href = first.lesson_id ? `/l/${first.lecture_slug}#s${first.lesson_id}` : `/l/${first.lecture_slug}`;
          state.busy = false;
          history.pushState(null, '', href);
          load({ flash: true }).then(() => { bubble.append(appliedBox(data.changes, data.group)); log.scrollTop = log.scrollHeight; });
        }
      }
      log.scrollTop = log.scrollHeight;
    };
    try {
      if (!state.chatId) state.chatId = (await (await post('/api/chat/new', {})).json()).chat_id;
      const response = await post('/api/chat', { chat_id: state.chatId, question, apply,
        lecture_slug: state.lecture ? state.lecture.slug : null, lesson_id: state.activeLesson });
      if (!response.ok || !response.body) throw new Error('서버가 답하지 않았습니다');
      const reader = response.body.getReader(), decoder = new TextDecoder();
      let buffer = '', finished = false;
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let cut;
        while ((cut = buffer.indexOf('\n\n')) >= 0) {
          const block = buffer.slice(0, cut);
          buffer = buffer.slice(cut + 2);
          const name = (block.match(/^event: (.*)$/m) || [])[1], data = (block.match(/^data: (.*)$/m) || [])[1];
          if (!name || !data) continue;
          if (name === 'done' || name === 'error') finished = true;
          handle(name, JSON.parse(data));
        }
      }
      if (!finished) fail('답이 중간에 끊겼습니다. 다시 보내 주세요.');
    } catch (error) {
      fail(`질문을 보내지 못했습니다: ${error.message}`);
    } finally {
      setBusy(false);
    }
  }

  $('chatForm').addEventListener('submit', (event) => {
    event.preventDefault();
    const input = $('chatInput'), question = input.value.trim();
    if (!question || state.busy) return;
    const apply = $('chatApply').checked;
    input.value = '';
    $('chatApply').checked = false;  // 반영은 질문마다 일부러 켜야 한다
    ask(question, apply);
  });
  $('chatInput').addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); $('chatForm').requestSubmit(); }
  });
  $('chatNew').addEventListener('click', () => { if (!state.busy) { state.chatId = null; hint(); } });

  hint();
  load().then(watch);
})();
