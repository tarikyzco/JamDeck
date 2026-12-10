// Sunum akışı (Pusula v2): sıra düzenleme + kalıcılık, yeniden taramada sıra, atla/ertele →
// sıradaki, elle sunum, ara kart, sorunlu oyun nedenleri, filtre sayıları, İndir ekranı klasör bilgisi.
// Mock köprü (frontend/index.html makeBridge). Çalıştır: node tests/presentation_flow_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
await page.goto(url);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));

let P = 0, F = 0;
const step = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const wait = ms => page.waitForTimeout(ms);

await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => typeof GAMES !== 'undefined' && GAMES.length > 5);
await wait(300);

// ---- yabancı klasör Sunum'a karışmaz
step('foreign folder kept out of the program', await page.evaluate(() =>
  !GAMES.some(g => g.foreign) && FOREIGN_GAMES.length === 1));

// ---- sıra düzenleme modu
await page.click('#llEditOrder');
await wait(150);
step('edit mode shows grips + arrows', await page.evaluate(() =>
  document.querySelectorAll('#llRows [data-move][data-dir="up"]').length > 5 && !document.querySelector('#llEditTools').hidden));
const before = await page.evaluate(() => GAMES.map(g => g.id));
await page.evaluate(id => llMove(id, 0), before[2]);
await wait(400);
const after = await page.evaluate(() => GAMES.map(g => g.id));
step('move to top reorders list', after[0] === before[2] && after[1] === before[0], after.slice(0, 3).join(','));
const saved = await page.evaluate(() => ({ cfg: CONFIG.presentation.order.slice(0, 3), bridge: (Bridge.__order || []).slice(0, 3) }));
step('order persisted (config + bridge)', saved.cfg[0] === before[2] && saved.bridge[0] === before[2], JSON.stringify(saved));
step('row numbers follow the new order', await page.evaluate(id =>
  document.querySelector(`#llRows li[data-game="${id}"] .no, #llRows li[data-game="${id}"] .num`)?.textContent.trim() === '01', before[2]));

// ---- yeniden tarama: sıra korunur, yeni oyun sona, silinen düşer
await page.evaluate(async () => {
  const orig = Bridge.scanGames;
  Bridge.scanGames = async () => { const l = await orig.call(Bridge); const x = l.filter(g => g.id !== l[1].id);
    x.splice(3, 0, { ...l[0], id: 'brand-new', game: 'Brand New', foreign: false }); window.__dropped = l[1].id; return x; };
  await llRescan();
  Bridge.scanGames = orig;
});
const re = await page.evaluate(() => ({ ids: GAMES.map(g => g.id), dropped: window.__dropped }));
step('rescan keeps edited order', re.ids[0] === before[2], re.ids.slice(0, 3).join(','));
step('rescan appends new game at the end', re.ids[re.ids.length - 1] === 'brand-new');
step('rescan drops deleted game', !re.ids.includes(re.dropped));

// ---- varsayılan sıraya dön
await page.click('#llOrderReset');
await wait(200);
step('default order restores scan order', await page.evaluate(() =>
  GAMES.map(g => g.id).join() === GAMES_SCAN.map(g => g.id).join() && CONFIG.presentation.order.length === 0));
await page.click('#llEditDone');
await wait(150);

// ---- sıradaki + atla/ertele
await page.evaluate(() => { LL.presented.clear(); LL.deferred.clear(); llSelect(GAMES[0].id); });
const n1 = await page.evaluate(() => llNextOf(GAMES[0])?.id);
step('next of #1 = #2', n1 === (await page.evaluate(() => GAMES[1].id)));
await page.evaluate(() => llDefer(GAMES[0]));
await wait(150);
const def = await page.evaluate(() => ({ sel: selectedGameId, g1: GAMES[1].id, deferredStamp:
  !!document.querySelector(`#llRows [data-game="${GAMES[0].id}"] .stamp.later`), pos: GAMES[0].id }));
step('skip selects the next game', def.sel === def.g1);
step('deferred row gets "Ertelendi" stamp and stays in place', def.deferredStamp);
const lastNext = await page.evaluate(() => {
  // son oyuna kadar her şey sunuldu sayılsın → sıradaki ertelenen olmalı
  GAMES.slice(1).forEach(g => LL.presented.add(g.id));
  return llNextOf(GAMES[GAMES.length - 1])?.id === GAMES[0].id;
});
step('deferred game comes last as "next"', lastNext);
await page.evaluate(() => { LL.presented.clear(); LL.deferred.clear(); renderGameRows(); renderHero(); });

// ---- filtre sayıları tutarlı
const counts = await page.evaluate(() => {
  const n = k => +(document.querySelector('#llN_' + k)?.textContent || 0);
  return { all: n('all'), queue: n('queue'), problem: n('problem'), games: GAMES.length,
    probs: GAMES.filter(llIsProblem).length };
});
step('filter counts consistent (all = queue + problem)', counts.all === counts.games && counts.queue + counts.problem === counts.all
  && counts.problem === counts.probs, JSON.stringify(counts));

// ---- sorunlu oyun: neden + Elle sunumu başlat
const prob = await page.evaluate(() => GAMES.find(g => g.problem === 'unsupported_platform')?.id);
await page.evaluate(id => llSelect(id), prob);
await wait(150);
const why = await page.$eval('.ll-why', e => e.textContent).catch(() => '');
step('problem reason shown on stage paper', /Mac/i.test(why), why.trim().slice(0, 60));
step('primary = "Elle sunumu başlat"', !!(await page.$('#heroManual')));
await page.click('#heroManual');
await wait(400);
const man = await page.evaluate(() => ({ last: Bridge.__lastManual, live: LL.liveId, manual: LL.liveManual }));
step('manual presentation via launchManual', man.last && man.last.gameId === prob && man.live === prob && man.manual === true, JSON.stringify(man.last));
step('manual launch sends presentation number + next text', man.last && man.last.opts && man.last.opts.number >= 1 && typeof man.last.opts.next === 'string');
step('waiting gate → "Süreyi başlat"', !!(await page.$('#llGateStart')));
await page.click('#llGateStart');
await wait(500);
step('timer running → "Bitir · sıradaki"', !!(await page.$('#llFinish')));
await page.click('#llFinish');
await wait(400);
step('finish ends live game + selects next', await page.evaluate(id => LL.liveId === null && selectedGameId !== id && LL.presented.has(id), prob));

// ---- ara kart (sahneye yansıt, sahnede oyun yok)
await page.evaluate(() => llSetStaged(true));
await wait(300);
const inter = await page.evaluate(() => ({ card: !!document.querySelector('.ll-inter-card'),
  txt: document.querySelector('.ll-inter-card')?.textContent || '', up: Bridge.__upcoming }));
step('interlude card shown when staged', inter.card);
step('interlude says "Sıradaki" with number', /Sıradaki/.test(inter.txt) && /\d{2}/.test(inter.txt), inter.txt.replace(/\s+/g, ' ').slice(0, 60));
step('interlude tells server the upcoming game', !!inter.up);
await page.evaluate(() => llSetStaged(false));
await wait(200);

// ---- İndir: klasör yolu + yabancı klasör bilgisi + dikkat isteyen
await page.evaluate(() => navigate('download'));
await wait(600);
step('games folder path is a button', await page.$eval('#dlOpenDir', e => e.tagName === 'BUTTON' && /JamGames/.test(e.textContent)));
await page.click('#dlOpenDir');
step('click path opens folder', await page.evaluate(() => !!Bridge.__openedDir));
step('foreign folders info shown', await page.$eval('#dlForeign', e => !e.hidden && /1/.test(e.textContent)).catch(() => false));
step('attention list shows problem games', (await page.$$('#dlAttn .dl-attn-row')).length >= 1);
step('all ready → primary "Sunuma geç"', await page.$eval('#dlGoPresent', e => !e.hidden));

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
