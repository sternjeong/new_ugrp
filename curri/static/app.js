'use strict';
const $ = (selector) => document.querySelector(selector);
const main = $('#main');
const h = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state = {session: null, results: [], lab: null, selected: new Set(), guide: null, note: '', saved: false, dirty: false, view: 'home', pendingLab: null, register: false, concepts: [], community: null, thread: null, board: null, boardLab: ''};
let busy = false;
let toastTimer;
let draftTimer;
let draftUnsaved = false;

async function api(path, data) {
  const response = await fetch(`/api/${path}`, {method: data === undefined ? 'GET' : 'POST', headers: data === undefined ? {} : {'Content-Type': 'application/json'}, credentials: 'same-origin', body: data === undefined ? undefined : JSON.stringify(data)});
  const result = await response.json();
  if (!response.ok) { const error = new Error(result.error || '잠시 후 다시 시도해 주세요.'); error.code = result.code; throw error; }
  return result;
}
function toast(text) {
  clearTimeout(toastTimer); $('#toast').textContent = text; $('#toast').hidden = false;
  toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 5500);
}
async function action(work) {
  if (busy) return;
  busy = true; main.setAttribute('aria-busy', 'true');
  const controls = [...document.querySelectorAll('button, input, textarea, select')].map(element => [element, element.disabled]);
  controls.forEach(([element]) => { element.disabled = true; });
  try { await work(); }
  catch (error) { toast(error.message || '연결을 확인하고 다시 시도해 주세요.'); }
  finally { busy = false; main.removeAttribute('aria-busy'); controls.forEach(([element, disabled]) => { element.disabled = disabled; }); }
}
async function refreshSession() { state.session = await api('session'); header(); }
function header() {
  $('#saved-count').textContent = state.session?.explorations.filter(e => e.lab).length || 0;
  const user = state.session?.user;
  $('#account').textContent = user ? (user.nickname || '내 프로필') : '로그인';
  $('#inbox-nav').hidden = !user;
  $('#unread-count').textContent = state.session?.unread || 0;
  $('#unread-count').classList.toggle('alert', Boolean(state.session?.unread));
}
const NAV_VIEWS = {board:'board', saved:'saved', inbox:'inbox', profile:'account'};
function setView(view) { state.view = view; document.body.classList.toggle('has-dock', view==='detail');
  document.querySelectorAll('header [data-action]').forEach(el => { if (el.dataset.action===NAV_VIEWS[view]) el.setAttribute('aria-current','page'); else el.removeAttribute('aria-current'); }); sessionStorage.setItem('curri-view', view); main.focus({preventScroll:true}); window.scrollTo({top:0, behavior:'instant'}); }
function nameOf(lab) { return lab.professors.map(p => p.split(' (')[0]).join(' · ') + ' 연구실'; }
function tags(topics) { return `<div class="tag-list">${topics.map(t => `<span class="pill ${t.role === 'method' ? 'method' : ''}">${h(t.label)}</span>`).join('')}</div>`; }
function evidence(items, count=items.length) { return items.slice(0,count).map(e => `<div class="evidence"><p>${h(e.text)}</p>${e.urls.map((url,i) => `<a href="${h(url)}" target="_blank" rel="noopener noreferrer">원문 ${e.urls.length > 1 ? i+1 : ''} ↗</a>`).join('')}</div>`).join(''); }
function steps(active) { return `<div class="steps">${['01 연구실 선택','02 수강 과목','03 연구 가이드'].map((label,i)=>i+1===active?`<b>${label}</b>`:`<span>${label}</span>`).join('<span>—</span>')}</div>`; }
function pageTop(active, label='추천 연구실 목록', back='results') { return `<div class="page-top"><button class="back" data-action="${back}">← ${label}</button>${active?steps(active):''}</div>`; }

function renderHome() {
  setView('home');
  const profile = state.session?.profile || {};
  main.innerHTML = `<section class="hero"><div><div class="eyebrow">POSTECH 연구실 탐색</div><h1>관심 분야 기반<br><em>연구실 추천</em></h1><p class="hero-copy">관심 분야를 입력하면 관련 연구실과 추천 근거,<br>연관 과목, 수강 경험에 맞는 연구 주제를 안내해요.</p><dl class="hero-facts"><div><dt>연구실</dt><dd>307곳</dd></div><div><dt>연관 과목</dt><dd>1,151개</dd></div><div><dt>첫 연구실 탐색</dt><dd>로그인 없이</dd></div></dl></div><form id="interest-form" class="input-card"><h2>관심 분야 입력</h2><p class="sub">관심 분야, 재미있었던 수업, 해보고 싶은 연구 등 자유롭게 입력해 주세요.</p><label for="interests">관심 분야<textarea id="interests" name="interests" required minlength="2" maxlength="500" placeholder="예: 로봇이 스스로 주변을 인식하고 움직이는 게 신기해요. 센서 데이터로 판단하는 연구를 해보고 싶어요.">${h(profile.interests || '')}</textarea></label><div class="chips"><button type="button" class="chip" data-action="example" data-value="로봇과 자율주행">+ 로봇·자율주행</button><button type="button" class="chip" data-action="example" data-value="반도체 소자와 공정">+ 반도체·소자</button><button type="button" class="chip" data-action="example" data-value="추천 시스템과 강화학습">+ 추천·강화학습</button><button type="button" class="chip" data-action="example" data-value="AI를 안전하고 믿을 수 있게 만드는 연구">+ AI 안전성</button></div><label>탐색 목적</label><div class="goal-row">${[['explore','아직 알아보는 중'],['research','연구참여'],['graduate','연구실 진학']].map(([value,label]) => `<label><input type="radio" name="goal" value="${value}" ${(profile.goal || 'explore')===value?'checked':''}><span>${label}</span></label>`).join('')}</div><button class="primary full" type="submit">연구실 추천 받기 <span>→</span></button><p class="card-bottom">수강 과목은 다음 단계에서 선택해요.</p><p class="micro scope">현재 자료 범위: POSTECH 전체 학과의 연구실 307곳과 과목 1,151개. 확인되지 않은 연구실은 포함되지 않았어요.</p></form></section><section class="how" aria-labelledby="how-title"><h2 id="how-title" class="section-label">이용 순서</h2><ol class="how-list"><li><span class="how-step">01</span><h3>연구실 추천</h3><p>관심 분야와 연결되는 연구실과 추천 근거 확인</p></li><li><span class="how-step">02</span><h3>수강 과목 선택</h3><p>연구실별 연관 과목 중 수강한 과목 표시</p></li><li><span class="how-step">03</span><h3>연구 가이드</h3><p>수강 경험에 맞는 연구 주제 확인, 후보 연구실 저장</p></li></ol></section><div class="bottom-note"><span>수강 경험이 없어도 이용할 수 있어요.</span><span>POSTECH 학부생 대상 프로토타입</span></div>`;
}

function labCard(lab,index) {
  return `<article class="lab-card" data-search-text="${h((nameOf(lab)+' '+lab.department+' '+lab.topics.map(t=>t.label).join(' ')).toLowerCase())}"><div class="lab-meta"><span>${h(lab.department)}</span><span class="lab-number">${String(index+1).padStart(2,'0')}</span></div><h3>${h(nameOf(lab))}</h3><p class="professor">${h(lab.professors.join(' · '))}</p>${lab.summary?`<p class="summary">${h(lab.summary)}</p>`:''}${tags(lab.topics.filter(t=>lab.matched_topics.includes(t.id)))}<p class="reason">${h(lab.reason)}</p><details><summary>추천 근거</summary>${evidence(lab.evidence,2)}</details><div class="card-action"><a href="${h(lab.url)}" target="_blank" rel="noopener noreferrer">연구실 홈페이지 ↗</a><button class="explore-button" data-action="explore" data-id="${h(lab.id)}">연구실 상세 보기 →</button></div></article>`;
}
function renderResults() {
  setView('results');
  main.innerHTML = `${pageTop(1,'관심 분야 수정','home')}<section class="page-heading"><div class="eyebrow">연구실 추천 결과</div><h1>추천 연구실 목록</h1><p>입력한 관심 분야와 연구 내용이 연결되는 연구실이에요. 카드마다 추천 근거를 확인할 수 있어요.</p><div class="interest-line"><span class="pill neutral">${h(state.session.profile.interests)}</span><span class="legend"><span class="pill">연구 대상</span><span class="pill method">연구 방법</span></span></div></section><div class="results-toolbar"><p>추천 연구실 <strong>${state.results.length}</strong>곳</p><input id="lab-filter" type="search" aria-label="결과 안에서 연구실 찾기" placeholder="교수명·연구 분야로 좁혀보기"></div>${state.results.length ? `<div class="labs-grid">${state.results.map(labCard).join('')}</div><p id="filter-empty" class="notice" hidden>검색 조건에 맞는 연구실이 없어요.</p>` : '<div class="empty"><h3>추천 결과 없음</h3><p>관심 분야가 잘못된 것은 아니에요. 지금은 연구실 자료에 나온 표현으로 찾기 때문에 결과가 없을 수 있어요. 관심을 다른 표현으로 적어보셔도 좋아요.</p><button class="secondary" data-action="home">관심 분야 수정</button></div>'}<div class="notice">이 목록은 수집된 연구 내용과 관심을 연결한 탐색 후보입니다. 현재 모집이나 참여 가능성을 보장하지 않아요. 자료 범위는 POSTECH 전체 학과에서 확인한 연구실 307곳이며, 모든 교수진이 포함된 것은 아니에요.</div>`;
}

function courseItem(course) {
  return `<article class="course-item" data-course-search="${h((course.name+' '+course.code).toLowerCase())}"><label><input type="checkbox" data-course-id="${h(course.id)}" ${state.selected.has(course.id)?'checked':''}><div><span class="course-name">${h(course.name)}</span><span class="course-code">${h(course.code)}</span><p class="course-reason">${h(course.reason)}</p></div></label><details><summary>연결 근거 보기${course.quality_flags.includes('compound_course_code_not_split')?' · 복합 코드 확인 필요':''}</summary><div class="evidence"><p>${h(course.evidence)}</p></div></details></article>`;
}
function renderDetail() {
  setView('detail'); const lab=state.lab;
  const concerns = lab.quality_flags.filter(f => !['collection_date_unknown','recruitment_status_unverified'].includes(f));
  main.innerHTML = `${pageTop(state.guide?3:2)}<div class="detail-layout"><aside class="lab-sidebar" aria-label="연구실 정보"><div class="sidebar-body"><div class="section-label">연구실 정보</div><h2>${h(nameOf(lab))}</h2><p class="professor">${h(lab.department)}</p>${lab.summary?`<p class="summary">${h(lab.summary)}</p>`:''}${tags(lab.topics.filter(t=>t.weight!=='secondary'))}<a class="small-link" href="${h(lab.url)}" target="_blank" rel="noopener noreferrer">연구실 홈페이지 ↗</a><details><summary>연구 내용과 출처</summary>${evidence(lab.evidence)}</details><details><summary>추천 정보 유의사항</summary><p class="micro">현재 모집 여부와 연구실 분위기는 확인되지 않았어요. ${concerns.length ? '일부 자료는 내용이 부족하거나 추가 확인이 필요합니다.' : ''} 교수별 자료가 공동 홈페이지를 공유할 수 있어요.</p></details></div><div class="sidebar-actions"><button class="primary full" data-action="results">다른 연구실 보기 <span>→</span></button><button class="secondary full" data-action="saved">나의 탐색 보기</button><p class="micro">${state.session.user?'수강 표시와 메모는 계정에 자동 저장돼요.':'수강 표시와 메모는 자동 저장돼요. 다른 연구실 상세는 로그인 후 볼 수 있어요.'}</p></div></aside><section class="detail-main"><div class="eyebrow">STEP 02</div><h2>연관 과목 수강 여부</h2><p class="sub">이 연구실의 연구와 연결되는 과목이에요. 수강한 과목을 표시해 주세요.<br>수강한 과목이 없어도 연구 가이드를 볼 수 있어요.</p><div class="selection-head"><input id="course-filter" type="search" aria-label="연관 과목 찾기" placeholder="과목명·코드로 찾기"><span class="selection-count"><b id="selected-count">${state.selected.size}</b>개 수강 표시</span></div><p class="micro">연관 과목 ${lab.courses.length}개 · 공식 필수과목 목록이 아닙니다.</p><div class="course-list">${lab.courses.length ? lab.courses.map(courseItem).join('') : '<div class="empty"><p>보유한 자료에서 연관 과목을 찾지 못했어요. 수강 선택 없이 연구 내용부터 살펴볼 수 있습니다.</p></div>'}</div><p id="course-filter-empty" class="micro" hidden>조건에 맞는 과목이 없어요.</p><div class="selection-actions"><p>수강 여부만 반영해요.<br>숙련도나 지원 자격은 판단하지 않아요.</p><button class="primary" data-action="guide">${state.guide?'연구 가이드 다시 보기':'연구 가이드 보기'} <span>→</span></button></div><p id="dirty-notice" class="dirty-notice" hidden>수강 선택이 바뀌었어요. 가이드를 다시 확인해 주세요.</p><div id="guide-content">${state.guide?guideHTML(state.guide):''}</div><section class="save-panel"><h3>탐색 메모</h3><p>관심 이유, 추가로 확인할 점 등을 적어 두세요. 입력 내용은 자동 저장돼요.</p><textarea id="note" aria-label="탐색 메모" maxlength="2000" placeholder="예: 센서 데이터 처리 방식이 궁금함">${h(state.note)}</textarea><div class="save-actions"><button class="secondary" data-action="save">${state.saved?'메모 저장':'후보 연구실로 저장'}</button></div></section>${communityHTML()}</section></div>`;
}
function topicHTML(topic) {
  return `<article class="topic-card"><span class="pill neutral">${h(topic.difficulty)}</span><h4>${h(topic.title)}</h4><p>${h(topic.basis)}</p><ol>${topic.steps.map(s=>`<li>${h(s)}</li>`).join('')}</ol>${topic.courses.length?`<div class="course-mini"><p>관련 과목</p>${topic.courses.map(c=>`<span class="pill neutral">${h(c.name)}</span>`).join(' ')}</div>`:''}${topic.self_study?`<p>${h(topic.self_study)}</p>`:''}<details><summary>근거 원문</summary>${evidence(topic.evidence)}</details></article>`;
}
function guideRow(kind, number, title, description, topics) {
  return `<section class="guide-row ${kind}" aria-labelledby="guide-${kind}"><header class="guide-row-head"><span class="guide-step">${number}</span><div><h3 id="guide-${kind}">${title}</h3><p>${description}</p></div></header>${topics.length?`<div class="topic-grid">${topics.map(topicHTML).join('')}</div>`:'<p class="micro">해당 연구 주제 없음</p>'}</section>`;
}
function guideHTML(guide) {
  return `<section class="guide"><div class="eyebrow">STEP 03</div><h2>연구 가이드</h2><div class="notice">${h(guide.notice)}</div><p class="micro">수강 표시: ${guide.selected_courses.length ? guide.selected_courses.map(c=>h(c.name)).join(' · ') : '없음 — 역량이 없다는 뜻은 아닙니다.'}</p>${guide.insufficient_evidence?'<div class="empty"><h3>연구 주제 제안 근거 부족</h3><p>연구실 원문과 관심 분야의 연결을 먼저 확인해 주세요. 자료에 없는 연구를 만들지는 않았습니다.</p></div>':`<div class="guide-rows">${guideRow('now','01','현재 수준에서 가능한 연구 주제','수강 경험과 공개 자료만으로 바로 시작할 수 있어요.',guide.start_now)}${guideRow('next','02','추가 학습 후 도전 가능한 연구 주제','관련 과목 학습과 자료 확인이 먼저 필요해요.',guide.prepare_next)}</div>`}</section>`;
}

function scheduleDraft() {
  draftUnsaved = true;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(() => {
    if (busy) { scheduleDraft(); return; }
    persist().catch(error => toast(error.message || '메모를 저장하지 못했어요. 잠시 후 다시 시도해 주세요.'));
  }, 650);
}
window.addEventListener('beforeunload', event => {
  if (draftUnsaved) { event.preventDefault(); event.returnValue = ''; }
});
let saving = Promise.resolve();
function persist(saved=state.saved) {
  const run = saving.then(() => persistNow(saved));
  saving = run.catch(() => {});
  return run;
}
async function persistNow(saved) {
  if (state.view!=='detail' || !state.lab) return;
  clearTimeout(draftTimer);
  state.note = $('#note')?.value ?? state.note;
  const fingerprint = JSON.stringify([[...state.selected], state.note]);
  await api('save', {lab_id:state.lab.id, selected_ids:[...state.selected], note:state.note, saved});
  draftUnsaved = fingerprint !== JSON.stringify([[...state.selected], state.note]);
  if (draftUnsaved) scheduleDraft();
  state.saved = saved;
  await refreshSession();
}
async function openLab(id, saveCurrent=true) {
  if (saveCurrent) await persist();
  try {
    const result=await api('explore',{lab_id:id});
    state.lab=result.lab; const existing=result.exploration;
    const offered=new Set(result.lab.courses.map(c=>c.id));
    state.selected=new Set((existing?.selected_ids || []).filter(id=>offered.has(id))); state.guide=existing?.guide || null; state.note=existing?.note || ''; state.saved=existing?.saved || false; state.dirty=false;
    if(existing?.stale_selection_dropped) toast(`이전에 표시한 수강 과목 ${existing.stale_selection_dropped}개는 현재 연관 과목 목록에 없어 해제했어요. 다시 확인해 주세요.`);
    state.community=await api(`community?lab_id=${encodeURIComponent(state.lab.id)}`);
    sessionStorage.setItem('curri-lab',state.lab.id); await refreshSession(); renderDetail();
  } catch(error) {
    if (error.code==='login_required') {if (main.querySelector('.loading')) renderHome();state.pendingLab=id;showAuth();} else throw error;
  }
}
async function showResults() {
  await persist();
  const profile=state.session.profile;
  if (!profile.interests) {renderHome();return;}
  state.results=(await api('search',profile)).labs; await refreshSession();renderResults();
}
async function renderSaved() {
  await persist(); await refreshSession();setView('saved');
  const records=state.session.explorations.filter(r=>r.lab), saved=records.filter(r=>r.saved), viewed=records.filter(r=>!r.saved);
  const group=(title,count,description,items)=>`<section class="saved-group"><div class="block-head"><h3>${title} <span class="count">${count}</span></h3><p class="micro">${description}</p></div><div class="saved-grid">${items.map(savedCard).join('')}</div></section>`;
  main.innerHTML=`${pageTop(0,'처음 화면','home')}<section class="page-heading"><div class="eyebrow">탐색 기록</div><h1>나의 탐색</h1><p>후보로 저장한 연구실과 살펴본 연구실 목록이에요.</p></section>${!state.session.user?'<div class="notice">이 브라우저의 비회원 세션에 저장되어 있어요. 로그인하면 계정으로 이어집니다. 쿠키를 지우면 비회원 기록에 다시 접근할 수 없어요.</div>':''}${records.length?`${saved.length?group('후보 연구실',saved.length,'직접 후보로 저장한 연구실',saved):''}${viewed.length?group('살펴본 연구실',viewed.length,'상세 화면을 열어본 연구실 · 자동 기록',viewed):''}`:'<div class="empty"><h3>탐색 기록 없음</h3><p>연구실 상세 화면을 열면 여기에 자동으로 기록되고, 후보 연구실로 저장할 수 있어요.</p><button class="secondary" data-action="results">추천 연구실 목록</button></div>'}`;
}
function savedCard(r) {
  return `<article class="saved-card ${r.saved?'is-saved':''}"><span class="pill neutral">${h(r.lab.department)}</span><h3>${h(nameOf(r.lab))}</h3><p class="micro">${r.selected_ids.length}개 수강 표시 · ${r.guide?'가이드 확인함':'탐색 중'}</p><div class="note">${h(r.note || '아직 메모가 없어요. 궁금한 점을 남겨보세요.')}</div>${r.previous_versions?.length?`<details><summary>이전 탐색 메모 ${r.previous_versions.length}개</summary>${r.previous_versions.map(v=>`<p class="micro">${h(v.note||'메모 없음')}</p>`).join('')}</details>`:''}<div class="actions"><button class="explore-button" data-action="explore" data-id="${h(r.lab_id)}">연구실 상세 보기 →</button><button class="text-button" data-action="${r.saved?'unsave':'keep'}" data-id="${h(r.lab_id)}">${r.saved?'후보에서 제외':'후보로 저장'}</button></div></article>`;
}
function showAuth(register=false) { state.register=register; updateAuth();$('#auth-error').textContent='';$('#auth-dialog').showModal(); }
function updateAuth() {
  const fields=$('#register-fields');
  fields.innerHTML=state.register?accountFields({school:'POSTECH'},'',false):'';fields.hidden=!state.register;
  $('#auth-dialog').classList.toggle('wide',state.register);
  $('#auth-title').textContent=state.register?'회원가입':'로그인';
  $('#auth-submit').textContent=state.register?'회원가입 →':'로그인 →';
  $('#auth-toggle').textContent=state.register?'계정이 있다면 로그인':'계정이 없다면 회원가입';
  const password=$('#auth-form input[name=password]');
  password.autocomplete=state.register?'new-password':'current-password';
  password.placeholder=state.register?'7자 이상':'비밀번호';
}
$('#auth-dialog').addEventListener('cancel',()=>{state.pendingLab=null;});
$('#auth-form').addEventListener('submit',event=>{
  // Read everything before action() disables the inputs (disabled fields are left out of FormData).
  event.preventDefault();const form=new FormData(event.target), account=state.register?readAccount(event.target):null;action(async()=>{
    $('#auth-error').textContent='';
    const register=state.register;
    try {
      const credentials={email:form.get('email'),password:form.get('password')};
      if(account) credentials.account=account;
      state.session=await api(register?'register':'login',credentials);header();
    } catch(error) {$('#auth-error').textContent=error.message;return;}
    $('#auth-dialog').close();event.target.reset();
    const next=state.pendingLab;state.pendingLab=null;
    if(next) await openLab(next,false);
    else if(state.view==='saved') await renderSaved();
    else if(state.view==='detail'&&state.lab) await openLab(state.lab.id,false);
    else if(['board','inbox','profile'].includes(state.view)) await showView(state.view);
    const carried=state.session.explorations.some(r=>r.lab);
    toast(register?`환영해요, ${state.session.user.nickname}님.${carried?' 살펴본 연구실을 나의 탐색으로 이어왔어요.':''}`:(carried?'살펴본 연구실을 나의 탐색에 그대로 이어왔어요.':`${state.session.user.nickname||''}님, 다시 만나 반가워요.`));
  });
});
document.addEventListener('submit',event=>{
  if(communitySubmit(event))return;
  if(event.target.id!=='interest-form')return;
  event.preventDefault();const form=new FormData(event.target);
  action(async()=>{state.results=(await api('search',{interests:form.get('interests'),goal:form.get('goal')})).labs;await refreshSession();renderResults();});
});
document.addEventListener('input',event=>{
  if(event.target.id==='lab-filter' || event.target.id==='course-filter'){
    const isLab=event.target.id==='lab-filter', query=event.target.value.trim().toLowerCase();let visible=0;
    document.querySelectorAll(isLab?'[data-search-text]':'[data-course-search]').forEach(row=>{const text=isLab?row.dataset.searchText:row.dataset.courseSearch;row.hidden=!text.includes(query);if(!row.hidden)visible++;});
    const empty=$(isLab?'#filter-empty':'#course-filter-empty');if(empty)empty.hidden=visible>0;
  }
  if(event.target.classList.contains('tag-filter')){
    const query=event.target.value.trim().toLowerCase();
    event.target.closest('.field').querySelectorAll('.tag-option').forEach(option=>{option.hidden=!option.dataset.label.includes(query);});
  }
  if(event.target.id==='board-filter')applyBoardFilter();
  if(event.target.id==='note'){state.note=event.target.value;scheduleDraft();}
});
document.addEventListener('change',event=>{
  if(event.target.id==='board-dept'){applyBoardFilter();return;}
  if(event.target.name==='interest_tags'){const field=event.target.closest('.field');field.querySelector('.tag-count').textContent=field.querySelectorAll('[name=interest_tags]:checked').length;return;}
  const id=event.target.dataset.courseId;if(!id)return;
  if(event.target.checked)state.selected.add(id);else state.selected.delete(id);
  $('#selected-count').textContent=state.selected.size;
  if(state.guide){state.guide=null;$('#guide-content').innerHTML='';$('#dirty-notice').hidden=false;}
  state.dirty=true; scheduleDraft();
});
document.addEventListener('click',event=>{
  const button=event.target.closest('[data-action]');if(!button || busy)return;
  const name=button.dataset.action;
  if(name==='example'){$('#interests').value=button.dataset.value;$('#interests').focus();return;}
  if(name==='toggle-auth'){state.register=!state.register;updateAuth();return;}
  if(name==='close-auth'){$('#auth-dialog').close();state.pendingLab=null;return;}
  if(name==='close-sheet'){$('#sheet-dialog').close();return;}
  if(name==='board-lab'){state.boardLab=state.boardLab===button.dataset.id?'':button.dataset.id;applyBoardFilter();return;}
  if(name==='write-review'){openReviewForm();return;}
  if(name==='contact'){openContact(Number(button.dataset.id));return;}
  action(async()=>{
    if(name==='home'){await persist();renderHome();}
    else if(name==='results')await showResults();
    else if(name==='explore')await openLab(button.dataset.id);
    else if(name==='saved')await renderSaved();
    else if(name==='account'){
      if($('#sheet-dialog').open)$('#sheet-dialog').close();
      await persist();
      if(state.session?.user) await showView('profile');
      else showAuth();
    }
    else if(name==='logout'){state.session=await api('logout',{});header();state.lab=null;state.guide=null;state.thread=null;sessionStorage.removeItem('curri-lab');renderHome();toast('로그아웃했어요. 계정의 저장 내용은 유지됩니다.');}
    else if(name==='board'||name==='inbox'){await persist();await showView(name);}
    else if(name==='open-thread'){state.thread=Number(button.dataset.id);await renderInbox();}
    else if(name==='inbox-list'){state.thread=null;await renderInbox();}
    else if(name==='delete-review'){
      if(!confirm('이 연구실에 남긴 후기를 삭제할까요?'))return;
      state.community=await api('review/delete',{lab_id:state.lab.id});refreshCommunity();toast('후기를 삭제했어요.');
    }
    else if(name==='guide'){
      await persist();state.guide=(await api('guide',{lab_id:state.lab.id,selected_ids:[...state.selected]})).guide;state.dirty=false;await refreshSession();renderDetail();$('#guide-content').scrollIntoView({behavior:'smooth',block:'start'});
    }
    else if(name==='save'){await persist(true);button.textContent='메모 저장';toast('후보 연구실로 저장했어요. 나의 탐색에서 다시 볼 수 있어요.');}
    else if(name==='unsave'||name==='keep'){
      const record=state.session.explorations.find(r=>r.lab_id===button.dataset.id);
      if(!record){await renderSaved();return;}
      await api('save',{lab_id:record.lab_id,selected_ids:record.selected_ids,note:record.note,saved:name==='keep'});await renderSaved();
      toast(name==='keep'?'후보 연구실로 저장했어요.':'후보에서 제외했어요. 살펴본 연구실에는 계속 남아 있어요.');
    }
    else if(name==='retry')await boot();
  });
});
// ---- Community: personal profile, research-participation reviews, graduate contact ----
const DEPARTMENTS = ['수학과','물리학과','화학과','생명과학과','신소재공학과','기계공학과','산업경영공학과','전자전기공학과','컴퓨터공학과','화학공학과','IT융합공학과','반도체공학과','기타'];
const GRADES = ['1학년','2학년','3학년','4학년 이상','휴학·기타'];
const GOAL_LABELS = {explore:'아직 알아보는 중', research:'연구참여', graduate:'연구실 진학'};
function stars(value) { const n=Math.round(value||0); return `<span class="stars" aria-label="5점 중 ${h(value)}점">${'★'.repeat(n)}<span class="stars-off">${'★'.repeat(5-n)}</span></span>`; }
function monthOf(ts) { const d=new Date(ts*1000); return `${d.getFullYear()}.${String(d.getMonth()+1).padStart(2,'0')}`; }
function timeOf(ts) { return new Date(ts*1000).toLocaleString('ko-KR',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}); }
function options(list, selected) { return '<option value="">선택 안 함</option>'+list.map(v=>`<option ${v===selected?'selected':''}>${h(v)}</option>`).join(''); }

function accountFields(a, nickname, openOptional=true) {
  const tags=new Set(a.interest_tags||[]);
  const ordered=[...state.concepts].sort((x,y)=>tags.has(y.id)-tags.has(x.id));
  return `<fieldset class="form-section"><legend>필수 정보</legend><div class="form-grid"><label>이름(실명)<input name="real_name" required minlength="2" maxlength="40" autocomplete="name" value="${h(a.real_name)}"></label><label>별명 <small>서비스에서 보이는 이름</small><input name="nickname" required minlength="2" maxlength="20" pattern="[^\\s@&lt;&gt;]+" title="공백, @, &lt;, &gt; 없이 2~20자" value="${h(nickname)}" placeholder="예: 지곡동다람쥐"></label></div><label>학교<input name="school" required minlength="2" maxlength="60" autocomplete="organization" value="${h(a.school)}"></label><div class="field"><span class="field-label">관심 분야${ordered.length?` <small>태그 1개 이상 또는 직접 입력 · <b class="tag-count">${tags.size}</b>개 선택</small>`:''}</span>${ordered.length?`<input type="search" class="tag-filter" aria-label="관심 분야 태그 찾기" placeholder="태그 찾기: 로봇, 반도체, 추천…"><div class="tag-picker">${ordered.map(c=>`<label class="tag-option" data-label="${h(c.ko.toLowerCase())}"><input type="checkbox" name="interest_tags" value="${h(c.id)}" ${tags.has(c.id)?'checked':''}><span>${h(c.ko)}</span></label>`).join('')}</div>`:''}<label class="sub-label">직접 입력<input name="interest_text" maxlength="300" ${ordered.length?'':'required minlength="2"'} value="${h(a.interest_text)}" placeholder="${ordered.length?'태그에 없는 관심을 자유롭게 적어 주세요':'예: 로봇 제어, 반도체 소자, 생명정보학'}"></label></div></fieldset><details class="optional" ${openOptional?'open':''}><summary>선택 정보 <small>선택 · 선배에게 연락할 때 함께 전달돼요</small></summary><div class="form-grid"><label>학과<select name="department">${options(DEPARTMENTS,a.department)}</select></label><label>복수전공·부전공<select name="second_major">${options(DEPARTMENTS,a.second_major)}</select></label><label>학년<select name="grade">${options(GRADES,a.grade)}</select></label><label>연구참여 목표<select name="goal"><option value="">선택 안 함</option>${Object.entries(GOAL_LABELS).map(([v,l])=>`<option value="${v}" ${a.goal===v?'selected':''}>${l}</option>`).join('')}</select></label></div><label>희망 시기<input name="timing" maxlength="60" value="${h(a.timing)}" placeholder="예: 2027 겨울방학부터"></label><label>한 줄 소개<input name="headline" maxlength="80" value="${h(a.headline)}" placeholder="예: 센서 데이터로 세상을 이해하고 싶은 3학년"></label><label>자기소개 · 하고 싶은 말<textarea name="intro" maxlength="1500" placeholder="관심을 갖게 된 계기, 해본 프로젝트, 선배에게 하고 싶은 말 등 자유롭게 적어 주세요.">${h(a.intro)}</textarea></label></details>`;
}
function readAccount(form) {
  const data=new FormData(form), out={interest_tags:data.getAll('interest_tags')};
  for (const key of ['real_name','nickname','school','interest_text','department','second_major','grade','goal','timing','headline','intro']) out[key]=data.get(key)||'';
  return out;
}

async function showView(view) {
  await persist();
  if (view==='board') await renderBoard();
  else if (!state.session?.user) { renderHome(); showAuth(); }
  else if (view==='inbox') await renderInbox();
  else await renderProfile();
}
async function renderProfile() {
  await refreshSession(); const user=state.session.user;
  if (!user) { renderHome(); showAuth(); return; }
  setView('profile'); const a=user.account||{};
  main.innerHTML=`<section class="page-heading"><div class="eyebrow">계정</div><h1>내 프로필</h1><p>후기에는 별명과 학과·학년만 보여요. 선배에게 쪽지를 보내면 이름·이메일과 아래 프로필이 그 선배에게 함께 전달돼요.</p></section>${user.profile_complete?'':'<div class="notice strong">필수 항목(이름·별명·학교·관심 분야)을 채우면 연구참여 후기 작성과 선배 연락을 할 수 있어요.</div>'}${user.role==='graduate'?`<div class="notice">연구실 선배 계정이에요 · ${h(a.program)} · ${h(a.research)}<br>연구실 상세의 선배 소개에는 이름·과정·연구 분야·한 줄 소개와, 로그인한 사용자에게만 이메일이 보여요.</div>`:''}<form id="profile-form" class="profile-form"><label>이메일 <small>로그인에 쓰는 주소는 바꿀 수 없어요</small><input value="${h(user.email)}" disabled></label>${accountFields(a,user.nickname||'',true)}<div class="profile-actions"><button type="submit" class="primary">프로필 저장 <span>→</span></button><button type="button" class="text-button" data-action="logout">로그아웃</button></div></form>`;
}

function reviewCard(r, withLab=false) {
  const labels=state.community?.rating_labels||state.board?.rating_labels||{};
  const values=Object.values(r.ratings), avg=values.reduce((a,b)=>a+b,0)/values.length;
  const who=[r.author.department,r.author.grade].filter(Boolean).join(' ');
  const attrs=withLab?`data-review-lab="${h(r.lab_id)}" data-dept="${h(r.lab.department)}" data-search-text="${h((nameOf(r.lab)+' '+r.lab.department+' '+r.activity+' '+r.good+' '+r.recommend_for).toLowerCase())}"`:'';
  return `<article class="review-card" ${attrs}><div class="review-head"><div><b>${h(r.author.nickname)}</b>${who?`<span class="micro"> · ${h(who)}</span>`:''}</div><span class="review-score">${stars(avg)} ${avg.toFixed(1)}</span></div>${withLab?`<p class="review-lab">${h(nameOf(r.lab))} <span>${h(r.lab.department)}</span></p>`:''}<div class="tag-list"><span class="pill neutral">${h(r.term)}</span><span class="pill neutral">${h(r.duration)}</span><span class="pill">연구참여 완료 · 자기 신고</span></div><dl class="review-ratings">${Object.entries(labels).map(([k,l])=>`<div><dt>${h(l)}</dt><dd>${stars(r.ratings[k])}</dd></div>`).join('')}</dl><div class="review-body"><h5>했던 일</h5><p>${h(r.activity)}</p><h5>좋았던 점</h5><p>${h(r.good)}</p>${r.improve?`<h5>아쉬운 점</h5><p>${h(r.improve)}</p>`:''}${r.recommend_for?`<h5>이런 학생에게 추천해요</h5><p>${h(r.recommend_for)}</p>`:''}</div><div class="review-foot"><span class="micro">${monthOf(r.created)} 작성</span>${r.mine&&!withLab?'<span><button class="text-button" data-action="write-review">수정</button> · <button class="text-button" data-action="delete-review">삭제</button></span>':''}${withLab?`<button class="explore-button" data-action="explore" data-id="${h(r.lab_id)}">연구실 상세 보기 →</button>`:''}</div></article>`;
}
function seniorCard(g) {
  const action=state.session?.user?.role==='graduate'?'':`<button class="explore-button" data-action="${g.thread_id?'open-thread':'contact'}" data-id="${g.thread_id||g.id}">${g.thread_id?'대화 이어가기 →':'쪽지 보내기 →'}</button>`;
  return `<article class="senior-card"><div class="avatar" aria-hidden="true">${h(g.name.slice(0,1))}</div><div class="senior-info"><h4>${h(g.name)} <span>${h(g.program)}</span></h4><p class="research">${h(g.research)}</p>${g.interests.length?`<div class="tag-list">${g.interests.map(t=>`<span class="pill neutral">${h(t)}</span>`).join('')}</div>`:''}${g.headline?`<p class="headline">“${h(g.headline)}”</p>`:''}<p class="micro email">${g.email?`✉ ${h(g.email)}`:'✉ 이메일은 로그인 후 확인'}</p>${action}</div></article>`;
}
function communityHTML() {
  const c=state.community;
  if (!c || c.lab_id!==state.lab?.id) return '<section id="community" class="community"></section>';
  const s=c.summary;
  const write=c.viewer.role==='graduate'?'':`<button class="secondary" data-action="write-review">${c.my_review?'내 후기 수정':'후기 작성'}</button>`;
  const summary=s.count?`<div class="review-summary"><div class="overall"><b>${s.overall.toFixed(1)}</b>${stars(s.overall)}<span class="micro">후기 ${s.count}개 평균</span></div><dl class="review-ratings">${Object.entries(c.rating_labels).map(([k,l])=>`<div><dt>${h(l)}</dt><dd>${stars(s.averages[k])} <span class="micro">${s.averages[k].toFixed(1)}</span></dd></div>`).join('')}</dl></div><div class="review-list">${c.reviews.map(r=>reviewCard(r)).join('')}</div>`:'<div class="empty small"><p>아직 이 연구실의 연구참여 후기가 없어요. 참여를 마쳤다면 첫 후기를 남겨 주세요.</p></div>';
  const seniors=c.graduates.length?`<div class="senior-grid">${c.graduates.map(seniorCard).join('')}</div>`:'<div class="empty small"><p>아직 연락을 허락한 선배가 없어요. 연구실 홈페이지의 연락처를 확인해 보세요.</p></div>';
  return `<section id="community" class="community"><div class="eyebrow">커뮤니티</div><h2>재학생 선배 · 연구참여 후기</h2><p class="sub">연락을 허락한 이 연구실 재학생 선배와, 연구참여를 마친 학부생의 후기예요.</p><div class="community-block"><div class="block-head"><h3>재학생 선배 <span class="count">${c.graduates.length}</span></h3></div>${seniors}</div><div class="community-block"><div class="block-head"><h3>연구참여 후기 <span class="count">${s.count}</span></h3>${write}</div>${summary}</div><p class="micro">후기는 참여한 학생의 자기 신고 경험이며 연구실의 공식 정보나 현재 모집 여부가 아니에요. 선배 정보는 본인이 공개에 동의한 내용만 보여요.</p></section>`;
}
function refreshCommunity() { const section=$('#community'); if (section) section.outerHTML=communityHTML(); }

function openSheet(html) { $('#sheet-body').innerHTML=html; $('#sheet-dialog').showModal(); }
function requireMember(purpose) {
  const user=state.session?.user;
  if (!user) { toast(`${purpose} 로그인해 주세요.`); showAuth(); return false; }
  if (!user.profile_complete) { toast('필수 프로필(이름·별명·학교·관심 분야)을 먼저 완성해 주세요.'); action(()=>showView('profile')); return false; }
  return true;
}
function openReviewForm() {
  if (!requireMember('후기를 남기려면')) return;
  if (state.session.user.role==='graduate') { toast('선배 계정은 연구참여 후기를 작성할 수 없어요.'); return; }
  const r=state.community.my_review, labels=state.community.rating_labels;
  const ratings=Object.entries(labels).map(([k,l])=>`<div class="rating-row"><span>${h(l)}${k==='workload'?' <small>5 = 적절했어요</small>':''}</span><div class="rating-input">${[1,2,3,4,5].map(v=>`<label><input type="radio" name="rating-${k}" value="${v}" required ${r?.ratings[k]===v?'checked':''}><span>${v}</span></label>`).join('')}</div></div>`).join('');
  openSheet(`<div class="eyebrow">커뮤니티</div><h2 id="sheet-title">연구참여 후기 작성</h2><p class="sheet-sub">${h(nameOf(state.lab))} · ${h(state.lab.department)}</p><form id="review-form"><label class="check"><input type="checkbox" name="completed" required ${r?'checked':''}><span>이 연구실에서 학부생 연구참여를 마쳤어요.</span></label><div class="form-grid"><label>참여 시기<input name="term" required minlength="2" maxlength="40" value="${h(r?.term)}" placeholder="예: 2025 여름방학"></label><label>참여 기간<input name="duration" required maxlength="40" value="${h(r?.duration)}" placeholder="예: 8주, 한 학기"></label></div><fieldset class="rating-set"><legend>항목별 평가 <small>1 아쉬웠어요 · 5 아주 좋았어요</small></legend>${ratings}</fieldset><label>했던 일<textarea name="activity" required minlength="10" maxlength="800" placeholder="맡았던 일, 세미나·미팅 방식 등">${h(r?.activity)}</textarea></label><label>좋았던 점<textarea name="good" required minlength="10" maxlength="1500">${h(r?.good)}</textarea></label><label>아쉬운 점 <small>선택</small><textarea name="improve" maxlength="1500" placeholder="다음 참여자가 미리 알면 좋을 점">${h(r?.improve)}</textarea></label><label>이런 학생에게 추천해요 <small>선택</small><input name="recommend_for" maxlength="300" value="${h(r?.recommend_for)}"></label><p class="micro">후기에는 별명과 학과·학년만 표시돼요. 실명과 이메일은 공개되지 않아요.</p><p id="sheet-error" class="error" role="alert"></p><button class="primary full" type="submit">${r?'후기 수정':'후기 등록'} <span>→</span></button></form>`);
}
function openContact(id) {
  if (!requireMember('선배에게 연락하려면')) return;
  const g=state.community.graduates.find(x=>x.id===id); if (!g) return;
  const user=state.session.user, a=user.account;
  const greeting=`안녕하세요, ${g.name} 선배님. ${[a.department,a.grade,user.nickname].filter(Boolean).join(' ')}입니다. 3분커리에서 연구실을 알아보다 연락드려요.\n\n`;
  openSheet(`<div class="eyebrow">선배 연락</div><h2 id="sheet-title">쪽지 작성 · ${h(g.name)} 선배</h2><p class="sheet-sub">${h(nameOf(state.lab))} · ${h(g.program)} · ${h(g.research)}</p><form id="contact-form" data-id="${g.id}"><label>제목<input name="subject" required minlength="2" maxlength="80" value="${h((g.research.split(' · ')[0]||'연구실')+' 연구참여 관련 질문')}"></label><label>내용<textarea name="body" required minlength="10" maxlength="2000" placeholder="간단한 자기소개와 궁금한 점을 구체적으로 적으면 답장받기 쉬워요.">${h(greeting)}</textarea></label><div class="share-preview"><p class="micro">쪽지와 함께 선배에게 전달되는 내 정보</p><p><b>${h(a.real_name)}</b> (${h(user.nickname)}) · ${h(user.email)}<br>${h([a.school,a.department,a.grade].filter(Boolean).join(' · '))}${a.headline?`<br>“${h(a.headline)}”`:''}</p><button type="button" class="text-button" data-action="account">프로필 수정</button></div><p class="micro">선배는 연구 일정에 따라 답장이 늦거나 어려울 수 있어요. 답장은 쪽지함에서 확인할 수 있어요.</p><p id="sheet-error" class="error" role="alert"></p><button class="primary full" type="submit">쪽지 보내기 <span>→</span></button></form>`);
}

async function renderBoard() {
  state.board=await api('reviews'); state.boardLab=''; setView('board');
  const b=state.board, depts=[...new Set(b.reviews.map(r=>r.lab.department))].sort();
  main.innerHTML=`<section class="page-heading"><div class="eyebrow">커뮤니티</div><h1>연구참여 후기</h1><p>학부생 연구참여를 마친 학생들이 남긴 연구실별 후기예요.</p></section>${b.labs.length?`<div class="board-labs" aria-label="후기가 있는 연구실">${b.labs.map(l=>`<button class="lab-chip" data-action="board-lab" data-id="${h(l.lab.id)}" aria-pressed="false"><b>${h(nameOf(l.lab))}</b><span>${stars(l.overall)} ${l.overall.toFixed(1)} · ${l.count}개</span></button>`).join('')}</div>`:''}<div class="results-toolbar"><p>후기 <strong id="board-count">${b.reviews.length}</strong>개 · 연구실 ${b.labs.length}곳</p><div class="board-filters"><select id="board-dept" aria-label="학과로 좁히기"><option value="">전체 학과</option>${depts.map(d=>`<option>${h(d)}</option>`).join('')}</select><input id="board-filter" type="search" aria-label="후기 검색" placeholder="교수명·연구 내용으로 찾기"></div></div>${b.reviews.length?`<div class="review-grid">${b.reviews.map(r=>reviewCard(r,true)).join('')}</div><p id="board-empty" class="notice" hidden>조건에 맞는 후기가 없어요.</p>`:'<div class="empty"><h3>등록된 후기 없음</h3><p>연구참여를 마쳤다면 연구실 상세 화면에서 첫 후기를 남겨 주세요.</p></div>'}<div class="notice">후기는 참여한 학생의 자기 신고 경험이며 연구실의 공식 정보나 현재 모집 여부가 아니에요. 시기와 사람에 따라 경험은 다를 수 있어요.</div>`;
}
function applyBoardFilter() {
  const query=($('#board-filter')?.value||'').trim().toLowerCase(), dept=$('#board-dept')?.value||''; let visible=0;
  document.querySelectorAll('[data-review-lab]').forEach(card=>{card.hidden=!(card.dataset.searchText.includes(query)&&(!dept||card.dataset.dept===dept)&&(!state.boardLab||card.dataset.reviewLab===state.boardLab));if(!card.hidden)visible++;});
  document.querySelectorAll('.lab-chip').forEach(chip=>chip.setAttribute('aria-pressed',String(chip.dataset.id===state.boardLab)));
  if ($('#board-count')) $('#board-count').textContent=visible;
  if ($('#board-empty')) $('#board-empty').hidden=visible>0;
}

function threadItem(t, active) {
  const o=t.other, title=o.nickname?`${h(o.nickname)} <span>${h(o.name)}</span>`:`${h(o.name)} <span>선배</span>`;
  const sub=o.nickname?[o.department,o.grade].filter(Boolean).join(' '):(t.lab?nameOf(t.lab):o.program);
  return `<button class="thread-item ${t.id===active?'active':''}" data-action="open-thread" data-id="${t.id}"><span class="thread-title"><b>${title}</b>${t.unread?`<span class="badge" aria-label="안 읽은 쪽지">${t.unread}</span>`:''}</span><span class="micro">${h(sub)}</span><span class="thread-subject">${h(t.subject)}</span><span class="thread-preview">${t.last?.mine?'나: ':''}${h(t.last?.body)}</span><span class="micro">${t.last?timeOf(t.last.created):''}</span></button>`;
}
function threadHTML(t) {
  const o=t.other, graduate=t.role==='graduate';
  const profile=graduate?`<details class="sender-profile" open><summary>보낸 학생의 프로필</summary><dl>${[['이름',o.name],['별명',o.nickname],['이메일',o.email],['학교',o.school],['학과',[o.department,o.second_major&&`복수전공 ${o.second_major}`].filter(Boolean).join(' · ')],['학년',o.grade],['목표',o.goal],['희망 시기',o.timing],['한 줄 소개',o.headline],['관심 분야',[...o.interests,o.interest_text].filter(Boolean).join(', ')],['자기소개',o.intro]].filter(([,v])=>v).map(([k,v])=>`<div><dt>${k}</dt><dd>${h(v)}</dd></div>`).join('')}</dl></details>`:`<p class="thread-contact"><b>${h(o.name)} 선배</b> · ${h(o.program)} · ${h(o.research)}<br><span class="micro">✉ ${h(o.email)}</span></p>`;
  return `<header class="thread-head"><button class="back mobile-only" data-action="inbox-list">← 대화 목록</button><h2>${h(t.subject)}</h2>${t.lab?`<p class="micro">${h(nameOf(t.lab))} · ${h(t.lab.department)}</p>`:''}${profile}</header><div class="messages">${t.messages.map(m=>`<div class="message ${m.mine?'mine':''}"><p>${h(m.body)}</p><span class="micro">${m.mine?'나':h(graduate?o.nickname:o.name)} · ${timeOf(m.created)}</span></div>`).join('')}</div><form id="reply-form" data-id="${t.id}" class="reply-form"><textarea name="body" required maxlength="2000" aria-label="답장" placeholder="${graduate?'후배에게 답장하기':'선배에게 답장하기'}"></textarea><button class="primary" type="submit">보내기 <span>→</span></button></form>`;
}
async function renderInbox() {
  await persist();
  if (!state.session?.user) { renderHome(); showAuth(); return; }
  const box=await api('inbox');
  if (!box.threads.some(t=>t.id===state.thread)) state.thread=null;
  if (!state.thread && box.threads.length && window.innerWidth>850) state.thread=box.threads[0].id;
  const thread=state.thread?await api(`thread?id=${state.thread}`):null;
  if (thread) box.threads.forEach(t=>{ if (t.id===thread.id) t.unread=0; });
  await refreshSession(); setView('inbox');
  const graduate=box.role==='graduate';
  main.innerHTML=`<section class="page-heading"><div class="eyebrow">선배 연락</div><h1>쪽지함</h1><p>${graduate?'연구실을 알아보는 후배들이 보낸 쪽지예요. 보낸 학생의 프로필을 함께 확인할 수 있어요.':'선배와 나눈 대화예요. 연구실 상세의 ‘재학 중인 선배’에서 새 쪽지를 보낼 수 있어요.'}</p></section>${box.threads.length?`<div class="inbox-layout ${thread?'has-thread':''}"><aside class="thread-list" aria-label="대화 목록">${box.threads.map(t=>threadItem(t,thread?.id)).join('')}</aside><section class="thread-view">${thread?threadHTML(thread):'<div class="empty small"><p>대화를 선택해 주세요.</p></div>'}</section></div>`:`<div class="empty"><h3>주고받은 쪽지 없음</h3><p>${graduate?'후배가 쪽지를 보내면 여기에 표시돼요.':'연구실 상세 화면의 ‘재학 중인 선배’에서 쪽지를 보내 보세요.'}</p>${graduate?'':'<button class="secondary" data-action="results">추천 연구실 목록</button>'}</div>`}`;
  const messages=$('.messages'); if (messages) messages.scrollTop=messages.scrollHeight;
}

function communitySubmit(event) {
  const form=event.target, id=form.id;
  if (!['profile-form','review-form','contact-form','reply-form'].includes(id)) return false;
  event.preventDefault(); const data=new FormData(form), account=id==='profile-form'?readAccount(form):null;
  action(async()=>{
    try {
      if (id==='profile-form') { state.session=await api('account',account); header(); await renderProfile(); toast('프로필을 저장했어요.'); }
      else if (id==='review-form') {
        const ratings=Object.fromEntries(Object.keys(state.community.rating_labels).map(k=>[k,Number(data.get(`rating-${k}`))]));
        state.community=await api('review',{lab_id:state.lab.id,completed:data.get('completed')==='on',term:data.get('term'),duration:data.get('duration'),activity:data.get('activity'),good:data.get('good'),improve:data.get('improve'),recommend_for:data.get('recommend_for'),ratings});
        $('#sheet-dialog').close(); refreshCommunity(); toast('후기를 남겼어요. 다음 학생에게 큰 도움이 될 거예요.');
      }
      else if (id==='contact-form') {
        await api('contact',{graduate_id:Number(form.dataset.id),subject:data.get('subject'),body:data.get('body')});
        state.community=await api(`community?lab_id=${encodeURIComponent(state.lab.id)}`);
        $('#sheet-dialog').close(); refreshCommunity(); toast('쪽지를 보냈어요. 답장은 쪽지함에서 확인할 수 있어요.');
      }
      else { state.thread=Number(form.dataset.id); await api('reply',{thread_id:state.thread,body:data.get('body')}); await renderInbox(); }
    } catch (error) {
      if (error.code==='login_required') { $('#sheet-dialog').close(); showAuth(); }
      else if (error.code==='profile_required') { $('#sheet-dialog').close(); toast(error.message); await renderProfile(); }
      else if ($('#sheet-dialog').open) $('#sheet-error').textContent=error.message;
      else throw error;
    }
  });
  return true;
}

async function boot() {
  await refreshSession();
  state.concepts=(await api('concepts')).concepts;
  const view=sessionStorage.getItem('curri-view'), lab=sessionStorage.getItem('curri-lab');
  if(view==='detail' && lab){
    try { await openLab(lab,false); }
    catch(error) { sessionStorage.removeItem('curri-lab'); renderHome(); toast(error.message); }
  }
  else if(view==='board' || (['inbox','profile'].includes(view) && state.session.user))await showView(view);
  else if(view==='saved')await renderSaved();
  else if(view==='results' && state.session.profile.interests)await showResults();
  else renderHome();
}
boot().catch(error=>{main.innerHTML=`<div class="empty"><h3>연결 오류</h3><p>${h(error.message)}</p><button class="secondary" data-action="retry">다시 시도</button></div>`;});
