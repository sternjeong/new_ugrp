/* Full dataset acceptance; use a fresh, separate DB. */
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const base = process.env.CURRI_URL || 'http://127.0.0.1:8123';
(async () => {
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [1440, 390]) {
      const context = await browser.newContext({viewport:{width,height:900}});
      const page = await context.newPage();
      const errors=[];page.on('pageerror', e=>errors.push(e.message));
      await page.goto(base);
      await page.locator('#interests').fill('양자');
      await page.getByRole('button',{name:'연구실 추천 받기'}).click();
      await page.locator('.lab-card').first().waitFor();
      assert.ok(await page.locator('.lab-card').count()>1);
      await page.locator('.lab-card').first().getByRole('button',{name:'연구실 상세 보기'}).click();
      await page.locator('[data-course-id]').first().check();
      await page.locator('#note').fill('전체 데이터 메모');
      await page.getByRole('button',{name:'연구 가이드 보기'}).click();
      await page.locator('.guide-rows').waitFor();
      await page.getByRole('button',{name:'후보 연구실로 저장'}).click();
      await page.waitForFunction(()=>document.querySelector('#saved-count').textContent==='1');
      await page.reload();
      await page.locator('#note').waitFor();
      assert.equal(await page.locator('#note').inputValue(),'전체 데이터 메모');
      assert.equal(await page.locator('[data-course-id]:checked').count(),1);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.getByRole('button',{name:'다른 연구실 보기'}).click();
      await page.locator('.lab-card').nth(1).getByRole('button',{name:'연구실 상세 보기'}).click();
      await page.locator('#auth-dialog[open]').waitFor();
      await page.locator('#auth-toggle').click();
      await page.locator('#auth-form input[name=email]').fill(`full-${width}-${Date.now()}@example.com`);
      await page.locator('#auth-form input[name=password]').fill('valid-password');
      await page.locator('#auth-form input[name=real_name]').fill('전체 테스트');
      await page.locator('#auth-form input[name=nickname]').fill(`전체${width}`);
      await page.locator('#auth-form input[name=school]').fill('POSTECH');
      await page.locator('#auth-form input[name=interest_text]').fill('양자');
      await page.locator('#auth-submit').click();
      await page.waitForFunction(()=>!document.querySelector('#auth-dialog').open);
      await page.locator('.detail-layout').waitFor();
      await page.locator('header nav').getByRole('button',{name:/나의 탐색/}).click();
      await page.locator('.saved-card.is-saved').waitFor();
      assert.equal(await page.locator('.saved-card').count(),2);
      assert.ok((await page.locator('.saved-card.is-saved').innerText()).includes('전체 데이터 메모'));
      assert.deepEqual(errors,[]);
      await context.close();
    }
    console.log('PASS full: desktop/mobile search, course selection, guide, save/reload, second-lab login, guest history preserved; no browser errors');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exit(1);});
