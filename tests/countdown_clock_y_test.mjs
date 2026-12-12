// Sayaç: kalan süre bloğu aşağı da indirilebilir (dikey kaydırma -70..70), sahnenin dışına taşmaz.
// Çalıştır: node tests/countdown_clock_y_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
import fs from 'fs';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1536, height: 864 } });
const errs = []; page.on('pageerror', e => errs.push(e.message));
await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
await page.waitForTimeout(1500);
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const W = ms => page.waitForTimeout(ms);

await page.evaluate(() => { CONFIG.jam.name = 'Ayaz Jam 2026';
  Object.assign(CONFIG.countdown, { armed: false, startAt: new Date(Date.now() - 3600e3).toISOString(), clockSize: 100, clockX: 0, clockY: 0 });
  navigate('countdown'); });
await W(700);

const rng = await page.evaluate(() => { const r = document.querySelector('[data-cdlay="clockY"]'); return r && { min: r.min, max: r.max }; });
chk('dikey kaydırıcı -70..70 sunar', rng && rng.min === '-70' && rng.max === '70', rng);
chk('sınır: 70 kabul, 500 → 70, -500 → -70', await page.evaluate(() =>
  cdClockLayout({ clockY: 70 }).y === 70 && cdClockLayout({ clockY: 500 }).y === 70 && cdClockLayout({ clockY: -500 }).y === -70));

const measure = () => page.evaluate(() => { const bt = document.querySelector('#cdPv .cd-bottom'); let st = bt; while (st && !st.classList.contains('cd-stage')) st = st.parentElement;
  st = st || document.querySelector('#cdPv'); const s = st.getBoundingClientRect(), r = bt.getBoundingClientRect();
  const f = st.querySelector('.cd-foot'), fr = f && f.getBoundingClientRect();
  return { top: r.top - s.top, bottom: (fr && fr.height ? fr.top : s.bottom) - r.bottom, h: s.height, foot: !!(fr && fr.height) }; });
const setY = v => page.evaluate(v => { const r = document.querySelector('[data-cdlay="clockY"]'); r.value = v; r.dispatchEvent(new Event('input', { bubbles: true })); r.dispatchEvent(new Event('change', { bubbles: true })); }, v);

const styles = await page.evaluate(() => CD_STYLE_IDS);
const rows = [];
for (const st of styles) {
  await page.evaluate(s => { Object.assign(CONFIG.countdown, { style: s, clockY: 0 }); renderCountdownSetup(); }, st);
  await W(350);
  const m0 = await measure();
  await setY(10); await W(200); const m10 = await measure();
  await setY(70); await W(200); const m70 = await measure();
  const cfg = await page.evaluate(() => CONFIG.countdown.clockY);
  rows.push(`${st}: boşluk(alt) y0=${m0.bottom.toFixed(0)} y10=${m10.bottom.toFixed(0)} y70=${m70.bottom.toFixed(0)} / sahne ${m0.h.toFixed(0)}`);
  chk(`${st}: 70 kaydedilir`, cfg === 70, cfg);
  chk(`${st}: 70'te blok sahnenin içinde kalır`, m70.bottom >= -1.5 && m70.top >= -1.5, m70);
  chk(`${st}: 70, eski sınırdan (10) daha aşağı iner ya da zaten dibe dayanmıştır`, m70.top > m10.top + 2 || m10.bottom <= 0.012 * m10.h + 2.5, { m10, m70 });
  chk(`${st}: 70'te blok dibe dayanır`, m70.bottom <= 0.012 * m70.h + 2.5, m70);
}
await page.evaluate(() => { Object.assign(CONFIG.countdown, { style: 'pusula', clockY: 70 }); renderCountdownSetup(); });
await W(400);
fs.mkdirSync(path.resolve(d, '../scratch'), { recursive: true });
await page.locator('#cdPv').screenshot({ path: path.resolve(d, '../scratch/cd_clock_y70.png') });
chk('konsol hatası yok', errs.length === 0, errs);
console.log(rows.join('\n')); console.log(log.join('\n'));
const fail = log.filter(l => l.startsWith('FAIL')).length;
console.log(`\n${log.length - fail}/${log.length} PASS`);
await b.close(); process.exit(fail ? 1 : 0);
