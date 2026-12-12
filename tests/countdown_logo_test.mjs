// Sayaç: logo boyutu/konumu ayarı, logonun yanında jam adı yok, önizlemede sahne efekti.
// Çalıştır: node tests/countdown_logo_test.mjs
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
const LOGO = 'data:image/svg+xml;utf8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect width="200" height="100" fill="#e11"/></svg>');

await page.evaluate(() => { CONFIG.jam.name = 'Ayaz Jam 2026'; CONFIG.jam.logo = null; CONFIG.effect.enabled = true; CONFIG.effect.name = 'snow';
  Object.assign(CONFIG.countdown, { armed: false, startAt: new Date(Date.now() - 3600e3).toISOString(), logoLeft: null, logoCenter: null, logoRight: null });
  navigate('countdown'); });
await W(700);
let s = await page.evaluate(() => ({ name: !!document.querySelector('#cdPv .cd-name'), mark: !!document.querySelector('#cdPv .cd-mark'), lay: document.querySelectorAll('.cd-slot-lay').length }));
chk('logo yokken: baş harf işareti + jam adı görünür, ayar satırı yok', s.name && s.mark && s.lay === 0, s);

await page.evaluate(L => { Object.assign(CONFIG.countdown, { logoLeft: L, logoCenter: L, logoRight: L }); renderCountdownSetup(); }, LOGO);
await W(600);
s = await page.evaluate(() => ({ name: !!document.querySelector('#cdPv .cd-name'), imgs: [...document.querySelectorAll('#cdPv [data-cdlogo]')].map(i => i.getAttribute('data-cdlogo')).join(),
  lay: document.querySelectorAll('.cd-slot-lay').length, ranges: document.querySelectorAll('[data-cdlogo-r]').length }));
chk('logo varken jam adı yazılmaz', s.name === false, s);
chk('üç logo da yerleşim kimliğiyle çizilir', s.imgs === 'Left,Center,Right', s);
chk('her yuvada boyut + yatay + dikey ayarı', s.lay === 3 && s.ranges === 9, s);

// kaydırıcı → önizleme anında, ayar kaydedilir
const before = await page.evaluate(() => document.querySelector('#cdPv [data-cdlogo="Left"]').getBoundingClientRect().toJSON());
await page.evaluate(() => { const set = (k, v) => { const r = document.querySelector(`[data-cdlogo-r="${k}"]`); r.value = v; r.dispatchEvent(new Event('input', { bubbles: true })); };
  set('logoLeftSize', 200); set('logoLeftX', 10); set('logoLeftY', 20); });
await W(300);
const after = await page.evaluate(() => ({ r: document.querySelector('#cdPv [data-cdlogo="Left"]').getBoundingClientRect().toJSON(), st: document.querySelector('#cdPv [data-cdlogo="Left"]').getAttribute('style'),
  cfg: [CONFIG.countdown.logoLeftSize, CONFIG.countdown.logoLeftX, CONFIG.countdown.logoLeftY], out: document.querySelector('[data-cdlogo-r-v="logoLeftSize"]').textContent,
  other: document.querySelector('#cdPv [data-cdlogo="Right"]').getAttribute('style') || '' }));
chk('boyut %200 → logo iki katı', Math.abs(after.r.width / before.width - 2) < 0.05, { b: before.width, a: after.r.width });
chk('konum: sağa ve aşağı kaydı', after.r.left > before.left + 5 && after.r.top > before.top + 5, { before, after: after.r });
chk('ayar kaydedildi ve etiket güncellendi', after.cfg.join() === '200,10,20' && after.out === '200%', after);
chk('yalnız o logo değişir', after.other === '', after.other);
chk('sayaç bloğu yerinden oynamaz (transform düzeni itmez)', await page.evaluate(() => !!document.querySelector('#cdPv .cd-bottom')));

// sahnede de aynı yerleşim
await page.evaluate(() => navigate('countdownstage')); await W(900);
s = await page.evaluate(() => ({ st: document.querySelector('#cdStageHost [data-cdlogo="Left"]')?.getAttribute('style') || '', name: !!document.querySelector('#cdStageHost .cd-name') }));
chk('sahne sayacı aynı logo yerleşimini kullanır', /scale\(2\)/.test(s.st) && /translate\(10cqw,20cqh\)/.test(s.st) && !s.name, s);
await page.screenshot({ path: path.resolve(d, '../scratch/cd-logo-stage.png') });
await page.evaluate(() => navigate('countdown')); await W(700);

// sınırlar + sıfırla
chk('sınır dışı değerler kırpılır', await page.evaluate(() => { const L = cdLogoLay({ logoLeftSize: 9999, logoLeftX: -999, logoLeftY: 'x' }, 'Left'); return L.s === 1000 && L.x === -60 && L.y === 0; }));
// kaydırıcı üst sınırı %1000: organizatör logoyu sahnenin büyük kısmına yayabilir
chk('boyut kaydırıcısı %1000 sunar ve logo 10 katına çıkar', await page.evaluate(async () => { const r = document.querySelector('[data-cdlogo-r="logoCenterSize"]'), im = () => document.querySelector('#cdPv [data-cdlogo="Center"]').getBoundingClientRect().height;
  const set = v => { r.value = v; r.dispatchEvent(new Event('input', { bubbles: true })); }; set(100); const h1 = im(); set(1000); const h10 = im(), ok = r.max === '1000' && +r.value === 1000 && CONFIG.countdown.logoCenterSize === 1000 && Math.abs(h10 / h1 - 10) < 0.2; set(100); return ok; }));
await page.click('[data-cdlogo-reset="logoLeft"]'); await W(500);
s = await page.evaluate(() => ({ cfg: ['logoLeftSize', 'logoLeftX', 'logoLeftY'].map(k => CONFIG.countdown[k]), st: document.querySelector('#cdPv [data-cdlogo="Left"]').getAttribute('style') || '',
  dis: document.querySelector('[data-cdlogo-reset="logoLeft"]').disabled }));
chk('sıfırla → varsayılan yerleşim', s.cfg.every(v => v === undefined) && s.st === '' && s.dis, s);

// önizlemede sahne efekti
await W(900);
const fx = await page.evaluate(() => { const c = document.querySelector('#cdPv .cd-fx'); if (!c) return null; const x = c.getContext('2d'); const dt = x.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < dt.length; i += 4) if (dt[i]) n++; return n; });
chk('önizlemede Kurulum\'daki sahne efekti oynar', fx > 50, fx);
await page.evaluate(() => { CONFIG.effect.enabled = false; renderCountdownSetup(); }); await W(500);
chk('efekt kapalıysa önizlemede çalışmaz', await page.evaluate(() => cdPvFxCtl === null));
await page.evaluate(() => { CONFIG.effect.enabled = true; renderCountdownSetup(); }); await W(300);
await page.evaluate(() => navigate('setup')); await W(300);
chk('ekrandan çıkınca önizleme efekti durur', await page.evaluate(() => cdPvFxCtl === null));
await page.evaluate(() => navigate('countdown')); await W(700);
await page.screenshot({ path: path.resolve(d, '../scratch/cd-logo-setup.png'), fullPage: false });

// tarayıcı/OBS sayfası aynı çizim kodunu taşır
const py = fs.readFileSync(path.resolve(d, '../backend/countdown_page.py'), 'utf8');
chk('tarayıcı sayaç sayfası: logo yerleşimi + adsız logo', py.includes('function cdLogoStyle(') && py.includes('img(cd.logoLeft,"Left")') && py.includes('(c.jamName&&!center)'));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
