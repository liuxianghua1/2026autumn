// 截取新豆瓣前端页面截图（本地 Flask 服务，无需代理）
const { chromium } = require('C:/Users/rain/.workbuddy/skills/guizang-social-card-skill/node_modules/playwright');
const path = require('path');
const OUT = __dirname;
const BASE = 'http://127.0.0.1:5000';

(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();

  async function shot(name, url, full = true) {
    await page.goto(BASE + url, { waitUntil: 'networkidle', timeout: 20000 });
    await page.waitForTimeout(300);
    const file = path.join(OUT, name + '.png');
    await page.screenshot({ path: file, fullPage: full });
    console.log('saved', name, file);
  }

  // 未登录状态页面
  await shot('01_home', '/');
  await shot('02_search', '/?q=%E6%98%9F%E9%99%85');
  await shot('03_tag_filter', '/?tag=' + encodeURIComponent('科幻'));
  await shot('04_detail', '/work/1');
  await shot('05_ranking', '/ranking');
  await shot('06_login', '/login');

  // 登录 alice 后页面
  await page.goto(BASE + '/login', { waitUntil: 'networkidle' });
  await page.fill('input[name=username]', 'alice');
  await page.fill('input[name=password]', '123456');
  await page.click('button[type=submit]');
  await page.waitForTimeout(500);

  await shot('07_me', '/me');
  await shot('08_collections', '/collections');
  await shot('09_feed', '/feed');

  await browser.close();
  console.log('ALL DONE');
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
