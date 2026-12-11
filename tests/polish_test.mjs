// Son rötuşlar: oyun düzenleme penceresi (prompt yerine), çoğul/tekil metinler, eşitlik uyarısı (yalnız
// yönetim ekranında), boş oy/dk grafiği, kaldırılan i18n anahtarları, telefon makbuzunda saat kenar boşluğu.
// Çalıştır: node tests/polish_test.mjs
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
import fs from 'fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
const url = pathToFileURL(path.resolve(repo, 'frontend/index.html')).href;
let P = 0, F = 0;
const step = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const browser = await chromium.launch();
const errors = [];
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
page.on('dialog', d => { errors.push('NATIVE DIALOG: ' + d.type()); d.dismiss(); });
await page.goto(url);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
const wait = ms => page.waitForTimeout(ms);

// ---- 1) düzenleme penceresi
const src = fs.readFileSync(path.resolve(repo, 'frontend/index.html'), 'utf8');
step('no native prompt()/alert()/confirm() left in the app', !/[^.\w](prompt|alert|confirm)\(/.test(src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '')));
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 5);
await page.evaluate(() => llSelect(GAMES[0].id)); await wait(150);
await page.click('#heroEdit'); await wait(250);
const m1 = await page.evaluate(() => ({ open: !!document.querySelector('.edit-modal'), focus: document.activeElement.id, name: document.querySelector('#edName')?.value, max: document.querySelector('#edName')?.maxLength }));
step('Edit opens the app modal, focus in "Game name"', m1.open && m1.focus === 'edName' && m1.name === 'Ascent II' && m1.max === 80, JSON.stringify(m1));
await page.fill('#edName', '   '); await page.keyboard.press('Enter'); await wait(200);
step('empty name rejected with inline error, modal stays', await page.evaluate(() => !!document.querySelector('.edit-modal') && !document.querySelector('#edErr').hidden && document.activeElement.id === 'edName'));
await page.keyboard.press('Escape'); await wait(300);
step('Esc closes without saving, focus back on Edit', await page.evaluate(() => !document.querySelector('.edit-modal') && GAMES[0].game === 'Ascent II' && document.activeElement.id === 'heroEdit'));
await page.click('#heroEdit'); await wait(200);
await page.fill('#edName', 'Yeni Ad ' + 'x'.repeat(120)); await page.fill('#edTeam', 'Yeni Takım'); await page.keyboard.press('Enter'); await wait(400);
const saved = await page.evaluate(() => ({ g: GAMES[0].game, t: GAMES[0].team, open: !!document.querySelector('.edit-modal'), ov: Bridge.__overrides && Bridge.__overrides[GAMES[0].id] }));
step('Enter saves name+team (length-capped at 80), modal closes', !saved.open && saved.g.length === 80 && saved.g.startsWith('Yeni Ad') && saved.t === 'Yeni Takım' && saved.ov && saved.ov.team === 'Yeni Takım', JSON.stringify({ len: saved.g.length, t: saved.t }));

// ---- 2) çoğul
const pl = await page.evaluate(() => { const out = {}; for (const L of ['en', 'fr', 'de', 'es', 'pt', 'tr', 'ja']) { setLanguage(L);
  out[L] = [tn('dl_foreign', 1), tn('dl_foreign', 2), tn('adm_devices', 1), tn('res_games_n', 1), tn('games_count', 1), tn('vote_reset_body', 1)]; } setLanguage('tr'); return out; });
step('EN singular: "1 folder doesn\'t…", "1 device connected", "1 game"', pl.en[0].startsWith("1 folder doesn't") && pl.en[1].startsWith('2 folders') && pl.en[2] === '1 device connected' && pl.en[3] === '1 game' && pl.en[4] === 'game' && /^1 vote will/.test(pl.en[5]), JSON.stringify(pl.en));
step('FR/DE/ES/PT singular forms', pl.fr[2] === '1 appareil connecté' && pl.de[3] === '1 Spiel' && pl.es[4] === 'juego' && pl.pt[0].startsWith('1 pasta não pertence'), JSON.stringify([pl.fr[2], pl.de[3], pl.es[4], pl.pt[0]]));
step('TR/JA unchanged (no plural)', pl.tr[3] === '1 oyun' && !/\{n\}/.test(pl.ja.join('')));
step('admin strings number-neutral in EN', await page.evaluate(() => { const a = window.JAMDECK_I18N.en.admin; return !/\{n\} (games|places|hours)/.test(a.res_ready + a.depth_n + a.hours_n); }));

// ---- 4) kaldırılan anahtar
step('unused key vote_finalize_hint removed (all languages)', await page.evaluate(() => Object.values(window.JAMDECK_I18N).every(L => !('vote_finalize_hint' in L.app))));

// ---- 6) eşitlik uyarısı
await page.evaluate(async () => { await Bridge.startVoting(); LAST_RESULTS = { scale: 10, closed: true, running: true, categories: [],
  games: [9, 8, 8, 7, 5, 5].map((w, i) => ({ id: GAMES[i].id, name: GAMES[i].game, weighted: w, groups: {}, total_votes: 3 })) }; navigate('results'); });
await wait(300);
step('tie note hidden while the results gate is closed', await page.evaluate(() => document.querySelector('#resTie').hidden));
await page.click('#rgAll'); await wait(250);
const tie = await page.evaluate(() => { const n = document.querySelector('#resTie'); return { hidden: n.hidden, txt: n.textContent, order: resultsSorted().map(g => g.weighted).join(',') }; });
// karar (3. tur): eşit puanlılar aynı sırayı PAYLAŞIR (1,2,2,4,5,5) → not paylaşılan sıraları (2 ve 5) söyler
step('tie note names the shared places 2 and 5; order unchanged', !tie.hidden && /\b2\b/.test(tie.txt) && /\b5\b/.test(tie.txt) && !/2–3/.test(tie.txt) && tie.order === '9,8,8,7,5,5', JSON.stringify(tie));
await page.evaluate(() => navigate('resultstage')); await wait(250);
step('no tie note on the projected results stage', await page.evaluate(() => !document.querySelector('#screen-resultstage').innerText.includes('–3') && !document.querySelector('#screen-resultstage .res-tie')));
await page.evaluate(() => { LAST_RESULTS.games = LAST_RESULTS.games.map((g, i) => ({ ...g, weighted: 9 - i })); navigate('results'); });
await wait(200); await page.click('#rgAll').catch(() => {}); await wait(200);
step('no ties → no note', await page.evaluate(() => document.querySelector('#resTie').hidden));

// ---- 5) oy/dk grafiği: oy yoksa açıklama, sıfır dakikada sahte çubuk yok
await page.evaluate(() => { navigate('voting'); window.voteHistPush = () => {}; /* demo köprüsünün canlı oylarını kes */ VOTE_HIST.length = 0; const n = Date.now(); VOTE_HIST.push({ t: n - 3 * 60e3, v: 4 }, { t: n, v: 4 }); renderVoteRate(); });
await wait(150);
const rate = await page.evaluate(() => { const h = document.querySelector('#voteRate'); return { shown: h && !h.hidden, empty: !!h?.querySelector('.vt-rate-empty'), fake: [...(h?.querySelectorAll('.vt-rate-bars i') || [])].filter(i => parseFloat(i.style.height) > 0).length }; });
step('vote/min chart with no votes: empty note, no fake bars', rate.shown && rate.empty && rate.fake === 0, JSON.stringify(rate));
await page.close();

// ---- 3) telefon makbuzu: 12 saatli dillerde saat kenara yapışmıyor (320/360/390)
const driver = `
import json, os, sys, tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_pl_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
cats = [{"id": c, "label": c.title(), "weight": 10, "enabled": True} for c in ("overall", "fun", "art")]
cfg = {"scale": 10, "categories": cats, "rateLimit": {"enabled": False}, "groups": {"audience": {"enabled": True, "weight": 50, "label": "Seyirci", "access": "open", "limit": 0}}}
vs = VotingServer(); r = vs.start(port=8968, config=cfg, brand={"jamName": "Test Jam", "language": "tr"})
vs.set_current({"id": "g1", "name": "Oyun"})
print(json.dumps({"port": r["port"], "tok": r["group_tokens"]}), flush=True)
for line in sys.stdin:
    if line.strip() == "quit": vs.stop(); break
`;
const py = spawn('python', ['-c', driver, repo], { stdio: ['pipe', 'pipe', 'inherit'] });
const info = await new Promise(res => py.stdout.once('data', d => res(JSON.parse(String(d)))));
const bad = [];
for (const w of [320, 360, 390]) {
  const p = await browser.newPage({ viewport: { width: w, height: 760 } });
  await p.goto(`http://127.0.0.1:${info.port}/v/${info.tok.audience}`);
  await p.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  for (const L of ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja']) {
    const r = await p.evaluate(L => { setVoterLang(L); cats.forEach(c => selected[c.id] = 10); const g = displayed(); votedAt[g.id] = new Date(2026, 11, 10, 21, 47).getTime();
      document.body.classList.add('is-done'); fillReceipt();
      const tr = document.getElementById('rcTime').getBoundingClientRect(), sr = document.getElementById('rcStub').getBoundingClientRect(), rc = document.getElementById('receipt').getBoundingClientRect();
      return { gapR: sr.right - tr.right, gapL: tr.left - sr.left, h: tr.height, over: rc.right > innerWidth }; }, L);
    if (r.gapR < 10 || r.gapL < 10 || r.h > 20 || r.over) bad.push(`${w}/${L} ${JSON.stringify(r)}`);
  }
  await p.close();
}
py.stdin.write('quit\n');
step('voter receipt: time keeps ≥10px from stub edges, one line, all languages @320/360/390', bad.length === 0, bad.slice(0, 3).join(' '));

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
