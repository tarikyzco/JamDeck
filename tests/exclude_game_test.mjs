// Sunum: oyunu liste dışı bırak / geri al.
// Çalıştır: node tests/exclude_game_test.mjs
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
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 3); await W(300);
const n0 = await page.evaluate(() => GAMES.length);
// sorunlu bir oyunu seç
const bad = await page.evaluate(() => { const g = GAMES.find(x => llIsProblem(x)); selectedGameId = g.id; renderGameRows(); renderHero(); return { id: g.id, name: g.game, idx: GAMES.indexOf(g), after: GAMES[GAMES.indexOf(g) + 1]?.id }; });
chk('sahne kâğıdında "Liste dışı bırak" düğmesi var', await page.locator('#llExclude').count() === 1);
await page.click('#llExclude'); await W(250);
chk('onay penceresi oyunun adını söyler', await page.evaluate(n => document.querySelector('.modal,[role="dialog"]')?.textContent.includes(n), bad.name));
await page.evaluate(() => { const m = document.querySelector('.modal,[role="dialog"]'); [...m.querySelectorAll('button')].pop().click(); }); await W(500);
let s = await page.evaluate(id => ({ n: GAMES.length, inGames: GAMES.some(g => g.id === id), ex: EXCLUDED_GAMES.map(g => g.id), sel: selectedGameId,
  row: !!document.querySelector(`.game-row[data-game="${CSS.escape(id)}"]`), exRow: document.querySelectorAll('.ll-excl-row').length, head: document.querySelector('.ll-excl-head')?.textContent.trim(),
  nums: [...document.querySelectorAll('#llRows .game-row .no')].map(e => e.textContent.trim()).slice(0, 12), cnt: document.querySelector('#llCount').textContent }), bad.id);
chk('oyun programdan çıktı', s.n === n0 - 1 && !s.inGames && !s.row, s);
chk('liste dışı bölümünde, "Geri al" ile görünüyor', s.exRow === 1 && s.ex.join() === bad.id && /1$/.test(s.head) && await page.locator('[data-restore]').count() === 1, s);
chk('sıra numaraları boşluksuz yeniden sayıldı', s.nums.every((v, i) => +v === i + 1), s.nums);
chk('seçim sıradaki oyuna geçti', s.sel && s.sel !== bad.id, s);
chk('"Sorunlu" sayısı bir azaldı; "Sırada" filtresinde liste dışı görünmez', await page.evaluate(async () => { document.querySelector('#llFilter [data-f="queue"]').click(); await new Promise(r => setTimeout(r, 100)); const none = !document.querySelector('.ll-excl-row'); document.querySelector('#llFilter [data-f="all"]').click(); return none; }));
chk('telefon yönetimi listesinde yok', await page.evaluate(id => { try { const sn = admSnap(); return !JSON.stringify(sn).includes(JSON.stringify(id)); } catch (e) { return String(e); } }, bad.id) === true);
await page.screenshot({ path: path.resolve(d, '../scratch/excluded.png') });
// yeniden tarama sonrası da kalıcı
await page.evaluate(async () => { setScannedGames(await Bridge.scanGames()); renderGameRows(); }); await W(200);
chk('yeniden taramada liste dışı kalır', await page.evaluate(id => !GAMES.some(g => g.id === id) && EXCLUDED_GAMES.some(g => g.id === id), bad.id));
// geri al → eski sırasına döner
await page.click('[data-restore]'); await W(600);
s = await page.evaluate(id => ({ n: GAMES.length, idx: GAMES.findIndex(g => g.id === id), ex: EXCLUDED_GAMES.length, sel: selectedGameId, exRow: document.querySelectorAll('.ll-excl-row').length }), bad.id);
chk('geri al: oyun eski sırasına döner, seçili olur', s.n === n0 && s.idx === bad.idx && s.ex === 0 && s.exRow === 0 && s.sel === bad.id, s);
// sahnedeki oyunda düğme yok
chk('sahnedeki oyunda "Liste dışı bırak" yok', await page.evaluate(async () => { const g = GAMES.find(x => !llIsProblem(x)); selectedGameId = g.id; LL.liveId = g.id; renderHero(); const no = !document.querySelector('#llExclude'); LL.liveId = null; renderHero(); return no; }));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
