// README ekran görüntüleri — güncel (Pusula) arayüzden, istenen dilde, 1600×900.
// Kullanım (repo kökünden):
//   node tools/capture_screens.mjs tr        → docs/*.png (ek yok)
//   node tools/capture_screens.mjs en        → docs/*-en.png
//   node tools/capture_screens.mjs tr <klasör>  → ayrıca JamDeck-Guide.html'in ek görüntüleri
//                                              (qr, sonuc-kapi, kilavuz) bu klasöre; gömmek için
//                                              python tools/guide_images.py <klasör>
// Masaüstü ekranları sahte (mock) köprüyle çekilir (frontend/index.html tarayıcıda açılınca
// kendi mock köprüsünü kullanır); demo oyun listesi, kapaklar ve sonuçlar bu betikte üretilir
// (ağ yok, itch.io'dan bir şey indirilmez). Telefon oy sayfası ve kod panosu için gerçek oylama
// sunucusu kısa süreliğine 127.0.0.1'de başlatılır (python gerekir); LOCALAPPDATA geçici bir
// klasöre yönlendirilir → gerçek kullanıcı verisine (%LOCALAPPDATA%\JamDeck) dokunulmaz.
// Oyun üstü "Süreyi başlat" kapısı ayrı bir tkinter penceresidir (backend/overlay.py) ve ekranı
// kaplar; burada çekilmez — masaüstündeki karşılığı (Sunum'da "Süreyi başlat" düğmesi) çekilir.
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';

const lang = process.argv[2] || 'en';
const sfx = lang === 'tr' ? '' : `-${lang}`;
const repo = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '..');
const out = name => path.join(repo, 'docs', `${name}${sfx}.png`);
const extraDir = process.argv[3] ? path.resolve(process.argv[3]) : null;   // rehber için ek kareler (isteğe bağlı)
if (extraDir) fs.mkdirSync(extraDir, { recursive: true });
const VERSION = '3.1.0';
const TR = lang === 'tr';
const JAM = 'Kuzey Jam 2026';
const TAGLINE = TR ? '48 saat · Tema: Yankı' : '48 hours · Theme: Echo';

// ---------------------------------------------------------------- demo verisi
// Uydurma oyun/takım adları; kapaklar betikte çizilen SVG'ler (veri URL'si).
const DEMO = [
  ['Lantern Keeper',     'Mavi Tilki',        'unity',     'm'],
  ['Echo Drift',         'Team Kumru',        'godot',     's'],
  ['Paper Moon Express', 'Tavşan Kafası',     'unity',     'c'],
  ['Signal Lost',        'Night Owls',        'unreal',    'g'],
  ['Bramble & Bolt',     'Pixel Kahvesi',     'gamemaker', 'w'],
  ['Tidebound',          'Fırtına Ekibi',     'godot',     'w'],
  ['Hollow Choir',       'Glitch Garden',     'unity',     'm'],
  ['Clockwork Garden',   'Atölye 7',          'web',       'c'],
  ['Neon Courier',       'Byte Bandits',      'unity',     's'],
  ['Frostline',          'Kar Tanesi Games',  'godot',     'm'],
  ['Beacon Street',      'Yosun Lab',         'unreal',    'c'],
  ['Orbit Bakery',       'Crumb Collective',  'gamemaker', 'g'],
  ['Shadow Puppets',     'Perde Arkası',      'unity',     's'],
  ['Last Ferry',         'Rıhtım',            'godot',     'w'],
];
const PALETTES = [
  ['#1b2a4a', '#f2a65a', '#fde2b8'], ['#0f3d3e', '#62d2a2', '#e8fff4'], ['#2d1b4e', '#ff6f91', '#ffd6e0'],
  ['#14213d', '#fca311', '#e5e5e5'], ['#3a1c14', '#e76f51', '#f4d6a0'], ['#062a3a', '#48cae4', '#caf0f8'],
  ['#1e1e2f', '#b388eb', '#f3e8ff'], ['#24361f', '#a7c957', '#f2e8cf'], ['#10002b', '#ff00a0', '#00f5d4'],
  ['#0b2545', '#8ecae6', '#ffffff'], ['#2b2d42', '#ef233c', '#edf2f4'], ['#3d2c1e', '#f6bd60', '#f7ede2'],
  ['#1a1a1a', '#e9c46a', '#f1faee'], ['#003049', '#f77f00', '#fcbf49'],
];
function rnd(seed) { let s = seed * 9301 + 49297; return () => ((s = (s * 9301 + 49297) % 233280) / 233280); }
function cover(i, title, motif) {
  const [bg, ac, lt] = PALETTES[i % PALETTES.length], r = rnd(i + 3), W = 630, H = 500;
  let art = '';
  if (motif === 'm') {            // dağlar + ay
    art += `<circle cx="${430 + r() * 80}" cy="${120 + r() * 40}" r="${46 + r() * 20}" fill="${lt}" opacity=".9"/>`;
    for (let k = 0; k < 3; k++) {
      let p = `0,${H}`; const base = 250 + k * 70;
      for (let x = 0; x <= W; x += 70) p += ` ${x},${base - r() * (120 - k * 25)}`;
      art += `<polygon points="${p} ${W},${H}" fill="${k === 0 ? ac : k === 1 ? bg : '#000'}" opacity="${[.55, .8, .55][k]}"/>`;
    }
  } else if (motif === 's') {     // gün batımı + ızgara
    art += `<circle cx="315" cy="250" r="130" fill="${ac}"/>`;
    for (let k = 0; k < 6; k++) art += `<rect x="150" y="${220 + k * 22}" width="330" height="${4 + k * 2}" fill="${bg}"/>`;
    art += `<rect x="0" y="330" width="${W}" height="170" fill="${bg}"/>`;
    for (let k = 0; k <= 12; k++) art += `<line x1="${315 + (k - 6) * 20}" y1="330" x2="${315 + (k - 6) * 120}" y2="${H}" stroke="${lt}" stroke-opacity=".5" stroke-width="2"/>`;
    for (let k = 0; k < 6; k++) art += `<line x1="0" y1="${336 + k * k * 5}" x2="${W}" y2="${336 + k * k * 5}" stroke="${lt}" stroke-opacity=".5" stroke-width="2"/>`;
  } else if (motif === 'w') {     // dalgalar
    for (let k = 0; k < 5; k++) {
      const y = 200 + k * 60, a = 18 + r() * 14;
      art += `<path d="M0 ${y} Q 80 ${y - a} 160 ${y} T 320 ${y} T 480 ${y} T 640 ${y} V ${H} H 0 Z" fill="${k % 2 ? ac : lt}" opacity="${.25 + k * .12}"/>`;
    }
  } else if (motif === 'c') {     // şehir silueti + pencereler
    art += `<circle cx="${120 + r() * 60}" cy="110" r="40" fill="${lt}" opacity=".85"/>`;
    for (let x = 0; x < W; x += 54) {
      const h = 120 + r() * 220;
      art += `<rect x="${x}" y="${H - h}" width="48" height="${h}" fill="#000" opacity=".55"/>`;
      for (let wy = H - h + 14; wy < H - 10; wy += 26) for (let wx = x + 8; wx < x + 42; wx += 14)
        if (r() > .55) art += `<rect x="${wx}" y="${wy}" width="7" height="10" fill="${ac}"/>`;
    }
  } else {                        // geometrik
    for (let k = 0; k < 9; k++) art += `<rect x="${r() * W}" y="${r() * H}" width="${40 + r() * 120}" height="${40 + r() * 120}" fill="${k % 2 ? ac : lt}" opacity="${.25 + r() * .5}" transform="rotate(${r() * 90} 315 250)"/>`;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
    <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${bg}"/><stop offset="1" stop-color="#000"/></linearGradient></defs>
    <rect width="${W}" height="${H}" fill="url(#g)"/>${art}
    <text x="34" y="${H - 38}" font-family="'Segoe UI Black','Arial Black',Impact,sans-serif" font-size="${title.length > 14 ? 44 : 54}" fill="${lt}" stroke="#000" stroke-opacity=".35" stroke-width="2">${title.replace(/&/g, '&amp;')}</text>
  </svg>`;
  return 'data:image/svg+xml;base64,' + Buffer.from(svg).toString('base64');
}
// platform/sorun alanları arka ucun scanGames sözleşmesiyle aynı (platform, problem, runnable)
const PLATFORM = { g9: 'vr', g11: 'mac', g14: 'jar' };
const GAMES_DEMO = DEMO.map(([game, team, engine, motif], i) => {
  const id = 'g' + (i + 1), platform = engine === 'web' ? 'web' : (PLATFORM[id] || 'windows');
  const g = { id, team, game, engine, cover: cover(i, game, motif), platform, problem: null, runnable: true, foreign: false,
    exes: engine === 'web' ? ['index.html'] : platform === 'jar' ? ['LastFerry.jar']
      : (i % 4 === 0 ? ['Game.exe', 'UnityCrashHandler64.exe'] : [`${game.replace(/[^A-Za-z]/g, '')}.exe`]),
    currentExe: 0, is_web: engine === 'web' };
  if (platform === 'mac') Object.assign(g, { problem: 'unsupported_platform', runnable: false, exes: [] });
  return g;
});
// oyun klasöründe bu jam'e ait olmayan eski bir klasör (Sunum listesine karışmaz, İndir'de bilgi olarak görünür)
const FOREIGN_DEMO = { id: 'eski-jam-2025', team: '', game: 'eski-jam-2025', cover: null, exes: [], currentExe: 0,
  engine: 'other', platform: 'none', problem: 'empty', runnable: false, foreign: true };
// sıralama (yalnız sıra görünür; ağırlıklı puan arka planda)
const RANK = ['g7', 'g2', 'g10', 'g1', 'g5', 'g12', 'g3', 'g9', 'g4', 'g13', 'g6', 'g8', 'g11', 'g14'];
const RESULTS = RANK.map((id, k) => {   // jüri 5 kişi, seyirci/ekip oyları oyuna göre değişir
  const g = GAMES_DEMO.find(x => x.id === id), w = 88.4 - k * 3.7 - (k % 3) * 0.6;
  return { id, name: g.game, weighted: Math.round(w * 100) / 100, total_votes: 5 + (38 - k) + (11 - (k % 4)),
    groups: { jury: { score: +(w / 10).toFixed(1), count: 5 }, audience: { score: +(w / 10 - .4).toFixed(1), count: 38 - k }, team: { score: +(w / 10 - .2).toFixed(1), count: 11 - (k % 4) } } };
});

// ---------------------------------------------------------------- masaüstü (mock köprü)
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, reducedMotion: 'no-preference' });
await page.goto(pathToFileURL(path.join(repo, 'frontend', 'index.html')).href);
// Bridge/CONFIG üst düzey `let` → window'da değil, global isimle erişilir
await page.waitForFunction(() => typeof Bridge !== 'undefined' && Bridge && typeof CONFIG !== 'undefined' && CONFIG && document.querySelector('#screen-setup'), null, { timeout: 15000 });
await page.waitForTimeout(1200);

async function setup(fn, arg) { await page.evaluate(fn, arg); await page.waitForTimeout(900); }
async function clean() {   // anlık bildirimler / ipuçları kareye girmesin
  await page.evaluate(() => document.querySelectorAll('.toast-stack, .tooltip, [role=tooltip]').forEach(e => e.remove()));
  await page.evaluate(() => { if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur(); });
  await page.mouse.move(1599, 899);
}
async function shotExtra(name) {
  if (!extraDir) return;
  await clean();
  await page.screenshot({ path: path.join(extraDir, `${name}.png`) });
  console.log('✓ (rehber)', name + '.png');
}
async function shot(name) {
  await clean();
  await page.screenshot({ path: out(name) });
  console.log('✓', path.basename(out(name)));
}
const theme = preset => setup(p => {
  CONFIG.theme.preset = p; CONFIG.theme.colors = { ...THEME_PRESETS[p].colors }; delete CONFIG.theme.uiMode; applyConfig(CONFIG);
}, preset);

await setup(([l, jam, tag, games, results, ver]) => {
  CONFIG.jam.name = jam; CONFIG.jam.tagline = tag; CONFIG.jam.language = l;
  CONFIG.itch.jamUrl = 'https://itch.io/jam/kuzey-jam-2026';
  CONFIG.paths.gamesDir = 'D:\\KuzeyJam2026\\Oyunlar';
  // demo oyunları + deterministik sonuçlar
  Bridge.scanGames = () => Promise.resolve(JSON.parse(JSON.stringify(games)));
  Bridge.getGamesDirInfo = () => Promise.resolve({ path: CONFIG.paths.gamesDir, exists: true, foreign: 1, games: games.length - 1 });
  Bridge.getResults = () => Promise.resolve({ scale: 10, games: JSON.parse(JSON.stringify(results)), running: true,
    participants: { jury: 5, audience: 61, team: 14 },
    current_game: { id: 'g3', name: 'Paper Moon Express' }, categories: CONFIG.voting.categories });
  Bridge.getAppInfo = () => Promise.resolve({ version: ver, frozen: true, repo: 'tarikyzco/JamDeck' });
  window.APP_INFO = { version: ver, frozen: true };
  const sv = document.getElementById('sideVersion'); if (sv) sv.textContent = 'JAMDECK v' + ver;
  // ek puan örneği (Oylama ekranındaki "Ek puan" tablosu)
  Bridge.__bonus = { g3: { points: 5, note: l === 'tr' ? 'Erişilebilirlik ödülü' : 'Accessibility award', name: 'Paper Moon Express' } };
  gamesLoaded = false; _scannedDir = null;
  setLanguage(l);
  // açılışta çizilmiş alanlar (Kurulum / İndir) demo değerleriyle
  const set = (sel, v) => { const e = document.querySelector(sel); if (e) e.value = v; };
  set('#suName', jam); set('#suTag', tag); set('#dlUrl', CONFIG.itch.jamUrl);
  const sd = document.getElementById('suDir'); if (sd) sd.textContent = CONFIG.paths.gamesDir;
  onGamesDirChanged();
}, [lang, JAM, TAGLINE, [...GAMES_DEMO, FOREIGN_DEMO], RESULTS, VERSION]);
await page.evaluate(() => ensureGamesLoaded());

// Sunum ekranları için oylama sunucusu çalışıyor görünsün (şeritteki J/S/E çetelesi, ara karttaki QR)
const PUBLIC = 'https://demo-jam.tailnet-xyz.ts.net';
await setup(pub => { Bridge.__voting = { running: true, publicUrl: pub, port: 8770,
  group_tokens: { jury: 'J7kQ2a', audience: 'A3mZ9x', team: 'T5pW1c' } }; }, PUBLIC);

// 1) Sunum (koyu, Synthwave) — 03 sahnede, süre kapısı bekliyor ("Süreyi başlat");
//    01–02 sunuldu, 04 ertelendi, 11 yalnız Mac (elle sunum)
await theme('synthwave');
await setup(() => navigate('launcher'));
await setup(() => {
  LL.presented = new Set(['g1', 'g2']); LL.deferred = new Set(['g4']);
  selectedGameId = 'g3'; LL.liveId = 'g3'; LL.liveManual = false; LL.timer = { state: 'waiting', remaining: 300 };
  renderGameRows(''); renderHero();
});
await page.waitForTimeout(4500);   // oy çetelesi (4 sn'lik poll) dolsun
await shot('sunum');

// 2) Sunum sırasını düzenleme (koyu, Synthwave)
await setup(() => llSetEditing(true));
await shot('sira-duzenle');
await setup(() => llSetEditing(false));

// 3) Ara kart — iki sunum arasında "Sahneye yansıt" (koyu, Synthwave): sıradaki 05
await setup(() => {
  LL.presented.add('g3'); LL.liveId = null; LL.timer = null; selectedGameId = 'g5';
  renderGameRows(''); llSetStaged(true);
});
await page.waitForTimeout(1200);
await shot('ara-kart');
// 3b) Sahne — 05 başlatıldı, süre kapısı bekliyor ("Süreyi başlat"); projektör dizüstünü aynalar
await setup(() => {
  LL.liveId = 'g5'; LL.presented.add('g5'); LL.timer = { state: 'waiting', remaining: 300 }; renderHero();
});
await page.waitForTimeout(800);
await shot('sunum-sahne');
await setup(() => { LL.liveId = null; LL.timer = null; LL.presented.delete('g5'); llSetStaged(false); });

// 4) Kurulum / temalar (açık, Daylight)
await theme('daylight');
await setup(() => navigate('setup'));
await page.waitForTimeout(600);
await shot('kurulum-temalar');

// 5) İndir (koyu, Forest) — klasör yolu, yabancı klasör bilgisi, platform etiketleri
await theme('forest');
await setup(() => navigate('download'));
await page.waitForTimeout(600);
await shot('indir');

// 6) Oylama — sunucu çalışıyor, public linkler + katılım (koyu, Ember)
await theme('ember');
await setup(() => { Bridge.__voting = { running: false }; navigate('voting'); });
await page.click('#voteToggle');
await page.waitForTimeout(2500);
await shot('oylama');
// 6b) Telefondan yönetim kartı — tarayıcıda pywebview yok; testlerin kullandığı window.__jdAdminApi
//     ile uydurma durum verilir (bekleyen bir istek + bağlı bir cihaz). Yalnız kart kırpılır.
await setup(pub => {
  const info = { enabled: true, running: true, url: pub + '/admin/demo-token', devices: 1,
    requests: [{ id: 'r1', code: '4821', ua: 'iPhone · Safari', age: 12, approved: false }],
    deviceList: [{ id: 'd1', ua: 'Android · Chrome', age: 340 }] };
  const same = () => Promise.resolve(JSON.parse(JSON.stringify(info)));
  window.__jdAdminApi = { adminInfo: same, adminSetEnabled: same, adminRegenerate: same, adminApprove: same,
    adminReject: same, adminRejectAll: same, adminKick: same, adminReport: () => Promise.resolve(true),
    adminAck: () => Promise.resolve(true) };
  return admRefresh().then(() => admRender());
}, PUBLIC);
{
  const card = await page.$('#admCard');
  await card.scrollIntoViewIfNeeded(); await clean();
  await card.screenshot({ path: out('telefon-yonetim') });
  console.log('✓', path.basename(out('telefon-yonetim')));
  await setup(() => { delete window.__jdAdminApi; admRender(); window.scrollTo(0, 0); });
}
if (extraDir) {   // QR sahnesi (rehber)
  await setup(() => navigate('qr'));
  await page.waitForTimeout(800);
  await shotExtra('qr');
}

// 7) Sayaç kurulumu (açık, Mint) — varsayılan stil "Numaratör" (kimlik: pusula)
await theme('mint');
await setup(() => {
  const d = new Date(); d.setDate(d.getDate() + 2); d.setHours(19, 0, 0, 0);   // iki gün sonra 19:00
  const p = n => String(n).padStart(2, '0');
  CONFIG.countdown.startAt = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  CONFIG.countdown.style = 'pusula';
  navigate('countdown');
});
await shot('sayac-kurulum');

// 8) Sonuçlar — "Tümünü göster" → Tümü (açık, Paper); yalnız sıralama, puan yok
await theme('paper');
await setup(async () => { LAST_RESULTS = await Bridge.getResults(); navigate('results'); });
await page.waitForTimeout(800);
if (extraDir) {   // sonuç kapısı: Tören modu seçili, derece seçenekleri açık (rehber)
  await page.click('#rgCer');
  await page.waitForTimeout(400);
  await shotExtra('sonuc-kapi');
}
await page.click('#rgAll');
await page.waitForTimeout(500);
await page.click('#resultSeg button[data-variant="all"]');
await page.waitForTimeout(900);
await shot('sonuclar');

// 9) Ödül töreni — 1. açılışı (koyu, Sunset)
await theme('sunset');
await setup(() => { CEREMONY.depth = 5; navigate('ceremony'); });
for (let k = 0; k < 5; k++) { await page.evaluate(() => { CEREMONY.lock = false; cerNext(); }); await page.waitForTimeout(500); }
await page.waitForTimeout(1500);
await shot('odul-toreni');

// 10) Sayaç sahnesi — Numaratör stili (koyu, Midnight)
await theme('midnight');
await setup(() => { CONFIG.countdown.style = 'pusula'; navigate('countdownstage'); });
await page.waitForTimeout(1500);
const fit = await page.evaluate(() => { const d = document.getElementById('cdDigits'); if (!d || !d.lastElementChild) return null;
  return { right: Math.round(d.lastElementChild.getBoundingClientRect().right), w: innerWidth }; });
if (fit && fit.right > fit.w) console.warn('UYARI: sayaç taşıyor', fit);
await shot('sayac-sahne');
if (extraDir) {   // teslim kılavuzu ekranı (rehber; açık, Daylight)
  await theme('daylight');
  await setup(() => navigate('guide'));
  await page.waitForTimeout(800);
  await shotExtra('kilavuz');
}
await browser.close();

// ---------------------------------------------------------------- telefon (gerçek sunucu)
const tmpData = fs.mkdtempSync(path.join(os.tmpdir(), 'jd_shot_'));
const driver = `
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
import api
lang, jam = sys.argv[2], sys.argv[3]
games = json.loads(sys.argv[4])
cfg = json.loads(json.dumps(api.DEFAULT_CONFIG["voting"]))
api.localize_vote_defaults(cfg, lang)
cfg["rateLimit"] = {"enabled": False}
cfg["groups"]["team"]["codeCount"] = 18
brand = {"jamName": jam, "language": lang,
         "colors": {"accent": "#ff2bd6", "accent2": "#00f0ff"}}
vs = VotingServer()
r = vs.start(port=8975, config=cfg, brand=brand)
vs.set_numbers({g["id"]: i + 1 for i, g in enumerate(games)}, {g["id"]: g["team"] for g in games})
for g in games: vs.set_current(g)   # telefon en son sahneye çıkan oyunu gösterir
# kod panosu: birkaç kod kullanılmış görünsün
for i, c in enumerate(list(vs.access["codes"].get("team", []))[:18]):
    if i in (0, 2, 3, 7, 8, 11, 14): vs.claim_access("team", "demo%d" % i, code=c["code"])
print(json.dumps({"port": r["port"], "tok": r["group_tokens"]["audience"], "team": r["board_tokens"]["team"]}), flush=True)
sys.stdin.readline(); vs.stop()
`;
const dfile = path.join(tmpData, 'jd_shot_driver.py'); fs.writeFileSync(dfile, driver);
const phoneGames = GAMES_DEMO.slice(0, 6).map(g => ({ id: g.id, name: g.game, team: g.team }));
const py = spawn('python', ['-I', dfile, repo, lang, JAM, JSON.stringify(phoneGames)],
  { stdio: ['pipe', 'pipe', 'inherit'], env: { ...process.env, LOCALAPPDATA: tmpData, APPDATA: tmpData } });
const info = await new Promise((res, rej) => {
  py.stdout.once('data', d => res(JSON.parse(String(d))));
  py.once('exit', c => rej(new Error('oylama sunucusu başlamadı: ' + c)));
});
const b2 = await chromium.launch();
async function phone(mode) {
  const ctx = await b2.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await ctx.addInitScript(([l, m]) => { localStorage.setItem('jamdeck_voter_lang', l); localStorage.setItem('jamdeck_voter_mode', m); }, [lang, mode]);
  return [ctx, await ctx.newPage()];
}
// oy sayfası (koyu): iki kategori puanlandı, üçüncüde seçim yapıldı
{
  const [ctx, ph] = await phone('dark');
  await ph.goto(`http://127.0.0.1:${info.port}/v/${info.tok}`);
  await ph.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  for (const v of [8, 9, 7]) {
    await ph.click(`.cat-block.cur .rating button[data-score="${v}"]`);
    await ph.waitForTimeout(250);
    if (v !== 7) { await ph.click('#nextCatBtn'); await ph.waitForTimeout(450); }
  }
  await ph.evaluate(() => window.scrollTo(0, 0));
  await ph.waitForTimeout(500);
  await ph.screenshot({ path: out('telefon-oylama') });
  console.log('✓', path.basename(out('telefon-oylama')));
  await ctx.close();
}
// "Senin pusulan" makbuzu (koyu): altı kategori puanlanıp gönderildi
{
  const [ctx, ph] = await phone('dark');
  await ph.goto(`http://127.0.0.1:${info.port}/v/${info.tok}`);
  await ph.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  const scores = [8, 9, 7, 8, 10, 6];
  for (let k = 0; k < scores.length; k++) {
    await ph.click(`.cat-block.cur .rating button[data-score="${scores[k]}"]`);
    await ph.waitForTimeout(250);
    if (k < scores.length - 1) { await ph.click('#nextCatBtn'); await ph.waitForTimeout(450); }
  }
  await ph.click('#submitBtn');
  await ph.waitForSelector('#receipt', { state: 'visible', timeout: 10000 });
  await ph.waitForTimeout(1200);
  await ph.evaluate(() => window.scrollTo(0, 0));
  await ph.waitForTimeout(400);
  await ph.screenshot({ path: out('telefon-makbuz') });
  console.log('✓', path.basename(out('telefon-makbuz')));
  await ctx.close();
}
// kod panosu (açık)
{
  const [ctx, ph] = await phone('light');
  await ph.goto(`http://127.0.0.1:${info.port}/k/${info.team}`);
  await ph.waitForSelector('.code', { timeout: 15000 });
  await ph.waitForTimeout(600);
  await ph.screenshot({ path: out('kod-panosu') });
  console.log('✓', path.basename(out('kod-panosu')));
  await ctx.close();
}
await b2.close();
py.stdin.write('\n');
await new Promise(r => py.once('exit', r));
fs.rmSync(tmpData, { recursive: true, force: true });
