// 화면 맨 위에서 아래로 끌어당기면 새로고침한다. 홈 화면에 추가한 앱(스탠드얼론)은 브라우저의 기본 당겨서 새로고침이 없기 때문이다.
(() => {
  if (!('ontouchstart' in window)) return;
  const NEED = 80, MAX = 110;
  const bar = document.createElement('div');
  bar.className = 'ptr'; bar.setAttribute('aria-hidden', 'true'); bar.textContent = '↓';
  document.addEventListener('DOMContentLoaded', () => document.body.append(bar));
  let y0 = null, pull = 0, busy = false;
  const show = (px, ready) => { bar.style.setProperty('--pull', px + 'px'); bar.classList.toggle('on', px > 4); bar.classList.toggle('ready', ready); bar.textContent = ready ? '놓으면 새로고침' : '↓'; };
  document.addEventListener('touchstart', e => {
    const t = e.target;
    const blocked = busy || e.touches.length !== 1 || document.querySelector('dialog[open]') || (t.closest && t.closest('textarea, input, select, [contenteditable]'));
    y0 = !blocked && (window.scrollY || document.documentElement.scrollTop) <= 0 ? e.touches[0].clientY : null; pull = 0;
  }, {passive: true});
  document.addEventListener('touchmove', e => {
    if (y0 === null) return;
    const dy = e.touches[0].clientY - y0;
    if (dy <= 0) { if (pull) show(0, false); pull = 0; return; }
    if ((window.scrollY || document.documentElement.scrollTop) > 0) { y0 = null; show(0, false); return; }
    pull = Math.min(MAX, dy * 0.5); show(pull, pull >= NEED * 0.5);
  }, {passive: true});
  const end = () => {
    if (y0 === null) return;
    const go = pull >= NEED * 0.5; y0 = null;
    if (go) { busy = true; show(48, true); bar.textContent = '새로고침 중…'; setTimeout(() => location.reload(), 150); }
    else show(0, false);
    pull = 0;
  };
  document.addEventListener('touchend', end, {passive: true});
  document.addEventListener('touchcancel', end, {passive: true});
})();
