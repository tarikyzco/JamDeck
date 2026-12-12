// Sunum sahnesi ("Sahneye yansıt") + daraltılabilir sol ray.
// Sahne: ayrı pencere yok (tam ekran kiosk), kapak görseli (yoksa addan yedek kapak), durumlar (sıradaki →
// şimdi sahnede → süre doldu → az önce sunuldu → sunumlar bitti), tek ana düğme, ←/→ gezinme, Esc çıkış,
// fare durunca kumanda solar, 1280×720 ve 1920×1080'de taşma yok.
// Ray: Ctrl+B / düğme ile yalnız-ikon moduna geçer, seçim CONFIG.ui.railMini'de kalır, dar pencerede varsayılan dar.
// Çalıştır: node tests/stage_card_test.mjs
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
const page = await openPage({ width: 1920, height: 1080 });
const wait = ms => page.waitForTimeout(ms);
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 5);
await wait(300);

// ---- sahneye yansıt: aynı pencere, kabuk gizli, kart
await page.evaluate(() => { LL.presented.clear(); LL.begun=true; llSelect(GAMES[0].id); });
await page.click('#llFull');
await wait(300);
const s1 = await page.evaluate(() => ({ kiosk: document.body.classList.contains('kiosk-mode'), card: !!document.querySelector('.ll-inter-card'),
  rail: getComputedStyle(document.querySelector('.rail')).display, prog: getComputedStyle(document.querySelector('.ll-program')).display,
  img: !!document.querySelector('.ll-inter-card .li-art img'), no: document.querySelector('.li-no')?.textContent, of: document.querySelector('.li-of')?.textContent,
  state: document.querySelector('.li-state')?.textContent.trim(), go: document.querySelectorAll('.ll-inter-card .li-go').length }));
step('stage view in the same window (kiosk, shell hidden)', s1.kiosk && s1.rail === 'none' && s1.prog === 'none' && s1.card);
step('stage shows the game cover', s1.img);
step('big number + total ("01" / "/ 24")', s1.no === '01' && /\/\s*24/.test(s1.of || ''), `${s1.no} ${s1.of}`);
step('state = "Sıradaki"', /Sıradaki/.test(s1.state || ''), s1.state);
step('exactly one main button', s1.go === 1);

// ---- kapaksız oyun → yedek kapak (baş harfler)
const noCover = await page.evaluate(() => { const g = GAMES.find(x => !x.cover); llSelect(g.id); const ph = document.querySelector('.li-art.ph .li-ph-t');
  return { ph: !!ph, txt: ph && ph.textContent, ini: cdInitials(g.game) }; });
step('coverless game → fallback cover with initials', noCover.ph && noCover.txt === noCover.ini && !!noCover.txt, JSON.stringify(noCover));

// ---- ←/→ gezinme
await page.evaluate(() => llSelect(GAMES[0].id));
await page.keyboard.press('ArrowRight'); await wait(120);
const r1 = await page.evaluate(() => GAMES.indexOf(GAMES.find(x => x.id === selectedGameId)));
await page.keyboard.press('ArrowLeft'); await page.keyboard.press('ArrowLeft'); await wait(120);
const r2 = await page.evaluate(() => GAMES.indexOf(GAMES.find(x => x.id === selectedGameId)));
step('→ next game, ← previous (clamped at first)', r1 === 1 && r2 === 0, `${r1},${r2}`);

// ---- kapak oranı görselden (dikey 600×800 → ~0.75)
await wait(300);
const ar = await page.evaluate(() => parseFloat(getComputedStyle(document.querySelector('#llStageArt')).getPropertyValue('--ar')));
step('cover frame follows image aspect (portrait)', Math.abs(ar - 0.75) < 0.02, String(ar));

// ---- başlat → şimdi sahnede (bekliyor) → süreyi başlat → sürüyor → süre doldu → bitir/sıradaki
await page.click('#llInterStart'); await wait(500);
const live = await page.evaluate(() => ({ card: !!document.querySelector('.ll-inter-card'), st: document.querySelector('.li-state')?.textContent.trim(),
  gate: !!document.querySelector('#llInterGate'), clock: document.querySelector('#llTimerVal')?.textContent, hint: !!document.querySelector('.li-hint') }));
step('live game keeps the stage card (no desk UI on projector)', live.card);
step('live: "Şimdi sahnede" + gate button + clock', /Şimdi sahnede/.test(live.st) && live.gate && /\d\d:\d\d/.test(live.clock || ''), JSON.stringify(live));
step('live: arrow hint hidden', !live.hint);
const before = await page.evaluate(() => selectedGameId);
await page.keyboard.press('ArrowRight'); await wait(100);
step('arrows ignored while a game is live', await page.evaluate(b => selectedGameId === b, before));
await page.click('#llInterGate'); await wait(600);
step('timer running → finish button', !!(await page.$('#llInterFinish')));
await page.evaluate(() => { llSetTimer({ state: 'over', remaining: 0 }); document.querySelector('#timesup')?.remove(); }); await wait(100);
step('time over → "Süre bitti" stamp', await page.evaluate(() => document.querySelector('.li-state.is-over') !== null));
await page.click('#llInterFinish'); await wait(500);
const after = await page.evaluate(b => ({ live: LL.liveId, sel: selectedGameId, presented: LL.presented.has(b), st: document.querySelector('.li-state')?.textContent.trim() }), before);
step('finish → next game selected, stage says "Sıradaki"', after.live === null && after.sel !== before && after.presented && /Sıradaki/.test(after.st), JSON.stringify(after));

// ---- oyun kendiliğinden kapandı → "az önce sunuldu" kartı + sıradaki düğmesi
await page.click('#llInterStart'); await wait(400);
const cur = await page.evaluate(() => selectedGameId);
await page.evaluate(() => Bridge.stopGame()); await wait(500);
const closed = await page.evaluate(() => ({ st: document.querySelector('.li-state')?.textContent.trim(), next: !!document.querySelector('#llInterNext') }));
step('game closed → "Şimdi sahnede" (team still talking) + next button', /Şimdi sahnede/.test(closed.st) && closed.next, JSON.stringify(closed));
await page.click('#llInterNext'); await wait(200);
step('next button selects next game', await page.evaluate(c => selectedGameId !== c, cur));

// ---- sunumlar bitti
await page.evaluate(() => { GAMES.forEach(g => LL.presented.add(g.id)); LL.browse = false; renderHero(); });
step('all presented → "Sunumlar bitti" card, no main button', await page.evaluate(() => !!document.querySelector('.li-alldone') && !document.querySelector('.ll-inter-card .li-go')));
await page.evaluate(() => { LL.presented.clear(); LL.begun=true; llSelect(GAMES[0].id); });

// ---- fare hareketsiz → imleç/kumanda solar; hareket → geri gelir
await page.mouse.move(400, 400); await wait(2900);
step('idle mouse → controls fade (body.ll-idle)', await page.evaluate(() => document.body.classList.contains('ll-idle')));
await page.mouse.move(420, 420); await wait(80);
step('mouse move → controls back', await page.evaluate(() => !document.body.classList.contains('ll-idle')));

// ---- taşma yok: 1920×1080 ve 1280×720, uzun ad
for (const vp of [{ width: 1920, height: 1080 }, { width: 1280, height: 720 }]) {
  await page.setViewportSize(vp); await wait(150);
  await page.evaluate(() => { GAMES[0].game = 'The Extraordinarily Long Adventures of a Tiny Robot Who Lost Its Way Home'; GAMES[0].team = 'A Collective of Very Many People With Long Names'; llSelect(GAMES[0].id); });
  await wait(200);
  const of = await page.evaluate(() => { const c = document.querySelector('.ll-inter-card'), r = c.getBoundingClientRect();
    const out = [...c.querySelectorAll('*')].filter(e => { const b = e.getBoundingClientRect(); return b.width && (b.right > innerWidth + 1 || b.bottom > innerHeight + 1); }).map(e => e.className);
    return { out, h: Math.round(r.height), vh: innerHeight }; });
  step(`no overflow at ${vp.width}×${vp.height}`, of.out.length === 0 && of.h <= of.vh, JSON.stringify(of.out.slice(0, 3)));
}

// ---- Esc → masaya dönüş
await page.keyboard.press('Escape'); await wait(200);
step('Esc exits stage view', await page.evaluate(() => !llStaged && !document.body.classList.contains('kiosk-mode') && !document.querySelector('.ll-inter-card')));
await page.close();

// ================= DARALTILABİLİR RAY =================
const rp = await openPage({ width: 1440, height: 900 });
const rw = () => rp.evaluate(() => Math.round(document.querySelector('.rail').getBoundingClientRect().width));
step('wide window: rail expanded by default', (await rw()) > 150 && !(await rp.evaluate(() => document.body.classList.contains('rail-mini'))));
await rp.keyboard.press('Control+b'); await rp.waitForTimeout(300);
const mini = await rp.evaluate(() => ({ mini: document.body.classList.contains('rail-mini'), saved: CONFIG.ui && CONFIG.ui.railMini,
  lbHidden: document.querySelector('.nav-item .lb').getBoundingClientRect().width <= 1, tip: document.querySelector('.nav-item[data-nav="voting"]').dataset.tooltip,
  activeMark: getComputedStyle(document.querySelector('.nav-item.active')).boxShadow, mark: !!document.querySelector('#sidebar .jam-mark'),
  name: getComputedStyle(document.querySelector('#sidebar .brand-t')).display, aria: document.querySelector('#railToggle').getAttribute('aria-expanded') }));
step('Ctrl+B → icon-only rail (~64px)', mini.mini && (await rw()) <= 70, String(await rw()));
step('choice remembered in config', mini.saved === true);
step('labels visually hidden, tooltip names the step', mini.lbHidden && /Oylama/.test(mini.tip || ''));
step('active marker kept, jam initials kept, name hidden', /inset/.test(mini.activeMark) && mini.mark && mini.name === 'none');
step('toggle button aria-expanded=false', mini.aria === 'false');
await rp.click('.nav-item[data-nav="launcher"]'); await rp.waitForTimeout(400);
const cols = await rp.evaluate(() => { const p = document.querySelector('.ll-program').getBoundingClientRect(), s = document.querySelector('.ll-stage').getBoundingClientRect(); return { right: Math.round(s.right), vw: innerWidth, left: Math.round(p.left) }; });
step('content fills freed space (Sunum two columns)', cols.left <= 70 && cols.right >= cols.vw - 2, JSON.stringify(cols));
await rp.click('#railToggle'); await rp.waitForTimeout(300);
step('button expands again', (await rw()) > 150 && (await rp.evaluate(() => CONFIG.ui.railMini === false)));
await rp.focus('#railToggle'); await rp.keyboard.press('Enter'); await rp.waitForTimeout(300);
step('toggle is keyboard accessible (Enter)', await rp.evaluate(() => document.body.classList.contains('rail-mini')));
// Ctrl+B yazı alanında devre dışı
await rp.evaluate(() => navigate('setup')); await rp.waitForTimeout(200);
const inp = await rp.$('#screen-setup input[type="text"]');
if (inp) { await inp.focus(); await rp.keyboard.press('Control+b'); await rp.waitForTimeout(100);
  step('Ctrl+B ignored while typing', await rp.evaluate(() => document.body.classList.contains('rail-mini'))); }
await rp.close();

// dar pencere: seçim yoksa varsayılan dar; seçim varsa seçim
const np = await openPage({ width: 1100, height: 700 });
step('<1180px with no saved choice → rail narrow', await np.evaluate(() => document.body.classList.contains('rail-mini')));
await np.evaluate(() => { CONFIG.ui = { railMini: false }; applyRailMini(); });
step('saved choice wins over window width', await np.evaluate(() => !document.body.classList.contains('rail-mini')));
await np.close();

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
