'use strict';
// 새 탐색 흐름(테스트 모드): 고르기 → 정리 → 갈래 탐색 → 연구실 → 준비 → 내 지도.
// 연구실 찾기는 기존 /api/search 엔진을 그대로 쓰고, 이 파일은 화면 순서와 문구만 바꾼다.
const $ = s => document.querySelector(s);
const root = $('#j');
const h = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const KEY = 'curri-journey-v1';
const SHORT = {battery:'배터리 수명', nano2d:'2차원 소재', display:'디스플레이', quantum:'양자컴퓨터', optimization:'최적화', finance:'금융 수학', ai_trust:'AI 신뢰성', llm:'언어모델', brain:'뇌과학', medimg:'의료 영상', drug:'신약·AI', robot_hand:'로봇 손', vr:'VR·햅틱', graphics:'3D 그래픽', privacy:'보안·프라이버시', wireless:'무선통신', climate:'탄소·환경', nuclear:'원자력·핵융합', social:'소셜 컴퓨팅', factory:'스마트팩토리'};
const BASE = ['battery','llm','brain','finance','quantum','robot_hand','privacy','climate','nano2d','medimg','social','factory','vr','optimization','drug','display','wireless','nuclear','graphics','ai_trust'];
const OUTCOMES = ['논문을 읽고 연구해 보고 싶어요', '직접 만들어 보고 싶어요', '창업·제품으로 이어 보고 싶어요', '아직 잘 모르겠어요'];
const ACTIONS = ['관심 가는 연구실 논문 1편의 초록 읽기', '이 연구실과 이어지는 과목의 강의계획서 확인하기', '선배·후기를 보고 궁금한 점 한 줄 적어 보기', '오늘은 여기까지, 나중에 이어서 둘러보기'];
let CARDS = {}, S = fresh(), busyLab = 0;

function fresh() { return {seen: [], reactions: {}, why: {}, custom: [], outcomes: [], path: [], saved: [], action: '', picked: {}}; }
function load() { try { return {...fresh(), ...JSON.parse(localStorage.getItem(KEY) || '{}')}; } catch { return fresh(); } }
function save() { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} }
async function api(path, data) {
  const r = await fetch(`/api/${path}`, {method: data === undefined ? 'GET' : 'POST', headers: data === undefined ? {} : {'Content-Type': 'application/json'}, credentials: 'same-origin', body: data === undefined ? undefined : JSON.stringify(data)});
  const j = await r.json();
  if (!r.ok) { const e = new Error(j.error || '잠시 후 다시 시도해 주세요.'); e.code = j.code; throw e; }
  return j;
}
function log(step, props = {}) { api('event', {name: 'journey', props: {step, ...props}}).catch(() => {}); }
function toast(t) { const el = $('#toast'); el.textContent = t; el.hidden = false; setTimeout(() => { el.hidden = true; }, 4500); }
const card = id => CARDS[id] || (S.custom.find(c => c.id === id) ? customCard(S.custom.find(c => c.id === id)) : null);
const customCard = c => ({id: c.id, field: '내가 적은 관심', q: c.text, explain: '', query: c.text, deeper: [], side: [], short: c.text.slice(0, 16)});
const shortOf = id => SHORT[id] || card(id)?.short || id;
const liked = () => [...Object.keys(S.reactions).filter(id => S.reactions[id] === 'like'), ...S.custom.map(c => c.id)].filter(id => !S.picked[id]?.removed);
const go = hash => { location.hash = hash; };

// ---- 용어 풀이: [[말|뜻]] 표시를 누르면 뜻이 펼쳐진다 ----
function termsHTML(text) {
  return h(text).replace(/\[\[([^|]+)\|([^\]]+)\]\]/g, (_, w, d) => `<button type="button" class="term" data-def="${d}">${w}</button>`);
}
document.addEventListener('click', e => {
  const t = e.target.closest('.term'); if (!t) return;
  const p = t.closest('p'); const open = p.nextElementSibling?.classList.contains('term-note') && p.nextElementSibling.dataset.for === t.textContent;
  document.querySelectorAll('.term-note').forEach(n => n.remove());
  if (open) return;
  const n = document.createElement('div'); n.className = 'term-note'; n.dataset.for = t.textContent; n.textContent = t.dataset.def; p.after(n);
});

// ---- 연구실 검색(기존 엔진) ----
const mem = {};
async function labsFor(id) {
  if (mem[id]) return mem[id];
  try { const c = JSON.parse(sessionStorage.getItem('jl:' + id) || 'null'); if (c) return (mem[id] = c); } catch {}
  const c = card(id);
  const r = await api('search', {interests: c.query, goal: 'explore'});
  const out = {labs: (r.labs || []).slice(0, 5), intent: r.intent, message: r.message || ''};
  mem[id] = out; try { sessionStorage.setItem('jl:' + id, JSON.stringify(out)); } catch {}
  return out;
}
const nameOf = lab => (lab.professors.length === 1 && /연구실|\blab\b|laboratory|group/i.test(lab.professors[0])) ? lab.professors[0] : lab.professors.map(p => p.split(' (')[0]).join(' · ') + ' 연구실';
const clip = (t, n) => { t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n).replace(/\s\S*$/, '') + '…' : t; };

// ---- 다음 카드 고르기: 왜 이 카드인지 항상 밝힌다 ----
function nextCard() {
  const seen = new Set(S.seen), last = S.seen[S.seen.length - 1], c = last && card(last);
  if (c && S.reactions[last] === 'like') {
    const deep = c.deeper.find(id => !seen.has(id)), side = c.side.find(id => !seen.has(id));
    const farTurn = S.seen.length % 2 === 1 && side;
    if (farTurn) return {id: side, why: `'${shortOf(last)}'에 끌리셨죠. 일부러 다른 분야인데 이어지는 지점이 있는 질문을 보여 드려요.`};
    if (deep) return {id: deep, why: `'${shortOf(last)}'에 끌리셨죠. 같은 방향으로 한 걸음 더 들어간 질문이에요.`};
    if (side) return {id: side, why: `'${shortOf(last)}'에 끌리셨죠. 일부러 다른 분야인데 이어지는 지점이 있는 질문을 보여 드려요.`};
  }
  const passed = new Set(Object.keys(S.reactions).filter(id => S.reactions[id] === 'pass').flatMap(id => card(id).deeper));
  const id = BASE.find(i => !seen.has(i) && !passed.has(i)) || BASE.find(i => !seen.has(i));
  if (!id) return null;
  return {id, why: S.seen.length ? (c && S.reactions[last] === 'pass' ? `'${shortOf(last)}'은 아니었네요. 전혀 다른 분야를 보여 드려요.` : '아직 반응하지 않은 분야를 보여 드려요.') : '여러 분야에서 한 장씩 골라 보여 드려요. 정답은 없어요.'};
}

// ---- 화면 ----
function shell(step, inner) { root.innerHTML = `<p class="j-step">${step}</p>${inner}`; root.focus({preventScroll: true}); window.scrollTo(0, 0); }
function view(hash) {
  const [name, a, b] = hash.replace(/^#\/?/, '').split('/');
  const ok = {start, cards: cardsView, mirror, concept: () => concept(a), lab: () => labView(a, b), prepare: () => prepare(a, b), map: mapView}[name || 'start'];
  (ok || start)();
}

function start() {
  const n = liked().length;
  shell('시작', `<h1 class="j-h1">요즘 궁금한 것 하나만 골라 보세요.</h1>
    <p class="j-sub">연구실 이름도 전공 지식도 필요 없어요. 질문 카드를 보고 끌리는지만 알려 주세요. 3~5장이면 충분해요.</p>
    <div class="j-links"><button class="primary" data-go="cards">${S.seen.length ? '이어서 고르기' : '카드 보기'}</button>${n ? `<button class="secondary" data-go="mirror">내가 고른 것 보기 (${n})</button>` : ''}</div>
    <div class="j-write"><label for="own"><b>이미 궁금한 게 있나요?</b> 직접 적어도 돼요.</label><textarea id="own" maxlength="200" placeholder="예: 로봇이 사람 말을 알아듣고 물건을 옮기게 하고 싶어요"></textarea><button class="secondary self-start" id="own-go">이대로 정리하기</button></div>
    ${S.seen.length ? '<p class="j-note"><button class="text-button" id="reset">처음부터 다시 시작</button></p>' : ''}`);
}

function cardsView() {
  const l = liked(), done = l.length >= 3 || S.seen.length >= 8, nx = done ? null : nextCard();
  const bar = `<div class="j-progress" aria-hidden="true">${Array.from({length: 5}, (_, i) => `<i class="${i < l.length ? 'on' : ''}"></i>`).join('')}</div>`;
  if (!nx) { shell('1/6 · 고르기', `${bar}<h1 class="j-h1">충분해요.</h1><p class="j-sub">${l.length ? `${l.length}개의 질문에 끌리셨어요. 이제 이게 맞게 이해됐는지 확인해 볼게요.` : '끌리는 카드가 없었어요. 직접 적어 보거나 카드를 더 볼 수 있어요.'}</p><div class="j-links"><button class="primary" data-go="${l.length ? 'mirror' : 'start'}">${l.length ? '정리 확인하기' : '직접 적어 보기'}</button></div>`); return; }
  const c = card(nx.id);
  shell('1/6 · 고르기', `${bar}<p class="j-why">${h(nx.why)}</p>
    <div class="j-card"><p class="field">${h(c.field)}</p><p class="q">${h(c.q)}</p><p class="hint">잘 몰라도 괜찮아요. 궁금한지만 알려 주세요.</p></div>
    <div class="j-react" data-card="${c.id}"><button data-r="pass">아니다</button><button data-r="maybe">모르겠다</button><button class="like" data-r="like">끌린다</button></div>
    <div class="j-links">${l.length ? '<button class="text-button" data-go="mirror">여기까지 보고 정리하기</button>' : ''}<button class="text-button" data-go="start">직접 적을래요</button></div>`);
}

function mirror() {
  const l = liked();
  if (!l.length) { go('#/start'); return; }
  shell('2/6 · 정리', `<h1 class="j-h1">이렇게 이해했어요.</h1>
    <p class="j-sub">고르신 카드에서 가져온 말이에요. 어떤 사람인지 판단한 게 아니고, 틀렸으면 눌러서 지워 주세요.</p>
    <div class="j-chips">${l.map(id => `<button class="chip on" data-del="${id}">${h(shortOf(id))}<span class="x" aria-label="지우기">×</span></button>`).join('')}</div>
    <div class="j-group"><h3>아직 비어 있는 것: 이걸 하고 싶은 이유</h3><p class="j-note">고르면 다음 화면의 안내가 달라져요. 건너뛰어도 돼요.</p>
      <div class="j-chips">${OUTCOMES.map(o => `<button class="chip ${S.outcomes.includes(o) ? 'on' : ''}" data-out="${h(o)}">${h(o)}</button>`).join('')}</div></div>
    <div class="j-links"><button class="primary" data-go="concept/${l[0]}">이 관심으로 탐색 시작</button><button class="secondary" data-go="cards">카드 더 보기</button></div>`);
}

function crumbs(cur) {
  const p = S.path.slice(-5);
  return `<div class="j-path" aria-label="지나온 경로">${p.map(x => x.k === 'card' ? `<button data-go="concept/${x.id}">${h(shortOf(x.id))}</button>` : `<span>${h(x.label)}</span>`).join('<span>›</span>')}${p.length ? '<span>›</span>' : ''}<b>${h(cur)}</b></div>`;
}
function pushPath(entry) { const last = S.path[S.path.length - 1]; if (!last || last.k !== entry.k || last.id !== entry.id) { S.path.push(entry); save(); } }

async function concept(id) {
  const c = card(id); if (!c) { go('#/cards'); return; }
  pushPath({k: 'card', id}); log('concept', {id: id.slice(0, 20)});
  const mine = liked().filter(x => x !== id);
  const linkOf = (cid, kind) => { const d = card(cid); if (!d) return ''; const seen = S.path.some(x => x.k === 'card' && x.id === cid); return `<button class="${kind === 'side' ? 'far' : ''}" data-go="concept/${cid}"><small>${kind === 'side' ? '옆으로 · 다른 분야에서 이어지는 질문' : '더 깊이 · 같은 방향의 다음 질문'}${seen ? ' · 이미 지나옴' : ''}</small>${h(d.q)}</button>`; };
  shell('3/6 · 갈래 탐색', `${crumbs(shortOf(id))}
    <h1 class="j-h1">${h(c.q)}</h1>
    ${c.explain ? `<p class="j-explain">${termsHTML(c.explain)}</p><p class="j-note">밑줄 친 말을 누르면 뜻이 나와요.</p>` : '<p class="j-note">직접 적어 주신 관심 문장으로 연구실을 찾아봤어요.</p>'}
    <div class="j-group"><h3>이 질문을 실제로 연구하는 곳</h3><div id="labs"><div class="j-skel"></div><div class="j-skel"></div></div></div>
    ${mine.length ? `<div class="j-group"><h3>내가 고른 다른 갈래</h3><div class="j-chips">${mine.map(x => `<button class="chip" data-go="concept/${x}">${h(shortOf(x))}</button>`).join('')}</div></div>` : ''}
    <div class="j-group"><h3>다음에 따라가 볼 질문</h3><div class="j-next">${c.deeper.slice(0, 1).map(x => linkOf(x, 'deep')).join('')}${c.side.slice(0, 2).map(x => linkOf(x, 'side')).join('')}${!c.deeper.length && !c.side.length ? '<button data-go="cards"><small>다른 카드로</small>다른 질문 카드 둘러보기</button>' : ''}</div></div>
    <div class="j-links"><button class="secondary" data-go="map">지금까지 지도 보기</button></div>`);
  const box = $('#labs');
  try {
    const r = await labsFor(id);
    if (location.hash.indexOf(id) < 0) return;
    if (!r.labs.length) { box.innerHTML = `<p class="j-note">${h(r.message || '이 질문과 딱 맞는 연구실을 찾지 못했어요. 아래 질문을 따라가 보세요.')}</p>`; return; }
    box.innerHTML = r.labs.slice(0, 3).map(lab => {
      const q = (lab.evidence || [])[0];
      const does = (lab.overview?.items || []).slice(0, 2).join(' · ') || lab.summary || '';
      return `<article class="j-lab"><h4>${h(nameOf(lab))}</h4><p class="dept">${h(lab.department)}</p>
        ${does ? `<p class="does">하는 일: ${h(clip(does, 120))}</p>` : ''}
        ${q ? `<blockquote>“${h(clip(q.snippet || q.text, 130))}”<br>${q.urls?.[0] ? `<a href="${h(q.urls[0])}" target="_blank" rel="noopener">원문 보기 · ${h(q.kind || '연구실 자료')}</a>` : h(q.kind || '')}</blockquote>` : ''}
        <button class="secondary go" data-go="lab/${id}/${lab.id}">이 연구실 자세히</button></article>`;
    }).join('');
  } catch (e) { box.innerHTML = `<p class="j-note">연구실을 불러오지 못했어요: ${h(e.message)}</p>`; }
}

async function labView(cid, lid) {
  const c = card(cid); shell('4/6 · 연구실', `<div class="j-skel"></div>`);
  let lab; try { lab = (await labsFor(cid)).labs.find(x => x.id === lid); } catch {}
  if (!lab) { go('#/concept/' + cid); return; }
  pushPath({k: 'lab', id: lid, label: nameOf(lab)}); log('lab', {id: lid.slice(0, 12)});
  const items = lab.overview?.items || [], matched = (lab.topics || []).filter(t => (lab.matched_topics || []).includes(t.id)).map(t => t.label);
  const ev = (lab.evidence || []).slice(0, 2);
  shell('4/6 · 연구실', `${crumbs(nameOf(lab))}
    <h1 class="j-h1">${h(nameOf(lab))}</h1><p class="j-sub">${h(lab.department)}${lab.url ? ` · <a href="${h(lab.url)}" target="_blank" rel="noopener">연구실 사이트</a>` : ''}</p>
    <div class="j-group"><h3>이 연구실이 던지는 질문</h3>${items.length ? `<ul>${items.slice(0, 4).map(x => `<li>${h(x)}</li>`).join('')}</ul>` : `<p>${h(lab.summary || '연구실 자료가 적어서 분야를 요약하지 못했어요.')}</p>`}</div>
    <div class="j-group"><h3>내 관심과 이어지는 부분</h3>${matched.length ? `<p>${matched.map(h).join(' · ')}</p>` : ''}${ev.map(q => `<blockquote class="j-quote"><p>“${h(clip(q.snippet || q.text, 220))}”</p>${q.urls?.[0] ? `<a href="${h(q.urls[0])}" target="_blank" rel="noopener">원문 보기 · ${h(q.kind || '연구실 자료')}</a>` : ''}</blockquote>`).join('') || '<p class="j-note">직접 이어지는 문장을 찾지 못했어요.</p>'}</div>
    <div class="j-gap"><h3>맞지 않을 수 있는 점</h3><p>내가 끌린 건 “${h(c.q)}”예요. 이 연구실이 내세우는 분야는 ${items.length ? h(items.slice(0, 3).join(', ')) : '자료가 적어 확인되지 않았어요'}이고, 그중 내 질문과 직접 맞닿은 건 ${matched.length ? h(matched.slice(0, 2).join(', ')) : '아직 확인되지 않았어요'}예요. 나머지는 거리가 있을 수 있으니 원문을 꼭 확인해 보세요.</p>${(lab.quality_flags || []).length ? '<p class="j-note">자료가 부족하거나 오래됐을 수 있다는 표시가 있어요.</p>' : ''}</div>
    <div class="j-links"><button class="primary" data-go="prepare/${cid}/${lid}">들어가려면 뭘 준비하나요?</button><button class="secondary" data-go="concept/${cid}">다른 연구실·질문 보기</button></div>`);
}

async function prepare(cid, lid) {
  const c = card(cid); shell('5/6 · 준비', `<div class="j-skel"></div><div class="j-skel"></div>`);
  let lab = null; try { lab = (await labsFor(cid)).labs.find(x => x.id === lid); } catch {}
  let det;
  try { det = (await api('explore', {lab_id: lid, from: 'journey'})).lab; }
  catch (e) {
    shell('5/6 · 준비', `${crumbs('준비')}<h1 class="j-h1">${e.code === 'login_required' ? '두 번째 연구실부터는 로그인이 필요해요.' : '준비 안내를 불러오지 못했어요.'}</h1><p class="j-sub">${h(e.message)}</p><div class="j-links"><a class="primary" href="/">기존 화면에서 로그인하기</a><button class="secondary" data-go="map">내 지도 보기</button></div>`); return;
  }
  log('prepare', {id: lid.slice(0, 12)});
  const courses = (det.courses || []).slice(0, 5), picked = new Set(S.picked[lid]?.courses || []);
  const paper = (det.topics || lab?.topics || []).find(t => t.section === 'representative_paper')?.label;
  const area = (det.overview?.items || [])[0] || det.summary || '이 연구실의 연구 분야';
  shell('5/6 · 준비', `${crumbs('준비')}
    <h1 class="j-h1">${h(nameOf(det))}에 들어가려면</h1>
    <p class="j-sub">정답은 아니고, 이 연구실 자료에서 뽑은 출발점이에요. 하나씩 열어 보세요.</p>
    <details class="j-q" open><summary>1. 지금 내가 아는 것과 앞으로 채울 것</summary><div>
      ${courses.length ? `<p class="j-note">이미 들었거나 아는 과목에 체크하세요. 체크 안 한 과목이 다음에 채울 부분이에요.</p>${courses.map(x => `<label><input type="checkbox" data-course="${h(x.id)}" ${picked.has(x.id) ? 'checked' : ''}><span>${h(x.code || '')} ${h(x.name)}<span class="why">${h(x.reason || '')}</span></span></label>`).join('')}` : '<p class="j-note">이어지는 과목 정보가 아직 없어요.</p>'}</div></details>
    <details class="j-q"><summary>2. 작은 결과물 하나를 만든다면</summary><div>
      <p class="j-note">자동으로 채운 초안이에요. 연구실에 맞춰 다듬어야 해요.</p>
      <ol><li>${paper ? `이 연구실의 대표 논문 “${h(clip(paper, 80))}”의 초록을 읽고` : `${h(clip(area, 60))}에 관한 논문 한 편의 초록을 읽고`} 연구 문제를 한 문장으로 적어 보기</li>
      <li>위에서 체크하지 않은 과목 중 가장 끌리는 것의 강의계획서를 읽고, 무엇을 배우는지 3줄로 적기</li>
      <li>두 내용이 어떻게 이어지는지 1쪽 메모로 쓰기. 이 메모가 연구실에 보낼 첫 자료예요.</li></ol></div></details>
    <details class="j-q"><summary>3. 먼저 이야기 나눠 볼 사람</summary><div><p>이 연구실 선배의 후기와 쪽지는 기존 화면에 있어요.</p><a class="secondary" href="/lab/${h(lid)}" target="_blank" rel="noopener">선배·후기 보기 (새 창)</a></div></details>
    <div class="j-links"><button class="primary" id="keep" data-cid="${cid}" data-lid="${lid}">이 연구실 저장하고 지도 보기</button></div>`);
}

function mapView() {
  log('map');
  const l = liked(), labs = S.path.filter(x => x.k === 'lab');
  shell('6/6 · 내 지도', `<h1 class="j-h1">내가 그린 지도예요.</h1>
    <p class="j-sub">추천 목록이 아니라, 내가 따라온 길이에요. 언제든 이어서 갈 수 있어요.</p>
    <div class="j-group"><h3>끌렸던 질문</h3><div class="j-chips">${l.map(id => `<button class="chip on" data-go="concept/${id}">${h(shortOf(id))}</button>`).join('') || '<span class="j-note">아직 없어요.</span>'}</div></div>
    <div class="j-group"><h3>따라온 길</h3>${S.path.length ? `<ul class="j-map">${S.path.map(x => `<li class="${x.k}">${x.k === 'card' ? h(shortOf(x.id)) : h(x.label)}</li>`).join('')}</ul>` : '<p class="j-note">아직 없어요.</p>'}</div>
    <div class="j-group"><h3>저장한 연구실</h3>${S.saved.length ? `<ul>${S.saved.map(x => `<li><a href="/lab/${h(x.id)}">${h(x.label)}</a></li>`).join('')}</ul>` : `<p class="j-note">${labs.length ? '아직 저장하지 않았어요.' : '아직 연구실을 보지 않았어요.'}</p>`}</div>
    <div class="j-group"><h3>이번 주에 할 일 하나만 고른다면?</h3><div class="j-pick">${ACTIONS.map(a => `<label><input type="radio" name="act" value="${h(a)}" ${S.action === a ? 'checked' : ''}>${h(a)}</label>`).join('')}</div></div>
    <div class="j-group"><h3>이 흐름에서 가장 막혔던 곳은?</h3><div class="j-pick">${['처음 카드 고르기', '정리 화면', '질문을 따라가는 화면', '연구실 화면', '준비 화면', '막힌 곳 없었어요'].map(a => `<label><input type="radio" name="stuck" value="${h(a)}">${h(a)}</label>`).join('')}</div><p class="j-note">고르면 팀에 익명으로 전달돼요. 자세한 의견은 기존 화면 아래 ‘의견 보내기’로 남겨 주세요.</p></div>
    <div class="j-links"><button class="secondary" data-go="cards">카드 더 보기</button><button class="text-button" id="reset">처음부터 다시</button></div>`);
}

// ---- 이벤트 ----
document.addEventListener('click', async e => {
  const g = e.target.closest('[data-go]'); if (g) { go('#/' + g.dataset.go); return; }
  const r = e.target.closest('[data-r]');
  if (r) { const id = r.parentElement.dataset.card; S.reactions[id] = r.dataset.r; S.seen.push(id); save(); log('react', {id: id.slice(0, 20), r: r.dataset.r}); if (r.dataset.r === 'like') labsFor(id).catch(() => {}); view('#/cards'); return; }
  const d = e.target.closest('[data-del]'); if (d) { const id = d.dataset.del; if (id.startsWith('custom:')) S.custom = S.custom.filter(c => c.id !== id); else S.reactions[id] = 'removed'; save(); mirror(); return; }
  const o = e.target.closest('[data-out]'); if (o) { const v = o.dataset.out; S.outcomes = S.outcomes.includes(v) ? S.outcomes.filter(x => x !== v) : [...S.outcomes, v]; save(); o.classList.toggle('on'); return; }
  if (e.target.id === 'own-go') { const t = $('#own').value.trim(); if (t.length < 2) { toast('두 글자 이상 적어 주세요.'); return; } S.custom.push({id: 'custom:' + Date.now().toString(36), text: t}); save(); log('custom'); go('#/mirror'); return; }
  if (e.target.id === 'reset') { S = fresh(); save(); Object.keys(sessionStorage).filter(k => k.startsWith('jl:')).forEach(k => sessionStorage.removeItem(k)); go('#/start'); view('#/start'); return; }
  if (e.target.id === 'keep') {
    const {cid, lid} = e.target.dataset, ids = [...document.querySelectorAll('[data-course]:checked')].map(x => x.dataset.course);
    e.target.disabled = true;
    try { await api('save', {lab_id: lid, selected_ids: ids, note: '', saved: true}); S.picked[lid] = {courses: ids}; const lab = (await labsFor(cid)).labs.find(x => x.id === lid); if (!S.saved.some(x => x.id === lid)) S.saved.push({id: lid, label: lab ? nameOf(lab) : '연구실'}); save(); log('save'); go('#/map'); }
    catch (er) { toast(er.message); e.target.disabled = false; }
  }
});
document.addEventListener('change', e => {
  if (e.target.name === 'act') { S.action = e.target.value; save(); log('action', {a: S.action.slice(0, 30)}); toast('좋아요. 이번 주 할 일로 기억해 둘게요.'); }
  if (e.target.name === 'stuck') { log('stuck', {where: e.target.value}); toast('알려 주셔서 고마워요.'); }
});
window.addEventListener('hashchange', () => view(location.hash));

(async () => {
  S = load();
  try {
    CARDS = Object.fromEntries((await (await fetch('/journey/cards.json')).json()).cards.map(c => [c.id, c]));
    await api('session'); log('open');
  } catch (e) { root.innerHTML = '<p class="j-note">불러오지 못했어요. 새로고침해 주세요.</p>'; return; }
  S.custom.forEach(c => { CARDS[c.id] = customCard(c); });
  view(location.hash || '#/start');
})();
