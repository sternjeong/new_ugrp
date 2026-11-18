/* 인스타그램 이미지를 만든다: 9칸 포스터(전체 + 칸별), 프로필 사진, 피드 미리보기.

   준비(한 번만):
     mkdir -p .local/fonts && curl -L -o .local/fonts/BlackHanSans-Regular.ttf \
       https://raw.githubusercontent.com/google/fonts/main/ofl/blackhansans/BlackHanSans-Regular.ttf
     (Playwright는 .local/pw 에 설치돼 있어야 한다: cd .local/pw && npm i playwright && npx playwright install chromium)
   실행(저장소 루트에서):
     node docs/brand/instagram/render.cjs

   문구나 모양은 poster.html 을 고친 뒤 다시 실행한다. 검은고딕 글꼴 파일은 저장소에 넣지 않는다(로고와 같은 방식). */
const fs = require('node:fs');
const path = require('node:path');

const HERE = __dirname;
const ROOT = path.resolve(HERE, '../../..');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || path.join(ROOT, '.local/pw/node_modules/playwright'));

const TILE_W = 1080, TILE_H = 1440;
const font = (file, type) => `url(data:font/${type};base64,${fs.readFileSync(file).toString('base64')}) format("${type === 'ttf' ? 'truetype' : type}")`;
const pretendard = (weight, name) => `@font-face { font-family: Pretendard; font-weight: ${weight}; src: ${font(path.join(ROOT, 'curri/static/fonts', `Pretendard-${name}.subset.woff2`), 'woff2')}; }`;
const FONTS = [pretendard(400, 'Regular'), pretendard(600, 'SemiBold'), pretendard(700, 'Bold'),
  `@font-face { font-family: "Black Han Sans"; src: ${font(path.join(ROOT, '.local/fonts/BlackHanSans-Regular.ttf'), 'ttf')}; }`].join('\n');

const svg = (name) => fs.readFileSync(path.join(ROOT, 'docs/brand', name), 'utf8');
// 세로형 로고(검은 바탕)에서 바탕 사각형만 뺀다. 칸의 검정과 같은 색이라 이어져 보인다.
const LOGO = svg('logo-stacked-dark.svg').replace(/<rect[^>]*\/>/, '').replace(/ width="\d+" height="\d+"/, '');
// 로고의 3(심볼 파일의 도형)을 그대로 쓴다.
const THREE = svg('mark.svg').match(/<path[^>]* d="([^"]+)"/)[1];
const SIGN = `<svg class="sign" viewBox="128 97.28 256 317.44" aria-hidden="true"><path d="${THREE}"/></svg>`;

const posterHtml = fs.readFileSync(path.join(HERE, 'poster.html'), 'utf8')
  .replace('/*FONTS*/', FONTS).replace('<!--LOGO-->', LOGO).replaceAll('<!--SIGN-->', SIGN);

// 프로필 사진: 검정 바탕 가득, 가운데에 3. 원형으로 잘려도 3이 닿지 않는 크기.
const profileHtml = `<!doctype html><html><body style="margin:0;width:1080px;height:1080px;background:#1f1e1c;display:grid;place-items:center">
<svg viewBox="128 97.28 256 317.44" style="height:560px"><path fill="#f6a700" d="${THREE}"/></svg></body></html>`;

const dataUrl = (file) => `data:image/png;base64,${fs.readFileSync(path.join(HERE, file)).toString('base64')}`;
// 인스타그램 프로필 화면을 흉내 낸 미리보기(원형 프로필, 틈이 있는 3×3 피드).
const previewHtml = () => `<!doctype html><html lang="ko"><head><meta charset="utf-8"><style>${FONTS}
body { margin: 0; width: 1170px; background: #fff; color: #1f1e1c; font-family: Pretendard, sans-serif; word-break: keep-all; }
header { display: flex; gap: 48px; align-items: center; padding: 56px 48px 28px; }
header img { width: 232px; height: 232px; border-radius: 50%; }
h1 { font-size: 44px; margin: 0 0 14px; } p { font-size: 34px; line-height: 1.5; margin: 0; }
.bio { padding: 0 48px 44px; } .bio b { display: block; font-size: 36px; margin-bottom: 6px; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; } .grid img { width: 100%; display: block; }
</style></head><body>
<header><img src="${dataUrl('profile-1080.png')}"><div><h1>3mincurri</h1><p>게시물 9 · 팔로워 0 · 팔로잉 0</p></div></header>
<div class="bio"><b>3분커리 | POSTECH 연구실 탐색</b><p>관심 분야를 적으면 POSTECH 연구실을 찾아 드려요<br>연구실 고르기 → 수강한 과목 표시 → 연구 가이드<br>UGRP 오뚜기부대 팀의 시제품 · 학교 공식 서비스 아님</p></div>
<div class="grid">${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<img src="${dataUrl(`tile-${n}.png`)}">`).join('')}</div>
</body></html>`;

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await (await browser.newContext({ viewport: { width: TILE_W * 3, height: TILE_H * 3 }, deviceScaleFactor: 1 })).newPage();
    await page.setContent(posterHtml);
    await page.evaluate(() => document.fonts.ready);
    const missing = await page.evaluate(() => ['Pretendard', 'Black Han Sans'].filter((name) => !document.fonts.check(`40px "${name}"`)));
    if (missing.length) throw new Error(`글꼴을 불러오지 못했습니다: ${missing.join(', ')}`);
    await page.screenshot({ path: path.join(HERE, 'poster-3240x4320.png') });
    for (let n = 1; n <= 9; n += 1) {
      const col = (n - 1) % 3, row = Math.floor((n - 1) / 3);
      await page.screenshot({ path: path.join(HERE, `tile-${n}.png`), clip: { x: col * TILE_W, y: row * TILE_H, width: TILE_W, height: TILE_H } });
    }
    // 글자가 칸 밖으로 나가거나 안쪽 여백(80px)에 걸리면 알린다.
    const tight = await page.evaluate(() => [...document.querySelectorAll('.tile')].flatMap((tile) => {
      const box = tile.getBoundingClientRect();
      return [...tile.querySelectorAll('h1, h2, p, .tag, .input, .quote, .row, .num, svg')].filter((el) => {
        const r = el.getBoundingClientRect();
        return r.left < box.left + 80 || r.right > box.right - 80 || r.top < box.top + 80 || r.bottom > box.bottom - 80;
      }).map((el) => `${tile.dataset.tile}번 칸: ${el.className.baseVal ?? el.className} ${el.tagName}`);
    }));
    if (tight.length) console.log('여백에 걸린 요소:\n  ' + tight.join('\n  '));

    await page.setViewportSize({ width: 1080, height: 1080 });
    await page.setContent(profileHtml);
    await page.screenshot({ path: path.join(HERE, 'profile-1080.png') });

    await page.setViewportSize({ width: 1170, height: 1200 });
    await page.setContent(previewHtml());
    await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((img) => img.decode())]));
    await page.screenshot({ path: path.join(HERE, 'grid-preview.png'), fullPage: true });
    console.log('만들었습니다: poster-3240x4320.png, tile-1…9.png, profile-1080.png, grid-preview.png');
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error.message); process.exit(1); });
