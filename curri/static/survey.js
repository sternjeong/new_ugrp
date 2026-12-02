'use strict';
// In-app survey. The server owns the questions (curri/survey.py); this file asks them one per screen in the sheet.
// Scales are a slider with faces, choices are tap cards, follow-ups appear only when the earlier answer calls for them.
(() => {
  const FACES = ['😣', '🙁', '😐', '🙂', '😍'];
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  let def = null, answers = {}, pg = 0, active = false, finished = false, offered = {};

  function visible(q, got) {
    const c = q.show_if; if (!c) return true;
    const v = got[c.q]; if (v === undefined) return false;
    if ('gte' in c) return typeof v === 'number' && v >= c.gte;
    if ('lte' in c) return typeof v === 'number' && v <= c.lte;
    if ('in' in c) return c.in.includes(v);
    if ('has' in c) return Array.isArray(v) && c.has.some(x => v.includes(x));
    return false;
  }
  function queue() {
    const got = {};
    return def.questions.filter(q => {
      if (!visible(q, got)) return false;
      if (q.type === 'lab' && !(q.options || []).length) return false;
      if (answers[q.id] !== undefined) got[q.id] = answers[q.id];
      return true;
    });
  }
  const answered = q => { const v = answers[q.id]; return v !== undefined && v !== '' && !(Array.isArray(v) && !v.length); };
  const body = () => document.getElementById('sheet-body');
  const fail = text => { const e = document.getElementById('sv-error'); if (e) e.textContent = text || ''; };

  function widget(q) {
    const v = answers[q.id];
    if (q.type === 'scale') {
      const label = v ? q.labels[v - 1] : '슬라이더를 움직여 골라 주세요';
      return `<div class="sv-scale"><div class="sv-faces">${FACES.map((f, i) => `<button type="button" class="sv-face${v === i + 1 ? ' on' : ''}" data-sv-face="${i + 1}" aria-label="${esc(q.labels[i])}">${f}</button>`).join('')}</div>
        <input class="sv-range${v ? '' : ' untouched'}" type="range" min="1" max="5" step="1" value="${v || 3}" data-sv-range aria-label="${esc(q.text)}"><p class="sv-label">${esc(label)}</p></div>`;
    }
    if (q.type === 'nps') {
      return `<div class="sv-scale"><p class="sv-num">${v === undefined ? '–' : v}</p><input class="sv-range${v === undefined ? ' untouched' : ''}" type="range" min="0" max="10" step="1" value="${v ?? 5}" data-sv-range aria-label="${esc(q.text)}">
        <div class="sv-ends"><span>${esc(q.labels[0])}</span><span>${esc(q.labels[1])}</span></div></div>`;
    }
    if (q.type === 'single') return `<div class="sv-opts">${q.options.map(o => `<button type="button" class="sv-opt${v === o ? ' on' : ''}" data-sv-pick="${esc(o)}">${esc(o)}</button>`).join('')}</div>`;
    if (q.type === 'lab') return `<div class="sv-opts">${q.options.map(o => `<button type="button" class="sv-opt${v === o.id ? ' on' : ''}" data-sv-pick="${esc(o.id)}">${esc(o.name)}</button>`).join('')}</div>`;
    if (q.type === 'multi') return `<p class="micro">최대 ${q.max}개까지 고를 수 있어요</p><div class="sv-opts">${q.options.map(o => `<button type="button" class="sv-opt${(v || []).includes(o) ? ' on' : ''}" aria-pressed="${(v || []).includes(o)}" data-sv-toggle="${esc(o)}">${esc(o)}</button>`).join('')}</div>`;
    return `<textarea class="sv-text" maxlength="500" data-sv-text placeholder="자유롭게 적어 주세요">${esc(v || '')}</textarea>`;
  }

  // A section is a few pages. Each page is a scrolling form; "다음" saves the page on the server, so leaving halfway keeps
  // what was answered and the same section resumes at the next page. Follow-ups slide in under the answer that calls for
  // them without re-rendering the questions the person is typing in.
  const pageIds = () => new Set(def.pages[pg].ids);
  const pageQueue = () => queue().filter(q => pageIds().has(q.id));
  function itemHTML(q) {
    return `<h3 class="sv-q"><span class="sv-no"></span>${esc(q.text)}${q.required ? '' : ' <span class="sv-tag">선택</span>'}</h3><div class="sv-body">${widget(q)}</div><p class="sv-miss" role="alert" hidden>답을 골라 주세요.</p>`;
  }
  function render() {
    const last = pg === def.pages.length - 1;
    body().innerHTML = `<div class="sv-head"><p class="sv-title">${esc(def.title)}</p><progress class="sv-progress" max="${def.pages.length}" value="${pg + 1}"></progress><p class="micro">${pg + 1}/${def.pages.length} · ${esc(def.pages[pg].title)}</p></div>
      <div id="sv-list" class="sv-list"></div><p id="sv-error" class="error" role="alert"></p>
      <div class="sv-nav">${pg > 0 ? '<button type="button" class="secondary" data-sv-prev>이전</button>' : '<span></span>'}<button type="button" class="primary" data-sv-next>${last ? '제출하기' : '다음'}</button></div>
      <button type="button" class="text-button" data-sv-exit>나가기 (답한 페이지는 저장돼요)</button>`;
    sync();
  }
  function sync(changed) {
    const list = pageQueue(), all = queue(), box = document.getElementById('sv-list'); if (!box) return;
    const have = new Map([...box.children].map(el => [el.dataset.q, el]));
    for (const [id, el] of have) if (!list.some(q => q.id === id)) el.remove();
    let prev = null;
    list.forEach(q => {
      let el = have.get(q.id);
      if (!el) {
        el = document.createElement('section'); el.className = 'sv-item' + (q.show_if ? ' sub' : ''); el.dataset.q = q.id; el.innerHTML = itemHTML(q);
        prev ? prev.after(el) : box.prepend(el);
      } else if (q.id === changed) el.querySelector('.sv-body').innerHTML = widget(q);
      el.querySelector('.sv-no').textContent = q.show_if ? '' : `${all.slice(0, all.findIndex(x => x.id === q.id) + 1).filter(x => !x.show_if).length}. `;
      prev = el;
    });
  }
  async function nextPage() {
    const list = pageQueue(), missing = list.find(q => q.required && !answered(q));
    if (missing) {
      const el = document.querySelector(`.sv-item[data-q="${missing.id}"]`);
      el?.querySelector('.sv-miss')?.removeAttribute('hidden'); el?.scrollIntoView({behavior: 'smooth', block: 'center'});
      return fail('빠뜨린 질문이 있어요. 표시된 질문에 답해 주세요.');
    }
    const btn = body().querySelector('[data-sv-next]'); if (btn) btn.disabled = true;
    try {
      const out = {}; for (const x of list) if (answered(x)) out[x.id] = answers[x.id];
      const r = await api('survey/submit', {section: def.section, page: pg, answers: out});
      if (r.done) { finished = true; return await thanks(); }
      pg += 1; render(); document.getElementById('sheet-dialog').scrollTop = 0;
    } catch (e) { if (btn) btn.disabled = false; fail(e.message); }
  }
  async function thanks() {
    let more = null;
    try { const r = await api('survey/next?trigger=continue'); if (r.section) more = r; } catch { /* the thank-you screen still works */ }
    body().innerHTML = `<h2 id="sheet-title" class="sv-q">고마워요! 🙌</h2><p class="sheet-sub">답해 주신 덕분에 3분커리가 더 나아져요.</p>
      ${more ? `<p>더 자세한 설문이 준비돼 있어요. 이어서 해 보시겠어요? (약 ${more.minutes}분)</p><div class="sv-nav"><button type="button" class="secondary" data-sv-stop="${esc(more.section)}">다음에 할게요</button><button type="button" class="primary" data-sv-more>이어서 하기</button></div>`
        : '<div class="sv-nav"><span></span><button type="button" class="primary" data-sv-close>닫기</button></div>'}`;
    body().querySelector('[data-sv-more]')?.addEventListener('click', () => start(more));
  }
  function start(section) {
    def = section; answers = {...(section.saved || {})}; pg = Math.min(section.page || 0, section.pages.length - 1); finished = false; active = true;
    document.getElementById('survey-pop')?.remove();
    const dialog = document.getElementById('sheet-dialog');
    if (!dialog.open) { body().innerHTML = ''; dialog.showModal(); }
    render(); dialog.scrollTop = 0;
  }
  function leave() { if (active && !finished && def) api('survey/dismiss', {section: def.section}).catch(() => {}); active = false; }
  document.getElementById('sheet-dialog')?.addEventListener('close', leave);

  document.addEventListener('click', e => {
    const manual = e.target.closest('[data-action="open-survey"]');
    if (manual) {
      e.stopImmediatePropagation();
      api('survey/next?trigger=manual').then(r => r.section ? start(r) : toast('설문에 모두 답해 주셨어요. 고마워요!')).catch(err => toast(err.message));
      return;
    }
    const b = e.target.closest('#survey-pop [data-sv-yes], #survey-pop [data-sv-no], #sheet-body [data-sv-pick], #sheet-body [data-sv-toggle], #sheet-body [data-sv-face], #sheet-body [data-sv-next], #sheet-body [data-sv-prev], #sheet-body [data-sv-exit], #sheet-body [data-sv-stop], #sheet-body [data-sv-close]');
    if (!b) return;
    e.stopImmediatePropagation();
    const d = b.dataset, item = b.closest('.sv-item'), q = item && queue().find(x => x.id === item.dataset.q);
    if ('svYes' in d) return start(offered.pending);
    if ('svNo' in d) { document.getElementById('survey-pop')?.remove(); return void api('survey/dismiss', {section: offered.pending.section}).catch(() => {}); }
    if ('svStop' in d) { api('survey/dismiss', {section: d.svStop}).catch(() => {}); active = false; return document.getElementById('sheet-dialog').close(); }
    if ('svClose' in d) { active = false; return document.getElementById('sheet-dialog').close(); }
    if ('svNext' in d) return nextPage();
    if ('svPrev' in d) { pg = Math.max(0, pg - 1); render(); return void (document.getElementById('sheet-dialog').scrollTop = 0); }
    if ('svExit' in d) { document.getElementById('sheet-dialog').close(); return; }
    if (!q) return;
    item.querySelector('.sv-miss')?.setAttribute('hidden', ''); fail('');
    if ('svFace' in d) { answers[q.id] = Number(d.svFace); return sync(q.id); }
    if ('svPick' in d) { answers[q.id] = d.svPick; return sync(q.id); }
    if ('svToggle' in d) {
      const now = new Set(answers[q.id] || []), o = d.svToggle, ex = q.exclusive || [];
      if (now.has(o)) now.delete(o);
      else if (ex.includes(o)) { now.clear(); now.add(o); }
      else { ex.forEach(x => now.delete(x)); if (now.size >= q.max) return fail(`최대 ${q.max}개까지 고를 수 있어요.`); now.add(o); }
      answers[q.id] = [...now]; sync(q.id);
    }
  }, true);
  const itemQ = el => { const item = el.closest('.sv-item'); return item && {item, q: queue().find(x => x.id === item.dataset.q)}; };
  const setRange = el => {
    const f = itemQ(el); if (!f?.q) return;
    const {item, q} = f;
    answers[q.id] = Number(el.value); el.classList.remove('untouched'); item.querySelector('.sv-miss')?.setAttribute('hidden', '');
    const label = item.querySelector('.sv-label, .sv-num'); if (label) label.textContent = q.type === 'nps' ? el.value : q.labels[el.value - 1];
    item.querySelectorAll('.sv-face').forEach((x, i) => x.classList.toggle('on', i + 1 === Number(el.value)));
    sync();
  };
  document.addEventListener('input', e => {
    if (e.target.matches('[data-sv-range]')) setRange(e.target);
    else if (e.target.matches('[data-sv-text]')) { const f = itemQ(e.target); if (f?.q) answers[f.q.id] = e.target.value; }
  });
  document.addEventListener('pointerup', e => { if (e.target.matches?.('[data-sv-range]')) setRange(e.target); });
  document.addEventListener('keyup', e => { if (e.target.matches?.('[data-sv-range]')) setRange(e.target); });

  // Ask, but never in the middle of something else: a small card first, the full form only after "시작".
  async function offer(trigger) {
    if (active || document.getElementById('survey-pop') || document.getElementById('sheet-dialog')?.open || offered[trigger] === 'asked') return false;
    const r = await api('survey/next?trigger=' + encodeURIComponent(trigger));
    if (!r.section) return false;
    offered[trigger] = 'asked'; offered.pending = r;
    const pop = document.createElement('div');
    pop.id = 'survey-pop'; pop.className = 'service-pop sv-pop'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', '설문');
    pop.innerHTML = `<p><b>${esc(r.title)}</b></p><p class="micro">${esc(r.intro)} (약 ${r.minutes}분)</p><div class="sv-nav"><button type="button" class="secondary" data-sv-no>나중에</button><button type="button" class="primary" data-sv-yes>${r.page ? '이어서 답하기' : '시작하기'}</button></div>`;
    document.body.appendChild(pop);
    return true;
  }
  window.Survey = {offer};
  setTimeout(() => { offer('open').catch(() => {}); }, 6000);
})();
