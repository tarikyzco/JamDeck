// Marka: jam adı ve slogan ayrı ayrı gizlenebilir.
// Çalıştır: node tests/brand_show_test.mjs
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
await page.evaluate(() => { CONFIG.jam.name = 'Kış Jamı'; CONFIG.jam.tagline = 'Soğuk Tema'; window.__refreshBrand(); navigate('launcher'); navigate('setup'); }); await W(600);
const rail = () => page.evaluate(() => ({ n: document.querySelector('#sidebar .jam-name').textContent, t: document.querySelector('#sidebar .jam-tag').textContent,
  nv: getComputedStyle(document.querySelector('#sidebar .jam-name')).display, pv: document.querySelector('.su-pv-name').textContent }));
let r = await rail();
chk('varsayılan: ad ve slogan görünür, anahtarlar açık', r.n === 'Kış Jamı' && r.t === 'Soğuk Tema' && await page.evaluate(() => document.querySelector('#suNameShow').checked && document.querySelector('#suTagShow').checked), r);
await page.evaluate(() => { const c = document.querySelector('#suNameShow'); c.checked = false; c.dispatchEvent(new Event('change', { bubbles: true })); }); await W(400);
r = await rail();
chk('ad kapatılınca kenar çubuğunda ve önizlemede yok', r.n === '' && r.nv === 'none' && r.pv === '' && r.t === 'Soğuk Tema', r);
chk('ayar kaydedilir (showName=false), ad silinmez', await page.evaluate(() => CONFIG.jam.showName === false && CONFIG.jam.name === 'Kış Jamı'));
await page.evaluate(() => { const i = document.querySelector('#suName'); i.value = 'Yeni Ad'; i.dispatchEvent(new Event('input', { bubbles: true })); }); await W(200);
chk('gizliyken ad yazılsa da ekrana çıkmaz', (await rail()).n === '');
await page.evaluate(() => { const c = document.querySelector('#suTagShow'); c.checked = false; c.dispatchEvent(new Event('change', { bubbles: true })); }); await W(300);
chk('slogan kapatılınca yok', (await rail()).t === '');
// sahneler
chk('sayaç bağlamında ad ve tema boş', await page.evaluate(() => { const c = cdCtx ? cdCtx() : null; return c ? (c.jamName === '' && c.jamTheme === '') : true; }));
await page.evaluate(() => navigate('launcher')); await page.waitForFunction(() => GAMES.length > 5);
await page.evaluate(() => { LL.presented.clear(); LL.begun = false; llSelect(GAMES[0].id); llSetStaged(true); }); await W(400);
chk('sahne açılış kartında ad yok', await page.evaluate(() => !document.querySelector('.li-pre-jam') && !document.querySelector('.ll-inter-card').textContent.includes('Yeni Ad')));
await page.evaluate(() => { LL.begun = true; renderInterlude(GAMES[0]); }); await W(300);
chk('oyun kartında jam adı etiketi yok', await page.evaluate(() => !document.querySelector('.li-jam')));
await page.evaluate(() => llSetStaged(false)); await W(200);
// geri aç
await page.evaluate(() => navigate('setup')); await W(500);
chk('Kuruluma dönünce anahtarlar kapalı durur', await page.evaluate(() => !document.querySelector('#suNameShow').checked && !document.querySelector('#suTagShow').checked));
await page.evaluate(() => { for (const id of ['#suNameShow', '#suTagShow']) { const c = document.querySelector(id); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); } }); await W(300);
r = await rail();
chk('yeniden açınca ad ve slogan geri gelir', r.n === 'Yeni Ad' && r.t === 'Soğuk Tema', r);
chk('7 dilde "Göster" var', await page.evaluate(() => ['tr','en','fr','de','es','pt','ja'].every(l => JAMDECK_I18N[l].app.jam_show)));
chk('konsol hatası yok', errs.length === 0, errs);
await page.screenshot({ path: path.resolve(d, '../scratch/brand-show.png') });
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
