// Sahne efekt motoru (FX-ENGINE): 22 efekt kayıtlı, adları 7 dilde, Kurulum'da önizleme kartı var,
// koyu VE açık sahnede (açıkta zemin = vurgu) piksel çizer, ilk karede de dolu (hareket azaltmada tek kare),
// 1080p karesi ucuz (JS süresi), bilinmeyen efekt adı hata vermez; tarayıcı/OBS sayaç sayfası
// (backend/countdown_page.py) motoru BİREBİR taşır ve CSP altında yeni efektleri ve bilinmeyen adı kaldırır.
// Çalıştır: node tests/fx_engine_test.mjs
import { chromium } from 'playwright';
import { execSync } from 'child_process';
import { pathToFileURL, fileURLToPath } from 'url';
import http from 'http';
import path from 'path';
import fs from 'fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, '..');
const url = pathToFileURL(path.resolve(root, 'frontend/index.html')).href;
let P = 0, F = 0;
const step = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const NEW = ['pixels', 'blocks', 'grid', 'ballots', 'fireworks', 'comets', 'halftone', 'spotlights'];
const LANGS = ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'];

// ---- 1. iki dosyadaki motor bloğu birebir aynı
const block = s => { const a = s.indexOf('/* FX-ENGINE:BEGIN'), b = s.indexOf('/* FX-ENGINE:END */'); return a < 0 || b < 0 ? null : s.slice(a, b); };
const appSrc = fs.readFileSync(path.join(root, 'frontend/index.html'), 'utf-8');
const cdSrc = fs.readFileSync(path.join(root, 'backend/countdown_page.py'), 'utf-8');
const bA = block(appSrc), bC = block(cdSrc);
step('engine block present in app and countdown page', !!bA && !!bC);
step('engine block identical in both files', !!bA && bA.replace(/\r/g, '') === (bC || '').replace(/\r/g, ''));

const browser = await chromium.launch();
const errors = [];
async function openApp(opts = {}) {
  const page = await browser.newPage({ viewport: { width: opts.w || 1920, height: opts.h || 1080 }, reducedMotion: opts.rm ? 'reduce' : 'no-preference' });
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  await page.goto(url);
  await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
  return page;
}

const page = await openApp();
// ---- 2. kayıt + adlar
const reg = await page.evaluate(([NEW, LANGS]) => ({
  n: EFFECT_KEYS.length,
  allImpl: EFFECT_KEYS.every(k => Effects[k] && typeof Effects[k].frame === 'function'),
  hasNew: NEW.every(k => EFFECT_KEYS.includes(k)),
  missing: EFFECT_KEYS.flatMap(k => LANGS.filter(l => !(EFFECT_LABELS[k] && String(EFFECT_LABELS[k][l] || '').trim())).map(l => k + ':' + l)),
}), [NEW, LANGS]);
step('22 effects registered and implemented', reg.n === 22 && reg.allImpl, `n=${reg.n}`);
step('new effects registered: ' + NEW.join(', '), reg.hasNew);
step('every effect has a name in all 7 languages', reg.missing.length === 0, reg.missing.join(' '));

// ---- 3. her efekt koyu ve açık sahnede piksel çizer (ilk karede ve 1 sn sonra); bilinmeyen ad hata vermez
async function drawCheck(mode, accent) {
  await page.evaluate(([m, a]) => { CONFIG.theme.colors = { ...CONFIG.theme.colors, accent: a }; CONFIG.theme.uiMode = m; applyConfig(CONFIG); }, [mode, accent]);
  return page.evaluate(() => {
    const c = stageFxColors(), W = 960, H = 540, res = {};
    const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const ctx = cv.getContext('2d');
    const inked = () => { const d = ctx.getImageData(0, 0, W, H).data; let n = 0; for (let i = 3; i < d.length; i += 16) if (d[i] > 20) n++; return n; };
    for (const k of EFFECT_KEYS) { if (k === 'none') continue;
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, W, H); ctx.globalAlpha = 1;
      const e = Object.create(Effects[k]), o = fxOpts(W, H, 150, 1, c, 1); e.init(ctx, W, H, o);
      o.k = 1 / 60; o.time += o.k; e.frame(ctx, W, H, o.time * 1000, o); const first = inked();
      for (let i = 0; i < 60; i++) { o.k = 1 / 60; o.time += o.k; e.frame(ctx, W, H, o.time * 1000, o); }
      res[k] = [first, inked()]; }
    return res;
  });
}
for (const [mode, accent] of [['dark', '#ff5a1f'], ['light', '#ff5a1f'], ['light', '#ffd400'], ['dark', '#1f7a8c']]) {
  const r = await drawCheck(mode, accent);
  const bad = Object.entries(r).filter(([, [a, b]]) => a < 40 || b < 40).map(([k, v]) => `${k}:${v}`);
  step(`${mode} stage ${accent}: every effect draws on its first frame and after 1 s`, bad.length === 0, bad.join(' ') || `${Object.keys(r).length} effects`);
}
// açık sahnede efekt rengi zeminden ayrışmalı (vurgu = zemin → mürekkeple çizilir)
const contrast = await page.evaluate(() => { CONFIG.theme.uiMode = 'light'; applyConfig(CONFIG); const c = stageFxColors(); return { acc: c.accent, bg: c.bg, ratio: contrastRatio(c.accent, c.bg) }; });
step('light stage: effect ink contrasts with the accent background', contrast.ratio >= 3, JSON.stringify(contrast));
const unk = await page.evaluate(() => { try { const cv = document.createElement('canvas'); cv.style.cssText = 'width:200px;height:100px'; document.body.appendChild(cv);
  const c = makeEffectController(cv, stageFxColors); c.setEffect('no-such-effect', 150, 1); const r = c.still(5); const cur = c.current; c.destroy(); cv.remove(); return { ok: true, cur, r }; } catch (e) { return { ok: false, e: String(e) }; } });
step('unknown effect name falls back to "none" without throwing', unk.ok && unk.cur === 'none', JSON.stringify(unk));

// ---- 4. 1080p karesinin JS maliyeti (yoğunluk 150 = varsayılan); bütçe 4 ms, test makinesine pay: 6 ms
const cost = await page.evaluate(() => {
  const W = 1920, H = 1080, cv = document.createElement('canvas'); cv.width = W; cv.height = H; const ctx = cv.getContext('2d'); const c = stageFxColors(), out = {};
  for (const k of EFFECT_KEYS) { const e = Object.create(Effects[k]), o = fxOpts(W, H, 150, 1, c, 1); ctx.setTransform(1, 0, 0, 1, 0, 0); e.init(ctx, W, H, o);
    const st = () => { o.k = 1 / 60; o.time += o.k; e.frame(ctx, W, H, o.time * 1000, o); };
    for (let i = 0; i < 30; i++) st(); ctx.getImageData(0, 0, 1, 1);
    const t0 = performance.now(); for (let i = 0; i < 120; i++) st(); out[k] = (performance.now() - t0) / 120; ctx.getImageData(0, 0, 1, 1); }
  return out; });
const worst = Object.entries(cost).sort((a, b) => b[1] - a[1])[0];
step('1080p frame JS cost under budget for every effect', worst[1] < 6, `worst ${worst[0]} ${worst[1].toFixed(2)} ms`);

// ---- 5. delta zaman: aynı sürede (1 sn) 30 ve 60 kare/sn aynı yolu alır (kar: yalnız düşey hız)
const dtc = await page.evaluate(() => { const c = stageFxColors(); const run = (fps) => { const e = Object.create(Effects.snow), o = fxOpts(1920, 1080, 20, 1, c, 1);
  const cv = document.createElement('canvas'); cv.width = 10; cv.height = 10; e.init(cv.getContext('2d'), 1920, 1080, o);
  e.p.forEach((p, i) => { p.y = 0; p.v = 100; p.z = .5; }); for (let i = 0; i < fps; i++) { o.k = 1 / fps; o.time += o.k; e.frame(cv.getContext('2d'), 1920, 1080, o.time * 1000, o); } return e.p[0].y; };
  return [run(30), run(60)]; });
step('motion is frame-rate independent (snow 1 s at 30 vs 60 fps)', Math.abs(dtc[0] - dtc[1]) < 1, dtc.map(v => v.toFixed(1)).join(' vs '));

// ---- 6. Kurulum: her efektin canlı önizleme kartı ve çizili önizlemesi var
await page.evaluate(() => { CONFIG.theme.uiMode = 'dark'; applyConfig(CONFIG); navigate('download'); navigate('setup'); });
await page.waitForTimeout(500);
const cards = await page.evaluate(() => [...document.querySelectorAll('#fxGrid .fx-card')].map(c => { const cv = c.querySelector('canvas'); let n = 0;
  if (cv && cv.width) { const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data; for (let i = 3; i < d.length; i += 4) if (d[i] > 10) n++; }
  return { k: c.dataset.fx, label: c.querySelector('.fx-label').textContent.trim(), n }; }));
step('Setup picker has a card for all 22 effects', cards.length === 22 && NEW.every(k => cards.some(c => c.k === k)), `${cards.length} cards`);
const blank = cards.filter(c => c.k !== 'none' && c.n < 20).map(c => c.k);
step('every Setup thumbnail shows a drawn preview', blank.length === 0, blank.join(' '));
await page.evaluate(() => { CONFIG.jam.language = 'ja'; setLanguage('ja'); if (window.refreshSetupText) refreshSetupText(); });
const jaLabel = await page.evaluate(() => document.querySelector('.fx-card[data-fx="fireworks"] .fx-label').textContent.trim());
step('picker labels follow the UI language (ja)', jaLabel === '花火', jaLabel);
await page.close();

// ---- 7. hareket azaltma: yeni efektler de tek durağan ve dolu kare
const rm = await openApp({ rm: true, w: 1280, h: 720 });
for (const k of ['fireworks', 'ballots', 'spotlights']) {
  await rm.evaluate(k => { CONFIG.effect = { name: k, intensity: 150, enabled: true }; navigate('qr'); stageFxSync(true); }, k);
  await rm.waitForTimeout(400);
  const st = await rm.evaluate(() => { const c = document.querySelector('#qrFx'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 16) if (d[i] > 20) n++;
    return { frames: STAGE_FX.ctl.frames, running: STAGE_FX.ctl.running, n }; });
  step(`reduced motion: "${k}" single still frame with content`, st.frames === 1 && !st.running && st.n > 40, JSON.stringify(st));
}
await rm.close();

// ---- 8. tarayıcı / OBS sayaç sayfası: CSP altında yeni efekt çizer, bilinmeyen ad sayfayı bozmaz
const htmlPath = path.join(__dirname, '_fx_cd.html');
execSync(`python -c "from backend.countdown_page import PAGE, PAGE_CSP; open(r'${htmlPath}','w',encoding='utf-8').write(PAGE); open(r'${htmlPath}.csp','w',encoding='utf-8').write(PAGE_CSP)"`, { cwd: root });
const HTML = fs.readFileSync(htmlPath, 'utf-8'), CSP = fs.readFileSync(htmlPath + '.csp', 'utf-8');
fs.unlinkSync(htmlPath); fs.unlinkSync(htmlPath + '.csp');
let CFG = null;
const server = http.createServer((req, res) => {
  if (req.url.split('?')[0] === '/config.json') { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(CFG)); }
  else { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': CSP }); res.end(HTML); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/`;
const cfg = (name, accent, mode) => ({ countdown: { startAt: new Date(Date.now() + 3600e3).toISOString(), durationHours: 48, style: 'pusula' },
  jam: { name: 'Demo', language: 'tr' }, theme: { uiMode: mode, colors: { accent, accent2: '#1f7a8c', bg: mode === 'light' ? '#f4f1ea' : '#0c0d11' } },
  effect: { name, intensity: 150, enabled: true } });
for (const [name, mode] of [['fireworks', 'dark'], ['ballots', 'light'], ['halftone', 'light'], ['no-such-effect', 'dark']]) {
  CFG = cfg(name, '#ff5a1f', mode);
  const p = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  const errs = [];
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  p.on('pageerror', e => errs.push('PAGEERROR: ' + e.message));
  await p.goto(base); await p.waitForTimeout(1200);
  const n = await p.evaluate(() => { const c = document.getElementById('fx'); if (!c || !c.width) return -1; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 16) if (d[i] > 20) n++; return n; });
  const stage = await p.evaluate(() => !!document.getElementById('stage'));
  if (name === 'no-such-effect') step('countdown page: unknown effect name → no error, stage still renders', errs.length === 0 && stage && n === 0, `px=${n} errs=${errs.join('|')}`);
  else step(`countdown page (CSP): "${name}" draws on the ${mode} stage`, errs.length === 0 && n > 40, `px=${n} errs=${errs.join('|')}`);
  await p.close();
}
server.close();

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
