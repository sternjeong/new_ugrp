/* 중간보고서용 시제품 화면 캡처. 새 DB로 띄운 서버와 로컬 검증 페이지를 찍는다.
 * 사용: CURRI_URL=http://127.0.0.1:8011 node docs/midterm-report/capture_screenshots.cjs
 * 결과: docs/midterm-report/screenshots/*.png (2배율) */
const path = require('node:path');
const fs = require('node:fs');
const root = path.resolve(__dirname, '../..');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || path.join(root, '.local/pw/node_modules/playwright'));
const base = process.env.CURRI_URL || 'http://127.0.0.1:8011';
const out = path.join(__dirname, 'screenshots');
const reviewPage = path.join(root, '.local/curation_review.html');
const advisors = path.join(root, 'data/curation/advisors.jsonl');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const shot = (page, name, opts = {}) => page.screenshot({ path: path.join(out, name), ...opts });
  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
    const page = await ctx.newPage();
    await page.goto(base);
    await page.locator('#interests').waitFor();
    await page.locator('#interests').fill('생명과학과 AI');
    await shot(page, '01-home.png');

    await page.getByRole('button', { name: '연구실 추천 받기' }).click();
    await page.locator('.lab-card').first().waitFor();
    await page.waitForTimeout(500);
    await shot(page, '02-results.png');
    await shot(page, '02-results-full.png', { fullPage: true });

    const card = page.locator('.lab-card').filter({ has: page.getByRole('heading', { name: '곽수하 연구실', exact: true }) });
    await card.getByRole('button', { name: '연구실 상세 보기' }).click();
    await page.locator('[data-course-id]').first().waitFor();
    await page.waitForTimeout(500);
    await shot(page, '03-lab-detail.png');
    const boxes = page.locator('[data-course-id]');
    for (let i = 0; i < Math.min(3, await boxes.count()); i++) await boxes.nth(i).check();
    await page.locator('#note').fill('영상 연구에서 쓰는 접근법을 비교해 보고 싶어요.');
    await page.locator('[data-course-id]').first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    await shot(page, '04-courses.png');

    await page.getByRole('button', { name: '연구 가이드 보기' }).click();
    await page.locator('.guide-rows').waitFor();
    await page.waitForTimeout(600);
    await page.locator('.guide-rows').scrollIntoViewIfNeeded();
    await page.evaluate(() => window.scrollBy(0, -120));
    await shot(page, '05-guide.png');
    await shot(page, '05-detail-full.png', { fullPage: true });

    await page.getByRole('button', { name: '후보 연구실로 저장' }).click();
    await page.waitForFunction(() => document.querySelector('#saved-count').textContent === '1');
    await page.waitForTimeout(6000); // 토스트(5.5초)가 사라진 뒤 찍는다
    await page.locator('header nav').getByRole('button', { name: /나의 탐색/ }).click();
    await page.locator('.saved-card').first().waitFor();
    await page.waitForTimeout(400);
    await shot(page, '06-saved.png');

    await page.getByRole('button', { name: '연구참여 후기' }).click();
    await page.locator('.review-grid .review-card').first().waitFor();
    await page.waitForTimeout(400);
    await shot(page, '07-reviews-dummy.png');
    await ctx.close();

    const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
    const m = await mobile.newPage();
    await m.goto(base);
    await m.locator('#interests').waitFor();
    await m.locator('#interests').fill('로봇과 자율주행');
    await shot(m, '08-mobile-home.png');
    await m.getByRole('button', { name: '연구실 추천 받기' }).click();
    await m.locator('.lab-card').first().waitFor();
    await m.waitForTimeout(400);
    await shot(m, '08-mobile-results.png');
    await mobile.close();

    const bctx = await browser.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2 });
    const bm = await bctx.newPage();
    await bm.goto('file://' + path.join(__dirname, 'business-model.html'));
    await bm.evaluate(() => document.fonts.ready);
    await bm.locator('.canvas').screenshot({ path: path.join(__dirname, 'business-model.png') });
    await bctx.close();

    if (fs.existsSync(reviewPage)) {
      const rctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
      const r = await rctx.newPage();
      await r.goto('file://' + reviewPage);
      await r.waitForTimeout(1500);
      const input = r.locator('input[type=file]').first();
      if (await input.count()) { await input.setInputFiles(advisors); await r.waitForTimeout(7000); }
      // 크롤링 본문을 확보한 교수를 열어 STEP 02의 크롤링 덩어리까지 보이게 한다.
      await r.locator('select').nth(1).selectOption('good');
      await r.waitForTimeout(500);
      await r.locator('#list > *').filter({ hasText: '교수' }).first().click();
      await r.waitForTimeout(800);
      const step2 = r.getByText('STEP 02', { exact: true }).first();
      await step2.scrollIntoViewIfNeeded();
      await r.evaluate(() => window.scrollBy(0, 200));
      await r.waitForTimeout(400);
      await shot(r, '10-curation-crawl-blocks.png');
      await rctx.close();
    }
  } finally { await browser.close(); }
  console.log('saved to', out);
})().catch(e => { console.error(e); process.exit(1); });
