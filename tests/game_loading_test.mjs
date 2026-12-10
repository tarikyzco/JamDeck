// Oyun açılıyor durumu (game:loading) + tam ekrana zorlama ayarı (genel + oyun bazında).
// game:loading → masada ve sahnede "Oyun açılıyor…", kapı basılamaz (startTimer no_gate);
// timer:waiting → "Süreyi başlat"; yüklenirken iptal (game:closed {cancelled}) → "hazır", sunuldu işaretlenmez.
// Çalıştır: node tests/game_loading_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;
let P = 0, F = 0;
const step = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
await page.goto(url);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
const wait = ms => page.waitForTimeout(ms);

// ---- genel ayar: Kurulum › Sunum
step('default config: launcher.forceFullscreen = true', await page.evaluate(() => CONFIG.launcher.forceFullscreen === true));
const box = await page.$('#suForceFs');
step('setup shows "force full screen" switch, on', !!box && await box.isChecked());

await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 5);
await wait(200);

// ---- oyun bazında anahtar
const g = await page.evaluate(() => { const g = GAMES.find(x => !llIsProblem(x) && !llIsWeb(x)); llSelect(g.id); return g.id; });
await wait(150);
step('per-game switch visible next to Edit', !!(await page.$('#llForceFs')) && await page.isChecked('#llForceFs'));
await page.click('#llForceFs'); await wait(100);
step('per-game off → bridge option noForceFullscreen=true', await page.evaluate(id => Bridge.getGameOptions(id).then(o => o.noForceFullscreen === true), g));
await page.click('#llForceFs'); await wait(100);
step('per-game on again → option cleared', await page.evaluate(id => Bridge.getGameOptions(id).then(o => o.noForceFullscreen === false), g));
await page.evaluate(() => { CONFIG.launcher.forceFullscreen = false; renderHero(); });
step('global off → per-game switch hidden', !(await page.$('#llForceFs')));
await page.evaluate(() => { CONFIG.launcher.forceFullscreen = true; renderHero(); });

// ---- yükleniyor → kapı (masa)
await page.evaluate(() => { Bridge.__loadMs = 700; });
await page.click('#heroPlay'); await wait(150);
const load = await page.evaluate(() => ({ st: LL.timer && LL.timer.state, btn: !!document.querySelector('#llLoading:disabled'),
  gate: !!document.querySelector('#llGateStart'), lbl: document.querySelector('.ll-clock small')?.textContent, hint: document.querySelector('.ll-load-hint')?.textContent }));
step('game:loading → "Oyun açılıyor…" (disabled), no gate button', load.st === 'loading' && load.btn && !load.gate && /açılıyor/.test(load.lbl || ''), JSON.stringify(load));
step('Esc-cancel hint shown while loading', /Esc/.test(load.hint || ''));
step('startTimer while loading → no_gate', await page.evaluate(() => Bridge.startTimer().then(r => r.ok === false && r.error === 'no_gate')));
await wait(700);
step('timer:waiting → gate button', !!(await page.$('#llGateStart')));
await page.evaluate(() => Bridge.stopGame()); await wait(200);

// ---- yüklenirken iptal → hazır, sunuldu değil
const g2 = await page.evaluate(() => { const g = GAMES.find(x => !llIsProblem(x) && !llIsWeb(x) && !LL.presented.has(x.id)); llSelect(g.id); return g.id; });
await page.click('#heroPlay'); await wait(150);
const cancelled = await page.evaluate(() => Bridge.__cancelLoad());
await wait(200);
const after = await page.evaluate(id => ({ live: LL.liveId, presented: LL.presented.has(id), st: llHeroState(GAMES.find(x => x.id === id)), play: !!document.querySelector('#heroPlay') }), g2);
step('cancel during loading → back to ready, not marked presented', cancelled && after.live === null && !after.presented && after.st === 'ready' && after.play, JSON.stringify(after));

// ---- daha önce sunulmuş oyunu yeniden açıp iptal → yine "sunuldu"
await page.evaluate(id => { LL.presented.add(id); llSelect(id); startGame(GAMES.find(x => x.id === id)); }, g2); await wait(150);
await page.evaluate(() => Bridge.__cancelLoad()); await wait(150);
step('cancel on re-present keeps "presented"', await page.evaluate(id => LL.presented.has(id), g2));

// ---- sahne ekranı
await page.evaluate(id => { LL.presented.delete(id); llSelect(id); llSetStaged(true); }, g2); await wait(200);
await page.click('#llInterStart'); await wait(150);
const stage = await page.evaluate(() => ({ btn: !!document.querySelector('#llInterLoading:disabled'), gate: !!document.querySelector('#llInterGate'), lbl: document.querySelector('.li-dur small')?.textContent }));
step('stage: "Oyun açılıyor…" disabled main button', stage.btn && !stage.gate && /açılıyor/.test(stage.lbl || ''), JSON.stringify(stage));
await wait(750);
step('stage: gate after window appears', !!(await page.$('#llInterGate')));
await page.evaluate(() => { Bridge.stopGame(); llSetStaged(false); });

// ---- 7 dil
const miss = await page.evaluate(() => ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'].filter(l => ['gate_loading', 'gate_cancel', 'su_force_fs', 'su_force_fs_sub', 'll_force_fs'].some(k => !window.JAMDECK_I18N[l].app[k])));
step('new strings present in 7 languages', miss.length === 0, miss.join(','));

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
