// Sahneye yansıt modunda sunulmuş oyun için "Yeniden sun" düğmesi.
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
await page.evaluate(() => { navigate('launcher'); }); await page.waitForTimeout(300);
const st = async () => page.evaluate(() => ({ again: !!document.querySelector('#llInterAgain'), next: !!document.querySelector('#llInterNext'), start: !!document.querySelector('#llInterStart'),
  txt: document.querySelector('#llInterAgain')?.textContent.trim(), primary: document.querySelectorAll('.ll-inter-card .li-go').length }));
await page.evaluate(() => { const g = GAMES.find(x => !llIsProblem(x)); window.__g = g.id; llSelect(g.id); llSetStaged(true); }); await page.waitForTimeout(400);
let s = await st();
chk('sunulmamış oyunda "Yeniden sun" yok, "Başlat" var', !s.again && s.start, s);
await page.evaluate(() => { LL.presented.add(window.__g); LL.browse = true; llSelect(window.__g); renderInterlude(GAMES.find(x=>x.id===window.__g)); }); await page.waitForTimeout(400);
s = await st();
chk('sunulmuş oyunda "Yeniden sun" var', s.again && s.txt === 'Yeniden sun', s);
chk('ana düğme tek kalır (Sıradaki)', s.primary === 1 && s.next, s);
await page.screenshot({ path: path.resolve(d, '../scratch/stage-again.png') });
const started = await page.evaluate(async () => { let got = null; const o = window.startGame; window.startGame = (g, opt) => { got = g.id; }; document.querySelector('#llInterAgain').click(); await new Promise(r => setTimeout(r, 200)); window.startGame = o; return got; });
chk('tıklayınca aynı oyun yeniden başlar', started === await page.evaluate(() => window.__g), started);
chk('7 dilde metin', await page.evaluate(() => ['tr','en','fr','de','es','pt','ja'].every(l => (window.JAMDECK_I18N[l].app.ll_present_again || '').length > 2)));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
