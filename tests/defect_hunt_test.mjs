// Kusur avında bulunup düzeltilen hataların gerilemeye karşı bağları:
// çift tıklama yarışları (Başlat/Süreyi başlat/Bitir — masa ve sahne), onay penceresinde çift onay,
// sıra düzenlemede Esc, oyunsuz "Sahneye yansıt", sahne metni kontrastı (açık vurgu zeminleri, ölçerek),
// sabit genişlikli ana sahne düğmesi, 1024 px'te yatay kaydırma yok.
// Çalıştır: node tests/defect_hunt_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;
let P = 0, F = 0;
const step = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const browser = await chromium.launch();
const errors = [];
async function openPage(vp) {
  const page = await browser.newPage({ viewport: vp });
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  await page.goto(url);
  await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
  return page;
}
const page = await openPage({ width: 1440, height: 900 });
const wait = ms => page.waitForTimeout(ms);
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 5);
await page.evaluate(() => { window.__calls = []; for (const k of ['launchGame', 'stopGame', 'startTimer']) { const o = Bridge[k].bind(Bridge); Bridge[k] = (...a) => { __calls.push(k); return o(...a); }; } llSelect(GAMES[0].id); });
const calls = () => page.evaluate(() => __calls.splice(0));

// ---- çift tıklama yarışları (masa)
await page.dblclick('#heroPlay'); await wait(650);
step('desk: double-click "Start" launches once', JSON.stringify(await calls()) === '["launchGame"]');
await page.dblclick('#llGateStart'); await wait(650);
const c2 = await calls();
step('desk: double-click "Start timer" does not hit "Finish" (game keeps running)', JSON.stringify(c2) === '["startTimer"]' && await page.evaluate(() => LL.liveId === GAMES[0].id), JSON.stringify(c2));
await page.dblclick('#llFinish'); await wait(650);
step('desk: double-click "Finish" stops once, selects next (not two ahead)', JSON.stringify(await calls()) === '["stopGame"]' && await page.evaluate(() => selectedGameId === GAMES[1].id && !LL.liveId));

// ---- sahne
await page.evaluate(() => llSetStaged(true)); await wait(400);
await page.dblclick('#llInterStart'); await wait(650);
step('stage: double-click "Start" launches once', JSON.stringify(await calls()) === '["launchGame"]');
await page.click('#llInterGate'); await wait(650); await calls();
await page.dblclick('#llInterFinish'); await wait(650);
const c5 = await calls();
step('stage: double-click "Finish · next" does not start the next game', JSON.stringify(c5) === '["stopGame"]' && await page.evaluate(() => !LL.liveId && selectedGameId === GAMES[2].id), JSON.stringify(c5));

// ---- sabit genişlikli ana düğme (uzun ad kısalır, düğme büyümez)
await page.evaluate(() => { GAMES[3].game = 'The Extraordinarily Long Adventures of a Tiny Robot Who Lost Its Way Home'; llSelect(GAMES[2].id); });
const wShort = await page.evaluate(() => { startGame(GAMES[2]); return new Promise(r => setTimeout(() => { Bridge.startTimer(); setTimeout(() => r(document.querySelector('#llInterFinish').getBoundingClientRect().width), 200); }, 200)); });
const wLong = await page.evaluate(() => { llSetTimer({ state: 'over', remaining: 0 }); document.querySelector('#timesup')?.remove(); const b = document.querySelector('#llInterFinish'); return { w: b.getBoundingClientRect().width, clip: b.querySelector('span').scrollWidth > b.querySelector('span').clientWidth }; });
step('stage: main button keeps a fixed width; long next-game name is truncated', Math.abs(wShort - wLong.w) < 1 && wLong.clip, `${wShort} vs ${wLong.w}`);
await page.evaluate(() => { Bridge.stopGame(); });
await wait(300);

// ---- kontrast (ölçerek): açık modda vurgu zemin üstünde sahne metinleri
const contrast = () => page.evaluate(() => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = c => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const L = ([r, g, b]) => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  const bg = rgba(getComputedStyle(document.querySelector('.ll-stage')).backgroundColor);
  const bad = [];
  document.querySelectorAll('.ll-inter-card .li-of, .ll-inter-card .li-hint, .ll-inter-card .li-dur small, .ll-inter-card .li-team, .ll-inter-card .li-jam, .ll-inter-card .li-state').forEach(e => {
    const cs = getComputedStyle(e); const c = rgba(cs.color); let a = c[3]; for (let p = e; p && p !== document.body; p = p.parentElement) a *= +getComputedStyle(p).opacity;
    const eff = [0, 1, 2].map(i => c[i] * a + bg[i] * (1 - a)); const A = L(eff), B = L(bg); const r = (Math.max(A, B) + .05) / (Math.min(A, B) + .05);
    const large = parseFloat(cs.fontSize) >= 24 || (+cs.fontWeight >= 700 && parseFloat(cs.fontSize) >= 18.66);
    if (r < (large ? 3 : 4.5)) bad.push(e.className + ' ' + r.toFixed(2));
  });
  return bad;
});
await page.evaluate(() => llSelect(GAMES[4].id));
for (const [name, acc] of [['kor', '#ff5a1f'], ['mor', '#7c4dff'], ['limon', '#d4f53c'], ['ayaz', '#95c3dd'], ['beyaza yakın', '#ededed']]) {
  await page.evaluate(a => { CONFIG.theme.colors = { ...CONFIG.theme.colors, accent: a }; CONFIG.theme.uiMode = 'light'; applyConfig(CONFIG); renderHero(); }, acc);
  await wait(120);
  const bad = await contrast();
  step(`stage contrast (light, ${name}): "/ 24", hints, labels ≥ WCAG AA`, bad.length === 0, bad.join('; '));
}
await page.keyboard.press('Escape'); await wait(150);

// ---- sıra düzenleme: Esc = Bitti
await page.click('#llEditOrder'); await wait(150);
await page.keyboard.press('Escape'); await wait(150);
step('order editing: Esc finishes editing, focus back on "Reorder"', await page.evaluate(() => !LL.editing && document.activeElement.id === 'llEditOrder'));

// ---- onay penceresi: hızlı çift onay tek kez çalışır
const n = await page.evaluate(async () => { let n = 0; modal({ title: 'T', body: 'B', onConfirm: () => n++ }); await new Promise(r => setTimeout(r, 50));
  const ok = document.querySelector('.modal-backdrop [data-ok]'); ok.click(); ok.click(); await new Promise(r => setTimeout(r, 300)); return n; });
step('modal: double confirm runs the action once', n === 1, String(n));

// ---- oyun yokken "Sahneye yansıt" kapalı
await page.evaluate(() => { GAMES = []; renderGameRows(); renderHero(); });
step('no games → "Project to stage" disabled, stage not entered', await page.evaluate(() => { const b = document.querySelector('#llFull'); llSetStaged(true); return !!b && b.disabled && !llStaged; }));
await page.close();

// ---- 1024 px: yatay kaydırma yok (sağ kenardaki ipucu taşmıyor)
const p2 = await openPage({ width: 1024, height: 640 });
await p2.waitForTimeout(500);
step('1024×640: no horizontal scroll', await p2.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
await p2.close();

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
