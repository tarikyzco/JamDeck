// Kurulum önizlemesi: sahne karosunda seçili sahne efekti canlı oynar.
// Çalıştır: node tests/setup_preview_fx_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1536, height: 864 } });
const errs = []; page.on('pageerror', e => errs.push(e.message));
await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
await page.waitForTimeout(1500);
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const W = ms => page.waitForTimeout(ms);
const drawn = () => page.evaluate(() => { const c = document.querySelector('#suPvFx'); if (!c) return -1; const x = c.getContext('2d'); const dt = x.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < dt.length; i += 4) if (dt[i]) n++; return n; });

await page.evaluate(() => { CONFIG.effect.enabled = true; CONFIG.effect.name = 'snow'; CONFIG.effect.intensity = 150; navigate('launcher'); navigate('setup'); });
await W(1200);
let s = await page.evaluate(() => { const st = document.querySelector('.su-pv-stage').getBoundingClientRect(); return { ar: st.width / st.height, ctl: !!window.__suPvFx() }; });
chk('sahne karosu 16:9', Math.abs(s.ar - 16 / 9) < 0.05, s);
chk('açılışta seçili efekt önizlemede oynuyor', s.ctl && await drawn() > 30, await drawn());
// başka efekt seç → önizleme o efekte geçer
const a = await drawn();
await page.evaluate(() => { const st = document.querySelector('[data-su-tab="look"],[data-su-tab]'); }); // sekme yapısından bağımsız: kartı doğrudan tetikle
await page.evaluate(() => document.querySelector('[data-fx="spotlights"]').click()); await W(900);
const bN = await drawn();
chk('efekt değişince önizleme değişir', await page.evaluate(() => CONFIG.effect.name === 'spotlights') && bN > 30 && bN !== a, { a, bN });
await page.screenshot({ path: path.resolve(d, '../scratch/su-pv-fx.png') });
// "Yok" → durur ve tuval boş
await page.evaluate(() => document.querySelector('[data-fx="none"]').click()); await W(400);
chk('"Yok" seçilince önizlemede efekt yok', await page.evaluate(() => window.__suPvFx() === null));
// kapat/aç anahtarı
await page.evaluate(() => { document.querySelector('[data-fx="confetti"]').click(); }); await W(500);
chk('yeniden efekt seçince oynar', await page.evaluate(() => !!window.__suPvFx()) && await drawn() > 30);
await page.evaluate(() => { const c = document.querySelector('#suFxOn'); c.checked = false; c.dispatchEvent(new Event('change', { bubbles: true })); }); await W(300);
chk('efekt kapatılınca önizleme durur', await page.evaluate(() => window.__suPvFx() === null));
await page.evaluate(() => { const c = document.querySelector('#suFxOn'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); }); await W(500);
// yoğunluk
const lo = await (async () => { await page.evaluate(() => { const r = document.querySelector('#suFxInt'); r.value = r.min; r.dispatchEvent(new Event('input', { bubbles: true })); }); await W(700); return drawn(); })();
const hi = await (async () => { await page.evaluate(() => { const r = document.querySelector('#suFxInt'); r.value = r.max; r.dispatchEvent(new Event('input', { bubbles: true })); }); await W(700); return drawn(); })();
chk('yoğunluk kaydırıcısı önizlemeye yansır', hi > lo, { lo, hi });
// metin efektin üstünde okunur kalır (tuval arkada)
chk('efekt yazının arkasında', await page.evaluate(() => { const c = document.querySelector('#suPvFx'); return getComputedStyle(c).zIndex === '-1' && getComputedStyle(c).position === 'absolute'; }));
// ekrandan çıkınca durur
await page.evaluate(() => navigate('launcher')); await W(300);
chk('Kurulum\'dan çıkınca önizleme efekti durur', await page.evaluate(() => window.__suPvFx() === null));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
