#!/usr/bin/env node
/*
 * Render team-shared documents to PDF: docs/team/src/<name>.html -> docs/team/<name>.pdf
 *
 *   node tools/build_team_docs.cjs            # all sources
 *   node tools/build_team_docs.cjs <name>     # one source (file name without .html)
 *
 * Uses Playwright from PLAYWRIGHT_MODULE or .local/pw (same as the crawler, case E-05).
 * Pretendard is injected from curri/static/fonts so the PDF does not depend on system fonts.
 */
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'docs/team/src');
const OUT = path.join(ROOT, 'docs/team');
const PW = process.env.PLAYWRIGHT_MODULE || path.join(ROOT, '.local/pw/node_modules/playwright');

function fontCss() {
  const css = fs.readFileSync(path.join(ROOT, 'curri/static/fonts.css'), 'utf8');
  return css.replace(/url\(\/fonts\//g, `url(${pathToFileURL(path.join(ROOT, 'curri/static/fonts')).href}/`);
}

(async () => {
  let chromium;
  try { ({ chromium } = require(PW)); } catch (e) {
    console.error(`Playwright not found at ${PW}. See docs/DEVELOPMENT.md (crawler setup).`);
    process.exit(1);
  }
  const only = process.argv[2];
  const names = fs.readdirSync(SRC).filter(f => f.endsWith('.html')).map(f => f.slice(0, -5))
    .filter(n => !only || n === only);
  if (!names.length) { console.error('no source documents'); process.exit(1); }
  const browser = await chromium.launch();
  const page = await browser.newPage();
  for (const name of names) {
    await page.goto(pathToFileURL(path.join(SRC, `${name}.html`)).href, { waitUntil: 'load' });
    await page.addStyleTag({ content: fontCss() });
    // unicode-range subsets load lazily: force layout, then wait until every face in use has loaded
    await page.evaluate(async () => { document.body.getBoundingClientRect(); await document.fonts.ready; });
    const loaded = await page.evaluate(() => [...document.fonts].filter(f => f.status === 'loaded').length);
    if (!loaded) console.warn(`${name}: Pretendard did not load, system fonts used`);
    const out = path.join(OUT, `${name}.pdf`);
    await page.pdf({
      path: out, format: 'A4', printBackground: true, preferCSSPageSize: true,
      displayHeaderFooter: true, headerTemplate: '<span></span>',
      footerTemplate: '<div style="width:100%;font-size:8px;color:#5B6E72;text-align:center;font-family:monospace"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    });
    console.log(`${path.relative(ROOT, out)}`);
  }
  await browser.close();
})();
