'use strict';
const $ = (selector) => document.querySelector(selector);
const main = $('#main');
const h = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state = {session: null, results: [], lab: null, selected: new Set(), guide: null, note: '', saved: false, dirty: false, view: 'home', pendingLab: null, register: false};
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
  $('#saved-count').textContent = state.session?.explorations.filter(e => e.saved).length || 0;
  $('#account').textContent = state.session?.user ? '로그아웃 ↗' : '로그인 ↗';
}
function setView(view) { state.view = view; sessionStorage.setItem('curri-view', view); main.focus({preventScroll:true}); window.scrollTo({top:0, behavior:'instant'}); }
function nameOf(lab) { return lab.professors.map(p => p.split(' (')[0]).join(' · ') + ' 연구실'; }
function tags(topics) { return `<div class="tag-list">${topics.map(t => `<span class="pill ${t.role === 'method' ? 'method' : ''}">${h(t.label)}</span>`).join('')}</div>`; }
function evidence(items, count=items.length) { return items.slice(0,count).map(e => `<div class="evidence"><p>${h(e.text)}</p>${e.urls.map((url,i) => `<a href="${h(url)}" target="_blank" rel="noopener noreferrer">원문 ${e.urls.length > 1 ? i+1 : ''} ↗</a>`).join('')}</div>`).join(''); }
function steps(active) { return `<div class="steps"><${active===1?'b':'span'}>01 연구실</${active===1?'b':'span'}><span>—</span><${active===2?'b':'span'}>02 수강 경험</${active===2?'b':'span'}><span>—</span><${active===3?'b':'span'}>03 나의 가이드</${active===3?'b':'span'}></div>`; }
function pageTop(active, label='연구실 목록으로', back='results') { return `<div class="page-top"><button class="back" data-action="${back}">← ${label}</button>${steps(active)}</div>`; }

function renderHome() {
  setView('home');
  const profile = state.session?.profile || {};
  main.innerHTML = `<section class="hero"><div><div class="eyebrow">A LITTLE CURIOSITY, A NEW POSSIBILITY</div><h1>내 관심이<br><em>연구가 되는 곳.</em></h1><p class="hero-copy">좋아하는 것에서 시작해 보세요.<br>나와 연결되는 연구실을 발견하고,<br>어떤 연구를 해볼 수 있을지 하나씩 알아가요.</p><div class="hero-proof"><div class="tiny-avatars" aria-hidden="true"><span>✳</span><span>↗</span><span>✦</span></div><span>첫 연구실 탐색은 로그인 없이, 끝까지.</span></div></div><form id="interest-form" class="input-card"><h2>요즘, 무엇이 궁금한가요?</h2><p class="sub">관심 분야도, 재미있었던 수업도 좋아요.</p><label for="interests">관심 분야 또는 고민<textarea id="interests" name="interests" required minlength="2" maxlength="500" placeholder="예: 로봇이 스스로 주변을 인식하고 움직이는 게 신기해요. 센서 데이터로 판단하는 연구를 해보고 싶어요.">${h(profile.interests || '')}</textarea></label><div class="chips"><button type="button" class="chip" data-action="example" data-value="로봇과 자율주행">+ 로봇·자율주행</button><button type="button" class="chip" data-action="example" data-value="반도체 소자와 공정">+ 반도체·소자</button><button type="button" class="chip" data-action="example" data-value="추천 시스템과 강화학습">+ 추천·강화학습</button><button type="button" class="chip" data-action="example" data-value="AI를 안전하고 믿을 수 있게 만드는 연구">+ AI 안전성</button></div><label>어떤 탐색을 하고 있나요?</label><div class="goal-row">${[['explore','아직 알아보는 중'],['research','연구참여'],['graduate','연구실 진학']].map(([value,label]) => `<label><input type="radio" name="goal" value="${value}" ${(profile.goal || 'explore')===value?'checked':''}><span>${label}</span></label>`).join('')}</div><button class="primary full" type="submit">나와 연결되는 연구실 찾기 <span>↗</span></button><p class="card-bottom">지금 모든 경험을 정리할 필요는 없어요.</p><p class="micro scope">현재 자료 범위: 컴퓨터공학·전자전기·IT융합·반도체공학 연구실 60곳과 15개 학과 계열 과목 419개. 다른 학과 연구실은 아직 포함되지 않았어요.</p></form></section><section class="how"><div class="section-label">YOUR NEXT STEPS</div><div class="how-grid"><div class="how-item"><span class="step-icon">↗</span><div><h3>관심에서 연구실로</h3><p>익숙한 관심과 예상 못 한 연결을<br>추천 이유와 함께 만나보세요.</p></div></div><div class="how-item"><span class="step-icon">≋</span><div><h3>배운 것에서 가능성으로</h3><p>연관 과목 중 들은 과목을 표시하고<br>현재의 준비를 살펴보세요.</p></div></div><div class="how-item"><span class="step-icon">✳</span><div><h3>가능성에서 나의 선택으로</h3><p>시도할 연구와 더 배울 것을 확인하고<br>나만의 후보를 남겨보세요.</p></div></div></div></section><div class="bottom-note"><span>준비가 부족해도 괜찮아요. 새로운 관심으로 확장할 가능성도 함께 찾아요.</span><span>POSTECH 학생을 위한 첫 프로토타입 ↗</span></div>`;
}

function labCard(lab,index) {
  return `<article class="lab-card" data-search-text="${h((nameOf(lab)+' '+lab.department+' '+lab.topics.map(t=>t.label).join(' ')).toLowerCase())}"><div class="lab-meta"><span>${h(lab.department)}</span><span class="lab-number">${String(index+1).padStart(2,'0')}</span></div><h3>${h(nameOf(lab))}</h3><p class="professor">${h(lab.professors.join(' · '))}</p>${lab.summary?`<p class="summary">${h(lab.summary)}</p>`:''}${tags(lab.topics.filter(t=>lab.matched_topics.includes(t.id)))}<p class="reason">${h(lab.reason)}</p><details><summary>어떤 내용을 보고 연결했나요?</summary>${evidence(lab.evidence,2)}</details><div class="card-action"><a href="${h(lab.url)}" target="_blank" rel="noopener noreferrer">연구실 홈페이지 ↗</a><button class="explore-button" data-action="explore" data-id="${h(lab.id)}">이 연구실 알아보기 →</button></div></article>`;
}
function renderResults() {
  setView('results');
  main.innerHTML = `${pageTop(1,'관심 수정하기','home')}<section class="page-heading"><div class="eyebrow">FOLLOW YOUR CURIOSITY</div><h1>관심에서 이어지는, 새로운 가능성.</h1><p>하나씩 살펴보세요. 잘 맞는 이유와 앞으로 준비할 것을 함께 알아갈 수 있어요.</p><div class="interest-line"><span class="pill neutral">${h(state.session.profile.interests)}</span><span class="micro">주제는 연구의 대상 또는 방법으로 연결될 수 있어요.</span></div></section><div class="results-toolbar"><p>연결 근거를 찾은 연구실 <strong>${state.results.length}</strong>곳</p><input id="lab-filter" type="search" aria-label="결과 안에서 연구실 찾기" placeholder="교수명·연구 분야로 좁혀보기"></div>${state.results.length ? `<div class="labs-grid">${state.results.map(labCard).join('')}</div><p id="filter-empty" class="notice" hidden>검색 조건에 맞는 연구실이 없어요.</p>` : '<div class="empty"><h3>지금 자료에서는 연결 근거를 찾지 못했어요.</h3><p>관심이 잘못된 것은 아니에요. 현재 자료는 컴퓨터공학·전자전기·IT융합·반도체공학 연구실 60곳에 한정되어 있어요. 다른 학과 연구실은 아직 포함되지 않았고, 관심을 다른 표현으로 적어보셔도 좋아요.</p><button class="secondary" data-action="home">관심 다시 적기</button></div>'}<div class="notice">이 목록은 수집된 연구 내용과 관심을 연결한 탐색 후보입니다. 현재 모집이나 참여 가능성을 보장하지 않아요. 자료 범위는 컴퓨터공학·전자전기·IT융합·반도체공학 연구실 60곳이며, 그 안에서도 전체 교수진은 아닙니다.</div>`;
}

function courseItem(course) {
  return `<article class="course-item" data-course-search="${h((course.name+' '+course.code).toLowerCase())}"><label><input type="checkbox" data-course-id="${h(course.id)}" ${state.selected.has(course.id)?'checked':''}><div><span class="course-name">${h(course.name)}</span><span class="course-code">${h(course.code)}</span><p class="course-reason">${h(course.reason)}</p></div></label><details><summary>연결 근거 보기${course.quality_flags.includes('compound_course_code_not_split')?' · 복합 코드 확인 필요':''}</summary><div class="evidence"><p>${h(course.evidence)}</p></div></details></article>`;
}
function renderDetail() {
  setView('detail'); const lab=state.lab;
  const concerns = lab.quality_flags.filter(f => !['collection_date_unknown','recruitment_status_unverified'].includes(f));
  main.innerHTML = `${pageTop(state.guide?3:2)}<div class="detail-layout"><aside class="lab-sidebar"><div class="section-label">YOUR EXPLORATION</div><h2>${h(nameOf(lab))}</h2><p class="professor">${h(lab.department)}</p>${lab.summary?`<p class="summary">${h(lab.summary)}</p>`:''}${tags(lab.topics.filter(t=>t.weight!=='secondary'))}<a class="small-link" href="${h(lab.url)}" target="_blank" rel="noopener noreferrer">홈페이지에서 더 알아보기 ↗</a><details><summary>연구 내용과 출처</summary>${evidence(lab.evidence)}</details><details><summary>추천을 읽기 전에</summary><p class="micro">현재 모집 여부와 연구실 분위기는 확인되지 않았어요. ${concerns.length ? '일부 자료는 내용이 부족하거나 추가 확인이 필요합니다.' : ''} 교수별 자료가 공동 홈페이지를 공유할 수 있어요.</p></details><p class="micro">${state.session.user?'로그인한 계정에 탐색을 이어갑니다.':'첫 연구실은 로그인 없이 끝까지 볼 수 있어요.'}</p></aside><section class="detail-main"><div class="eyebrow">CONNECT WHAT YOU HAVE LEARNED</div><h2>배운 것에서, 시작해 볼까요?</h2><p class="sub">이 연구실의 연구와 연결되는 과목이에요. 들은 과목을 표시해 주세요.<br>아직 듣지 않았어도 괜찮아요. 앞으로의 준비를 함께 살펴볼게요.</p><div class="selection-head"><input id="course-filter" type="search" aria-label="연관 과목 찾기" placeholder="과목명·코드로 찾기"><span class="selection-count"><b id="selected-count">${state.selected.size}</b>개 수강 표시</span></div><p class="micro">연관 과목 ${lab.courses.length}개 · 공식 필수과목 목록이 아닙니다.</p><div class="course-list">${lab.courses.length ? lab.courses.map(courseItem).join('') : '<div class="empty"><p>보유한 자료에서 연관 과목을 찾지 못했어요. 수강 선택 없이 연구 내용부터 살펴볼 수 있습니다.</p></div>'}</div><p id="course-filter-empty" class="micro" hidden>조건에 맞는 과목이 없어요.</p><div class="selection-actions"><p>수강 경험은 출발점이에요.<br>실제 숙련도나 지원 자격을 판단하지 않아요.</p><button class="primary" data-action="guide">${state.guide?'선택한 과목으로 다시 보기':'나의 연구 가이드 보기'} <span>→</span></button></div><p id="dirty-notice" class="dirty-notice" hidden>수강 선택이 바뀌었어요. 가이드를 다시 확인해 주세요.</p><div id="guide-content">${state.guide?guideHTML(state.guide):''}</div><section class="save-panel"><h3>내가 발견한 가능성을 남겨보세요.</h3><p>마음에 드는 이유, 더 알아보고 싶은 점을 짧게 적어보세요.</p><label for="note">탐색 메모<textarea id="note" maxlength="2000" placeholder="이 연구실이 궁금한 이유는…">${h(state.note)}</textarea></label><div class="save-actions"><button class="secondary" data-action="save">${state.saved?'메모 저장하기':'후보와 메모 저장'}</button><button class="text-button" data-action="results">다른 연구실도 알아보기 →</button></div></section></section></div>`;
}
function topicHTML(topic) {
  return `<article class="topic-card"><span class="pill neutral">${h(topic.difficulty)}</span><h4>${h(topic.title)}</h4><p>${h(topic.basis)}</p><ol>${topic.steps.map(s=>`<li>${h(s)}</li>`).join('')}</ol>${topic.courses.length?`<div class="course-mini"><p>연결되는 학습 과목</p>${topic.courses.map(c=>`<span class="pill neutral">${h(c.name)}</span>`).join(' ')}</div>`:''}${topic.self_study?`<p>${h(topic.self_study)}</p>`:''}<details><summary>이 방향과 연결한 원문</summary>${evidence(topic.evidence)}</details></article>`;
}
function guideHTML(guide) {
  return `<section class="guide"><div class="eyebrow">YOUR NEXT POSSIBILITIES</div><h2>지금의 나에서, 다음 연구로.</h2><div class="notice">${h(guide.notice)}</div><p class="micro">수강 표시: ${guide.selected_courses.length ? guide.selected_courses.map(c=>h(c.name)).join(' · ') : '없음 — 역량이 없다는 뜻은 아닙니다.'}</p>${guide.insufficient_evidence?'<div class="empty"><h3>구체적인 주제를 제안할 근거가 부족해요.</h3><p>연구실 원문과 관심 분야의 연결을 먼저 확인해 주세요. 자료에 없는 연구를 만들지는 않았습니다.</p></div>':`<div class="guide-columns"><section class="guide-column"><h3><span>01</span> 지금 시작할 탐색</h3>${guide.start_now.map(topicHTML).join('')}</section><section class="guide-column"><h3><span>02</span> 더 준비하고 도전할 연구</h3>${guide.prepare_next.map(topicHTML).join('')}</section></div>`}</section>`;
}

function scheduleDraft() {
  draftUnsaved = true;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(() => {
    if (busy) { scheduleDraft(); return; }
    action(async () => { await persist(); });
  }, 650);
}
window.addEventListener('beforeunload', event => {
  if (draftUnsaved) { event.preventDefault(); event.returnValue = ''; }
});
async function persist(saved=state.saved) {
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
    sessionStorage.setItem('curri-lab',state.lab.id); await refreshSession(); renderDetail();
  } catch(error) {
    if (error.code==='login_required') {if (!state.lab) renderHome();state.pendingLab=id;showAuth();} else throw error;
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
  const records=state.session.explorations.filter(r=>r.saved && r.lab);
  main.innerHTML=`${pageTop(1,'관심에서 다시 탐색','home')}<section class="page-heading"><div class="eyebrow">MY EXPLORATIONS</div><h1>내가 남긴 가능성들.</h1><p>하나씩 살펴보고, 나에게 맞는 후보 2~3곳을 남겨보세요.</p></section>${!state.session.user?'<div class="notice">이 브라우저의 비회원 세션에 저장되어 있어요. 로그인하면 계정으로 이어집니다. 쿠키를 지우면 비회원 기록에 다시 접근할 수 없어요.</div>':''}${records.length?`<div class="saved-grid">${records.map(r=>`<article class="saved-card"><span class="pill neutral">${h(r.lab.department)}</span><h3>${h(nameOf(r.lab))}</h3><p class="micro">${r.selected_ids.length}개 수강 표시 · ${r.guide?'가이드 확인함':'탐색 중'}</p><div class="note">${h(r.note || '아직 메모가 없어요. 궁금한 점을 남겨보세요.')}</div>${r.previous_versions?.length?`<details><summary>이전 탐색 메모 ${r.previous_versions.length}개</summary>${r.previous_versions.map(v=>`<p class="micro">${h(v.note||'메모 없음')}</p>`).join('')}</details>`:''}<div class="actions"><button class="explore-button" data-action="explore" data-id="${h(r.lab_id)}">탐색 이어보기 →</button><button class="text-button" data-action="unsave" data-id="${h(r.lab_id)}">후보에서 빼기</button></div></article>`).join('')}</div>`:'<div class="empty"><h3>아직 저장한 후보가 없어요.</h3><p>연구실을 살펴보고 마음에 남는 가능성을 저장해 보세요.</p><button class="secondary" data-action="results">연구실 살펴보기</button></div>'}`;
}
function showAuth() { state.register=false; updateAuth();$('#auth-error').textContent='';$('#auth-dialog').showModal(); }
function updateAuth() {
  $('#auth-submit').textContent=state.register?'계정 만들고 이어가기 →':'로그인하고 이어가기 →';
  $('#auth-toggle').textContent=state.register?'이미 계정이 있나요? 로그인':'처음 오셨나요? 계정 만들기';
  $('#auth-form input[name=password]').autocomplete=state.register?'new-password':'current-password';
}
$('#auth-dialog').addEventListener('cancel',()=>{state.pendingLab=null;});
$('#auth-form').addEventListener('submit',event=>{
  event.preventDefault();const form=new FormData(event.target);action(async()=>{
    $('#auth-error').textContent='';
    try {
      state.session=await api(state.register?'register':'login',{email:form.get('email'),password:form.get('password')});header();
      $('#auth-dialog').close();event.target.reset();
      const next=state.pendingLab;state.pendingLab=null;
      if(next) await openLab(next,false);
      else if(state.view==='saved') await renderSaved();
      else if(state.view==='detail') await openLab(state.lab.id,false);
      toast('첫 탐색을 그대로 이어왔어요. 이제 다른 연구실도 살펴보세요.');
    } catch(error) {$('#auth-error').textContent=error.message;}
  });
});
document.addEventListener('submit',event=>{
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
  if(event.target.id==='note'){state.note=event.target.value;scheduleDraft();}
});
document.addEventListener('change',event=>{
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
  action(async()=>{
    if(name==='home'){await persist();renderHome();}
    else if(name==='results')await showResults();
    else if(name==='explore')await openLab(button.dataset.id);
    else if(name==='saved')await renderSaved();
    else if(name==='account'){
      await persist();
      if(state.session?.user){state.session=await api('logout',{});header();state.lab=null;state.guide=null;sessionStorage.removeItem('curri-lab');renderHome();toast('로그아웃했어요. 계정의 저장 내용은 유지됩니다.');}
      else showAuth();
    }
    else if(name==='guide'){
      await persist();state.guide=(await api('guide',{lab_id:state.lab.id,selected_ids:[...state.selected]})).guide;state.dirty=false;await refreshSession();renderDetail();$('#guide-content').scrollIntoView({behavior:'smooth',block:'start'});
    }
    else if(name==='save'){await persist(true);button.textContent='메모 저장하기';toast('후보와 메모를 저장했어요. 나의 탐색에서 다시 볼 수 있어요.');}
    else if(name==='unsave'){
      const record=state.session.explorations.find(r=>r.lab_id===button.dataset.id);
      await api('save',{lab_id:record.lab_id,selected_ids:record.selected_ids,note:record.note,saved:false});await renderSaved();
    }
    else if(name==='retry')await boot();
  });
});
async function boot() {
  await refreshSession();
  const view=sessionStorage.getItem('curri-view'), lab=sessionStorage.getItem('curri-lab');
  if(view==='detail' && lab)await openLab(lab,false);
  else if(view==='saved')await renderSaved();
  else if(view==='results' && state.session.profile.interests)await showResults();
  else renderHome();
}
boot().catch(error=>{main.innerHTML=`<div class="empty"><h3>연결을 확인해 주세요.</h3><p>${h(error.message)}</p><button class="secondary" data-action="retry">다시 시도</button></div>`;});
