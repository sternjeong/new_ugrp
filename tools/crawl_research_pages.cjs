/* Crawl lab and personal sites for their research text: home page, the "Research" menu page,
 * its sub-pages (research areas) and in-page tabs. No LLM is involved; the same input gives the
 * same output. Case numbers refer to data/curation/CASES.md.
 *
 *   node tools/crawl_research_pages.cjs --pilot      (Playwright from .local/pw, see docs/DEVELOPMENT.md)
 *   ... --all            every link in the review queue (verified links win)   [full run]
 *   ... --key <key>      one professor
 *   ... --limit N  --force  --retry-errors (only sites whose last result is an error)  --out <path>  --workers N (default 2)
 *
 * Input: data/curation/queue.json (candidate links), data/curation/advisors.jsonl (verified links).
 * Output: one JSON line per SITE (start URL) in .local/crawl/research_pages.jsonl; a site shared by
 * several professors (a joint lab, A-05) is crawled once and lists every advisor_id. Resumable:
 * sites already in the output are skipped unless --force. Progress goes to stdout, one line per site,
 * and a status summary is printed at the end.
 *
 * Rules:
 *   - same-site links are judged on the FINAL url after redirects, ignoring "www." (C-01)
 *   - the research menu item must match a whole label: "Researchers" is not "Research" (C-02)
 *   - sub-menu items (menu nesting depth) are research areas (C-04); people/board/video items are not (C-05)
 *   - a research menu item that is a script link (javascript:GoPage(...)) is clicked through (C-10)
 *   - in-page tabs (href="#id" / aria-controls) are read from their panels without clicking; tab labels
 *     become areas when there is no sub-menu (C-06)
 *   - thin pages are never stitched to other pages (C-03)
 *   - pages are scrolled so lazy sections render (C-08); frames are read for text and links (C-07)
 *   - lines repeated on two or more fetched pages of a site are site chrome and are dropped (C-09)
 *   - the home page's own text is kept as a separate block, since some labs introduce research there
 *   - image file-name lines are dropped; image count and alt texts are kept, image-heavy pages flagged (B-05)
 */
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
// Playwright: PLAYWRIGHT_MODULE, else the workspace install .local/pw (survives Codespace restarts, E-05), else global.
const LOCAL_PW = path.join(ROOT, '.local/pw/node_modules/playwright');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || (fs.existsSync(LOCAL_PW) ? LOCAL_PW : 'playwright'));
const args = process.argv.slice(2);
const opt = name => args.includes(name);
const val = (name, d) => (args.includes(name) ? args[args.indexOf(name) + 1] : d);
const OUT = path.resolve(ROOT, val('--out', '.local/crawl/research_pages.jsonl'));
const LIMIT = Number(val('--limit', 0));
const WORKERS = Math.max(1, Number(val('--workers', 2)));
const SETTLE_MS = 2500, NAV_TIMEOUT = 30000, MAX_AREAS = 12;

const RESEARCH_LABEL = /^(research|researches|research areas?|research topics?|research interests?|research projects?|projects?|연구|연구\s*분야|연구\s*소개|연구\s*내용|연구\s*주제|연구\s*활동|연구\s*영역)$/i;
const NOT_AREA = /^(researchers?|members?|people|students?|alumni|staffs?|professors?|pi|news|notice|board|gallery|photos?|contact|videos?|tutorial.*|publications?|patents?|equipments?|facilit(y|ies)|구성원|연구원|교수|학생|졸업생|공지.*|게시판|갤러리|사진|연락처|논문|특허|장비)$/i;
const IMAGE_LINE = /^[^\s/]+\.(png|jpe?g|gif|svg|webp|bmp)$/i;

const hostOf = u => { try { return new URL(u).host.toLowerCase().replace(/^www\./, ''); } catch { return ''; } };
const clean = t => (t || '').replace(/[​ ﻿]/g, ' ').replace(/[ \t]+/g, ' ').trim();
const normUrl = u => (u || '').trim().replace(/#.*$/, '').replace(/\/+$/, '').replace(/^https?:\/\/(www\.)?/i, '').toLowerCase();

async function open(page, url) {
  try { await page.goto(url, { waitUntil: 'domcontentloaded', timeout: NAV_TIMEOUT }); }
  catch (e) {
    // a page that redirects itself (meta refresh, script) can interrupt our navigation: wait and try once more (C-18)
    if (!/interrupted by another navigation/.test(String(e.message))) throw e;
    await page.waitForLoadState('domcontentloaded', { timeout: NAV_TIMEOUT }).catch(() => {});
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: NAV_TIMEOUT });
  }
  await settle(page);
}
async function settle(page) {
  await page.waitForTimeout(SETTLE_MS);
  for (let i = 0; i < 10; i++) { await page.mouse.wheel(0, 2500).catch(() => {}); await page.waitForTimeout(120); }
}

// Text, tabs and images of the current page, frames included.
async function readPage(page) {
  const out = { lines: [], tabs: [], images: 0, alts: [] };
  for (const frame of page.frames()) {
    let r;
    try {
      r = await frame.evaluate(() => {
        const body = document.body; if (!body) return null;
        const chrome = 'header, footer, nav, script, style, noscript, svg, iframe, #SITE_HEADER, #SITE_FOOTER, [role=navigation]';
        // in-page tabs: a link or control pointing at another element of this page (its panel)
        const tabs = [], seen = new Set();
        for (const el of body.querySelectorAll('a[href^="#"], [aria-controls], [role=tab]')) {
          if (el.closest('header, footer, nav')) continue;
          const id = (el.getAttribute('aria-controls') || (el.getAttribute('href') || '').slice(1)).trim();
          if (!id || seen.has(id) || /^(none|top|cms-content|content|main|wrap)$/i.test(id)) continue;
          const panel = document.getElementById(id); if (!panel || panel.contains(el)) continue;
          const label = (el.textContent || '').replace(/\s+/g, ' ').trim();
          const text = (panel.textContent || '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim();
          if (label.length < 2 || label.length > 80 || text.length < 80) continue;
          seen.add(id); tabs.push({ label, text });
        }
        const imgs = [...body.querySelectorAll('img')].filter(i => !i.closest(chrome) && i.naturalWidth > 80);
        const copy = body.cloneNode(true);
        copy.querySelectorAll(chrome).forEach(e => e.remove());
        copy.style.cssText = 'position:absolute;left:-99999px;top:0;width:1200px';
        document.documentElement.appendChild(copy);
        const t = copy.innerText; copy.remove();
        return { text: t, tabs, images: imgs.length, alts: imgs.map(i => (i.alt || '').trim()).filter(Boolean) };
      });
    } catch { continue; }   // cross-origin or detached frame
    if (!r) continue;
    out.lines.push(...r.text.split('\n').map(clean).filter(l => l && !IMAGE_LINE.test(l)));
    out.tabs.push(...r.tabs.map(t => ({ label: t.label, lines: t.text.split('\n').map(clean).filter(l => l && !IMAGE_LINE.test(l)) })));
    out.images += r.images;
    out.alts.push(...r.alts.filter(a => !IMAGE_LINE.test(a)));
  }
  return out;
}

async function menuLinks(page) {
  const all = [];
  for (const frame of page.frames()) {
    try {
      const ls = await frame.$$eval('a[href]', as => as.map((a, i) => {
        let depth = 0; for (let e = a.parentElement; e; e = e.parentElement) if (e.tagName === 'LI') depth++;
        return { i, text: (a.textContent || '').replace(/\s+/g, ' ').trim(), href: a.href, raw: a.getAttribute('href') || '', depth,
          inNav: !!a.closest('nav, header, [role=navigation], [role=menu], [role=menubar]') };
      }));
      all.push(...ls.map(l => ({ ...l, frame })));
    } catch { /* cross-origin frame */ }
  }
  return all;
}

function researchMenu(links, host) {
  const usable = l => /^javascript:/i.test(l.raw) || (hostOf(l.href) === host && !/^(mailto|tel):/i.test(l.href));
  const site = links.filter(usable);
  let best = null;
  site.forEach((top, i) => {
    if (!RESEARCH_LABEL.test(top.text)) return;
    const kids = [];
    for (const l of site.slice(i + 1)) {
      if (l.frame !== top.frame || l.depth <= top.depth) break;   // left the sub-menu
      if (!l.text || NOT_AREA.test(l.text) || kids.some(k => k.href === l.href && k.text === l.text)) continue;
      if (l.href.split('#')[0] === top.href.split('#')[0] && !/^javascript:/i.test(l.raw)) continue;
      kids.push(l);
    }
    if (!best || kids.length > best.kids.length || (kids.length === best.kids.length && top.inNav && !best.top.inNav)) best = { top, kids };
  });
  return best;
}

// Go to a menu item: an ordinary link is opened; a script link is clicked (C-10).
async function follow(page, item, homeUrl) {
  if (!/^javascript:/i.test(item.raw)) { await open(page, item.href); return page.url(); }
  await open(page, homeUrl);
  const frame = page.frames().find(f => f.url() === item.frame.url()) || page.mainFrame();
  const link = (await frame.$$('a[href]'))[item.i];
  if (!link) throw new Error('메뉴 링크를 다시 찾지 못함');
  await Promise.all([page.waitForLoadState('domcontentloaded').catch(() => {}), link.click({ timeout: 5000 })]);
  await settle(page);
  return page.url();
}

async function crawlSite(page, target) {
  const rec = { url: target.url, advisor_ids: target.advisorIds, names: target.names, verified: target.verified,
    final_url: null, research_url: null, status: 'ok', error: null, home: '', overview: '', areas: [], tabs: [],
    area_source: null, images: 0, image_alts: [], image_heavy: false, crawled_at: new Date().toISOString() };
  try { await open(page, target.url); }
  catch (e) { return { ...rec, status: 'error', error: '접속 실패: ' + String(e.message).split('\n')[0] }; }
  rec.final_url = page.url();
  if (/accounts\.google\.com/.test(rec.final_url)) return { ...rec, status: 'private' };   // C-13
  const host = hostOf(rec.final_url);
  const pages = [{ name: '__home__', url: rec.final_url, ...(await readPage(page)) }];
  const menu = researchMenu(await menuLinks(page), host);
  if (menu) {
    try {
      const url = await follow(page, menu.top, rec.final_url);
      rec.research_url = url;
      if (normUrl(url) !== normUrl(rec.final_url)) pages.push({ name: '__research__', url, ...(await readPage(page)) });
    } catch (e) { rec.error = '연구 메뉴 열기 실패: ' + String(e.message).split('\n')[0]; }
    for (const k of menu.kids.slice(0, MAX_AREAS)) {
      try { const url = await follow(page, k, rec.final_url); pages.push({ name: k.text, url, ...(await readPage(page)) }); }
      catch (e) { pages.push({ name: k.text, url: k.href, lines: [], tabs: [], images: 0, alts: [], error: String(e.message).split('\n')[0] }); }
    }
  } else rec.status = 'no_research_menu';

  // site chrome: a line found on two or more fetched pages (C-09)
  const count = new Map();
  for (const p of pages) for (const l of new Set(p.lines)) count.set(l, (count.get(l) || 0) + 1);
  const own = p => p.lines.filter(l => count.get(l) < 2).join('\n');
  rec.home = own(pages[0]);
  const research = pages.find(p => p.name === '__research__');
  rec.overview = research ? own(research) : '';
  rec.areas = pages.filter(p => !p.name.startsWith('__')).map(p => ({ name: p.name, url: p.url, text: own(p), error: p.error || null }));
  const tabPages = research ? [research, ...pages.filter(p => !p.name.startsWith('__'))] : [pages[0]];
  rec.tabs = tabPages.flatMap(p => p.tabs.map(t => ({ page: p.url, label: t.label, text: t.lines.join('\n') })));
  rec.area_source = rec.areas.length ? 'submenu' : rec.tabs.length && research ? 'tabs' : null;
  rec.images = pages.reduce((n, p) => n + p.images, 0);
  rec.image_alts = [...new Set(pages.flatMap(p => p.alts))].slice(0, 50);
  const textChars = rec.overview.length + rec.areas.reduce((n, a) => n + a.text.length, 0) + rec.tabs.reduce((n, t) => n + t.text.length, 0);
  rec.image_heavy = rec.images >= 3 && textChars < 1500;
  if (!rec.home && !textChars) rec.status = 'empty';
  return rec;
}

function targets() {
  const queue = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/curation/queue.json'), 'utf8')).entries;
  const verified = new Map();
  const advisorsFile = path.join(ROOT, 'data/curation/advisors.jsonl');
  if (fs.existsSync(advisorsFile)) for (const l of fs.readFileSync(advisorsFile, 'utf8').split('\n').filter(Boolean)) {
    const r = JSON.parse(l); if (r.lab_url) verified.set(r.advisor_id, r.lab_url.split(/\s*,\s*/).filter(Boolean));
  }
  const pick = queue.filter(e => (opt('--all') ? true : opt('--key') ? e.key === val('--key') : e.pilot));
  const sites = new Map();
  for (const e of pick) {
    const urls = verified.get(e.advisor_id) || e.links.map(l => l.url);
    for (const url of urls) {
      const k = normUrl(url); if (!k) continue;
      const s = sites.get(k) || { url, advisorIds: [], names: [], verified: false };
      if (!s.advisorIds.includes(e.advisor_id)) { s.advisorIds.push(e.advisor_id); s.names.push(e.display_name); }
      s.verified = s.verified || verified.has(e.advisor_id);
      sites.set(k, s);
    }
  }
  return [...sites.values()];
}

(async () => {
  let todo = targets();
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  const existing = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').split('\n').filter(Boolean).map(l => JSON.parse(l)) : [];
  // which sites to (re)crawl: new ones, plus all (--force) or failed ones (--retry-errors)
  const last = new Map(existing.map(r => [normUrl(r.url), r]));
  todo = todo.filter(t => {
    const r = last.get(normUrl(t.url));
    return !r || opt('--force') || (opt('--retry-errors') && r.status === 'error');
  });
  if (LIMIT) todo = todo.slice(0, LIMIT);
  // drop only the old lines of sites that will really be crawled again in this run
  const redo = new Set(todo.map(t => normUrl(t.url)));
  if (existing.some(r => redo.has(normUrl(r.url))))
    fs.writeFileSync(OUT, existing.filter(r => !redo.has(normUrl(r.url))).map(r => JSON.stringify(r) + '\n').join(''));
  console.log(`대상 ${todo.length}곳(사이트 단위) → ${path.relative(ROOT, OUT)} · 동시 ${WORKERS}개`);
  const browser = await chromium.launch({ headless: true });
  const statuses = {};
  let n = 0;
  async function worker() {
    while (todo.length) {
      const t = todo.shift();
      // a fresh browser context per site: a site that keeps navigating on its own must not
      // break the next sites (C-18: 175 cascading errors in the first full run)
      const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, ignoreHTTPSErrors: true });
      const page = await context.newPage();
      page.on('dialog', d => d.dismiss().catch(() => {}));
      let rec;
      try { rec = await crawlSite(page, t); }
      catch (e) { rec = { url: t.url, advisor_ids: t.advisorIds, names: t.names, status: 'error', error: String(e.message).split('\n')[0], crawled_at: new Date().toISOString() }; }
      await context.close().catch(() => {});
      fs.appendFileSync(OUT, JSON.stringify(rec) + '\n');
      statuses[rec.status] = (statuses[rec.status] || 0) + 1;
      const parts = [rec.status, `분야 ${(rec.areas || []).length}`, `탭 ${(rec.tabs || []).length}`];
      if (rec.image_heavy) parts.push('그림 위주');
      if (rec.error) parts.push(rec.error.slice(0, 60));
      console.log(`[${++n}] ${t.names[0].slice(0, 30)} | ${parts.join(' | ')}`);
    }
  }
  await Promise.all(Array.from({ length: WORKERS }, worker));
  await browser.close();
  console.log('완료:', JSON.stringify(statuses));
})();
