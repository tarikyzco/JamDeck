// Sahne efekti: yalnız sahneye yansıyan ekranlarda görünür (QR, Sunum sahnesi, tören, sonuç sahnesi, sayaç),
// yönetim ekranlarında çizilmez; efekt değişince sahne değişir; "Yok" / kapalı çalışır; açık modda vurgu
// zeminde görünür (mürekkeple çizilir); pencere gizliyken rAF durur; hareket azaltmada tek durağan kare.
// Ölçüm: ekran görüntüsü piksel farkı (efekt açık ↔ kapalı) + efekt canvas'ının dolu piksel sayısı.
// Çalıştır: node tests/stage_fx_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;

let P = 0, F = 0;
const step = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const browser = await chromium.launch();
const errors = [];
async function openPage(opts = {}) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, reducedMotion: opts.rm ? 'reduce' : 'no-preference' });
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  await page.goto(url);
  await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
  return page;
}
const wait = (page, ms) => page.waitForTimeout(ms);
/* iki ekran görüntüsü arasındaki farklı piksel sayısı (tarayıcıda çözülür) */
async function diffPx(page, a, b) {
  return page.evaluate(async ([a, b]) => {
    const load = s => new Promise(r => { const i = new Image(); i.onload = () => r(i); i.src = 'data:image/png;base64,' + s; });
    const [A, B] = await Promise.all([load(a), load(b)]);
    const c = document.createElement('canvas'); c.width = A.width; c.height = A.height; const x = c.getContext('2d');
    x.drawImage(A, 0, 0); const da = x.getImageData(0, 0, c.width, c.height).data;
    x.clearRect(0, 0, c.width, c.height); x.drawImage(B, 0, 0); const db = x.getImageData(0, 0, c.width, c.height).data;
    let n = 0; for (let i = 0; i < da.length; i += 4) if (Math.abs(da[i] - db[i]) + Math.abs(da[i + 1] - db[i + 1]) + Math.abs(da[i + 2] - db[i + 2]) > 30) n++;
    return n;
  }, [a.toString('base64'), b.toString('base64')]);
}
/* efekt canvas'ında çizili (alfa > 0) piksel sayısı */
const inked = (page, sel) => page.evaluate(sel => { const c = document.querySelector(sel); if (!c || !c.width) return 0;
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 8) n++; return n; }, sel);
const setFx = (page, name, enabled = true) => page.evaluate(([n, e]) => { CONFIG.effect = { name: n, intensity: 220, enabled: e }; stageFxSync(true); }, [name, enabled]);

const page = await openPage();
await page.evaluate(() => { CONFIG.theme.colors = { ...CONFIG.theme.colors, accent: '#ff5a1f' }; CONFIG.theme.uiMode = 'dark'; applyConfig(CONFIG); });

// ---- yönetim ekranları: efekt yok
for (const s of ['setup', 'download', 'launcher', 'voting', 'results', 'countdown', 'guide']) {
  await page.evaluate(s => navigate(s), s); await wait(page, 120);
}
step('admin screens: no stage effect controller', await page.evaluate(() => STAGE_FX.ctl === null));

// ---- QR sahnesi: efekt görünür (piksel farkı) ve canlı
await setFx(page, 'snow');
await page.evaluate(() => navigate('qr'));
await wait(page, 500);
step('QR: stage effect running on #qrFx', await page.evaluate(() => !!(STAGE_FX.ctl && STAGE_FX.ctl.running && STAGE_FX.cv.id === 'qrFx')));
step('QR: effect canvas has drawn pixels', (await inked(page, '#qrFx')) > 200);
const qrOn = await page.screenshot();
await setFx(page, 'snow', false);
await wait(page, 150);
const qrOff = await page.screenshot();
const dQr = await diffPx(page, qrOn, qrOff);
step('QR: effect on vs off differs on screen (dark)', dQr > 300, `${dQr} px`);
step('effect disabled → controller stopped', await page.evaluate(() => STAGE_FX.ctl === null));

// ---- açık mod: zemin = vurgu; efekt vurgu rengiyle değil mürekkeple çizilmeli (görünür)
await page.evaluate(() => { CONFIG.theme.uiMode = 'light'; applyConfig(CONFIG); });
for (const fx of ['rain', 'plexus', 'starfield']) {
  await setFx(page, fx); await wait(page, 400);
  const on = await page.screenshot(); await setFx(page, fx, false); await wait(page, 120); const off = await page.screenshot();
  const d = await diffPx(page, on, off);
  step(`QR light mode: "${fx}" visible on accent stage`, d > 150, `${d} px`);
}
await page.evaluate(() => { CONFIG.theme.uiMode = 'dark'; applyConfig(CONFIG); });

// ---- seçilen efekt değişince sahne değişir; "Yok" çalışır
await setFx(page, 'snow'); await wait(page, 200);
step('effect follows config (snow)', await page.evaluate(() => STAGE_FX.ctl && STAGE_FX.ctl.current === 'snow'));
await setFx(page, 'matrix'); await wait(page, 200);
step('effect follows config (matrix)', await page.evaluate(() => STAGE_FX.ctl && STAGE_FX.ctl.current === 'matrix'));
await setFx(page, 'none'); await wait(page, 150);
step('"none" → no controller, canvas clear', await page.evaluate(() => STAGE_FX.ctl === null) && (await inked(page, '#qrFx')) === 0);

// ---- gizli pencere: rAF durur, görünür olunca sürer
await setFx(page, 'snow'); await wait(page, 300);
const hidden = await page.evaluate(async () => {
  const c = STAGE_FX.ctl;
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
  document.dispatchEvent(new Event('visibilitychange'));
  const f0 = c.frames; await new Promise(r => setTimeout(r, 500)); const f1 = c.frames;
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
  document.dispatchEvent(new Event('visibilitychange'));
  await new Promise(r => setTimeout(r, 400)); const f2 = c.frames;
  return { stopped: f1 === f0, running: c.running, resumed: f2 > f1 };
});
step('hidden window: rAF stops', hidden.stopped, JSON.stringify(hidden));
step('visible again: effect resumes', hidden.resumed && hidden.running);

// ---- ekrandan çıkınca durur
await page.evaluate(() => navigate('voting'));
step('leaving stage stops effect', await page.evaluate(() => STAGE_FX.ctl === null));

// ---- Sunum: masada da var (tema renkleriyle, silik), "Sahneye yansıt"ta sahne renkleriyle
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 3);
await wait(page, 200);
step('launcher desk: effect runs with theme colours', await page.evaluate(() => !!STAGE_FX.ctl && STAGE_FX.cv === document.querySelector('#llFx') && STAGE_FX.key.endsWith('|t')));
await page.evaluate(() => llSetStaged(true)); await wait(page, 400);
step('launcher stage: effect on #llFx', await page.evaluate(() => !!(STAGE_FX.ctl && STAGE_FX.cv.id === 'llFx' && STAGE_FX.ctl.running)));
const stOn = await page.screenshot();
await setFx(page, 'snow', false); await wait(page, 150);
const stOff = await page.screenshot();
const dSt = await diffPx(page, stOn, stOff);
step('launcher stage: effect visible (pixel diff)', dSt > 300, `${dSt} px`);
await setFx(page, 'snow');
await page.evaluate(() => llSetStaged(false)); await wait(page, 150);
step('leaving stage view: effect back to desk colours', await page.evaluate(() => !!STAGE_FX.ctl && STAGE_FX.key.endsWith('|t')));

// ---- tören + sonuç sahnesi
await page.evaluate(() => navigate('results')); await wait(page, 300);
await page.click('#rgCer'); await wait(page, 120); await page.click('#rgStart'); await wait(page, 400);
step('ceremony: effect on #cerFx', await page.evaluate(() => !!(STAGE_FX.ctl && STAGE_FX.cv.id === 'cerFx')) && (await inked(page, '#cerFx')) > 200);
await page.evaluate(() => navigate('resultstage')); await wait(page, 400);
step('results stage: effect on #rsFx', await page.evaluate(() => !!(STAGE_FX.ctl && STAGE_FX.cv.id === 'rsFx')) && (await inked(page, '#rsFx')) > 200);

// ---- sayaç sahnesi: açık modda da görünür (sahne renkleriyle çizilir)
await page.evaluate(() => { CONFIG.theme.uiMode = 'light'; applyConfig(CONFIG); CONFIG.effect = { name: 'rain', intensity: 220, enabled: true };
  CONFIG.countdown.startAt = new Date(Date.now() + 3600e3).toISOString(); navigate('countdownstage'); });
await wait(page, 500);
const cdOn = await page.screenshot();
await page.evaluate(() => cdStopFx()); await wait(page, 100);
const cdOff = await page.screenshot();
const dCd = await diffPx(page, cdOn, cdOff);
step('countdown stage light mode: accent-coloured effect visible', dCd > 150, `${dCd} px`);
await page.evaluate(() => navigate('countdown'));
step('countdown setup: stage effect stopped', await page.evaluate(() => cdFxCtl === null && STAGE_FX.ctl === null));
await page.close();

// ---- hareket azaltma: tek durağan kare (döngü yok), yine görünür
const rm = await openPage({ rm: true });
await rm.evaluate(() => { CONFIG.effect = { name: 'snow', intensity: 220, enabled: true }; navigate('qr'); });
await wait(rm, 700);
const rmState = await rm.evaluate(() => ({ frames: STAGE_FX.ctl && STAGE_FX.ctl.frames, running: STAGE_FX.ctl && STAGE_FX.ctl.running }));
step('reduced motion: single still frame, loop stopped', rmState.frames === 1 && rmState.running === false, JSON.stringify(rmState));
step('reduced motion: still frame visible', (await inked(rm, '#qrFx')) > 100);
await rm.close();

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
