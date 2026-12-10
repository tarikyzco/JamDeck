// ORGANİZATÖR GİBİ BÜTÜN ETKİNLİK — gerçek arka uç (JamDeckAPI + VotingServer, Python sürücüsü) ↔ gerçek
// arayüz (frontend/index.html, window.pywebview.api vekili ile GERÇEK köprü yolu) ↔ telefonlar (HTTP).
// Gerçek oyun/overlay/kiosk/pencere AÇILMAZ: launchGame → launchManual (aynı zamanlayıcı olayları, süreç yok);
// ağ, tailscale, güncelleme, gezgin/tarayıcı açan çağrılar sürücüde engellenir. LOCALAPPDATA ve oyun klasörü
// geçici klasördedir; sürücü başlamadan önce ikisini de doğrular.
// Senaryo: tuhaf adlı sentetik oyunlar (aynı ad, 120 karakter, emoji/RTL/Japonca, kapaksız, takımsız) →
// Sunum (sıra no, atla/ertele, sunum + "Süreyi başlat" + süre bitti) → oylama (jüri kodlu, ekip isimli,
// seyirci açık; farklı ağırlıklar) → 30+ telefon eşzamanlı → sonuçlandır → geç oy reddi → yeniden aç → oy →
// sonuçlandır → Sonuçlar (bağımsız hesapla karşılaştır) → Excel → UYGULAMA KAPAT/AÇ (aynı veri klasörü):
// oylar, sonuçlandırma, sunulan oyunlar ve telefon oy listesi geri gelir.
// Çalıştır: node tests/event_e2e_test.mjs
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
let P = 0, F = 0;
const chk = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x !== '' ? ' — ' + x : ''}`); };

// ------------------------------------------------------------------ sentetik jam klasörü
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'jd_event_e2e_'));
const lad = path.join(root, 'lad');
const gamesDir = path.join(root, 'games');
fs.mkdirSync(lad); fs.mkdirSync(gamesDir);
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
const LONG = 'Çok Uzun Adlı Oyun ' + 'ğüşiöç'.repeat(17);   // 120+ karakter
const SPEC = [
  ['aynı-1', 'Aynı Ad', 'Takım A', true],
  ['aynı-2', 'Aynı Ad', 'Takım B', true],
  ['uzun', LONG.slice(0, 120), 'Uzun Takım', true],
  ['emoji', '🎮 Pixel Rüya ✨', 'Emoji Ekibi', false],
  ['rtl', 'لعبة الظل', 'فريق القمر', true],
  ['ja', '影の物語', 'チーム月', true],
  ['takimsiz', 'Takımsız Oyun', '', false],
  ['normal', 'Normal Oyun', 'Normal Takım', true],
];
for (const [dir, title, author, cover] of SPEC) {
  const d = path.join(gamesDir, dir); fs.mkdirSync(d);
  fs.writeFileSync(path.join(d, 'metadata.json'), JSON.stringify({ title, author }));
  fs.writeFileSync(path.join(d, 'Game.exe'), 'MZ');
  if (cover) fs.writeFileSync(path.join(d, 'cover.png'), PNG);
}

const driver = `
import json, os, sys, threading, urllib.request
LAD, GAMES, REPO = sys.argv[1], sys.argv[2], sys.argv[3]
sys.stdin.reconfigure(encoding="utf-8"); sys.stdout.reconfigure(encoding="utf-8")
os.environ["LOCALAPPDATA"] = LAD
sys.path.insert(0, os.path.join(REPO, "backend"))
import api as API
import voting_server as VS
assert str(API.data_dir()).startswith(LAD), API.data_dir()
assert VS.DATA_DIR.startswith(LAD), VS.DATA_DIR
OUT = threading.Lock()
def say(o):
    with OUT:
        sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\\n"); sys.stdout.flush()
class Win:
    def evaluate_js(self, js):
        pre = "window.JamDeck.emit("
        if js.startswith(pre):
            ev, _, payload = js[len(pre):-1].partition(", ")
            try: say({"t": "ev", "ev": json.loads(ev), "p": json.loads(payload) if payload else None})
            except Exception: pass
    def create_file_dialog(self, *a, **k):
        return (os.path.join(LAD, "export.xlsx"),)
    def __getattr__(self, n):
        return lambda *a, **k: None
api = API.JamDeckAPI(); api.set_window(Win())
cfg = api._load_config()
cfg["paths"]["gamesDir"] = GAMES
cfg.setdefault("update", {})["auto"] = False
cfg["voting"]["port"] = int(sys.argv[4])
cfg["launcher"]["kioskLock"] = False
api.saveConfig(cfg)
assert api._load_config()["paths"]["gamesDir"] == GAMES
# gerçek pencere/süreç açan yollar: elle sunum (aynı olaylar, süreç yok)
api.launchGame = lambda gid, idx=0, minutes=5, opts=None: api.launchManual(gid, minutes, dict(opts or {}, manual=True))
BLOCK = {"checkUpdate", "downloadUpdate", "applyUpdate", "pickUpdateZip", "startDownload", "startInternetVoting",
         "getInternetVotingState", "openUrl", "openGamesFolder", "openGamesDir", "openCountdownPage",
         "setFullscreen", "toggleFullscreen", "selectGamesFolder", "pickImage", "pickCustomLauncher", "organizeFiles", "verifyArchives"}
say({"t": "info"})
def handle(m):
    try:
        name = m["m"]
        if name == "_votes":
            res = {"tokens": api._voting_info.get("group_tokens"), "port": api._voting_info.get("port"),
                   "codes": [c["code"] for c in api._voting.get_access_codes().get("jury", {}).get("codes", [])]}
        elif name == "_cfg":
            c = api._load_config(); c["voting"].update(m["a"][0]); api.saveConfig(c); res = {"ok": True}
        elif name in BLOCK:
            res = {"ok": False, "error": "blocked_in_test", "installed": False, "loggedIn": False}
        else:
            res = getattr(api, name)(*m.get("a", []))
    except Exception as e:
        import traceback; res = {"ok": False, "error": repr(e), "tb": traceback.format_exc()[-600:]}
    say({"t": "res", "id": m["id"], "r": res})
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    if line == "quit": break
    threading.Thread(target=handle, args=(json.loads(line),), daemon=True).start()
try: api.shutdown()
except Exception:
    try: api.stopVoting()
    except Exception: pass
say({"t": "bye"})
`;
const dfile = path.join(root, 'driver.py'); fs.writeFileSync(dfile, driver);

function startDriver(port) {
  const py = spawn('python', ['-I', dfile, lad, gamesDir, repo, String(port)], { stdio: ['pipe', 'pipe', 'inherit'] });
  const st = { py, pend: new Map(), seq: 0, buf: '', page: null, events: [] };
  py.stdout.setEncoding('utf8');
  st.ready = new Promise(r => { st._ready = r; });
  st.bye = new Promise(r => { st._bye = r; });
  py.stdout.on('data', d => {
    st.buf += String(d); let i;
    while ((i = st.buf.indexOf('\n')) >= 0) {
      const line = st.buf.slice(0, i).trim(); st.buf = st.buf.slice(i + 1); if (!line) continue;
      let m; try { m = JSON.parse(line); } catch { continue; }
      if (m.t === 'info') st._ready();
      else if (m.t === 'bye') st._bye();
      else if (m.t === 'res') { const f = st.pend.get(m.id); st.pend.delete(m.id); f && f(m.r); }
      else if (m.t === 'ev') { st.events.push(m.ev); if (st.page) st.page.evaluate(([e, p]) => window.JamDeck && window.JamDeck.emit(e, p), [m.ev, m.p]).catch(() => {}); }
    }
  });
  st.call = (m, a = []) => new Promise(r => { const id = ++st.seq; st.pend.set(id, r); py.stdin.write(JSON.stringify({ id, m, a }) + '\n'); });
  st.quit = async () => { py.stdin.write('quit\n'); await Promise.race([st.bye, new Promise(r => setTimeout(r, 8000))]); try { py.kill(); } catch {} };
  return st;
}

async function openDesktop(b, st) {
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', e => errs.push(e.message));
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.exposeFunction('__jdCall', (m, a) => st.call(m, a));
  await page.addInitScript(() => {
    window.pywebview = { api: new Proxy({}, { get: (_, m) => (...a) => window.__jdCall(String(m), a) }) };
  });
  await page.goto(pathToFileURL(path.join(repo, 'frontend', 'index.html')).href);
  await page.waitForFunction(() => document.querySelector('#screen-setup.active'), null, { timeout: 15000 });
  st.page = page;
  return { page, errs, ctx };
}

async function http(base, p, body) {
  const r = await fetch(base + p, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  let j = {}; try { j = await r.json(); } catch {}
  return [r.status, j];
}

// bağımsız referans (kesir yerine float yeter: 1e-6 tolerans)
function reference(cfg, votes) {
  const cats = cfg.categories.filter(c => c.enabled !== false);
  const mult = (cats.find(c => c.multiplier) || {}).id;
  const sumc = cats.filter(c => c.id !== mult);
  const groups = Object.fromEntries(Object.entries(cfg.groups).filter(([, g]) => g.enabled !== false));
  const last = new Map();
  for (const v of votes) last.set(`${v.group}|${v.game_id}|${v.voter}`, v);
  const data = {};
  for (const v of last.values()) for (const [c, s] of Object.entries(v.scores))
    (((data[v.game_id] ??= {})[v.group] ??= {})[c] ??= []).push(s);
  const out = {};
  for (const [gid, by] of Object.entries(data)) {
    const gs = {}, ga = {};
    for (const n of Object.keys(groups)) {
      const avg = {}; for (const [c, l] of Object.entries(by[n] || {})) avg[c] = l.reduce((a, b) => a + b, 0) / l.length;
      ga[n] = avg;
      const den = sumc.filter(c => c.id in avg).reduce((a, c) => a + c.weight, 0);
      if (den) gs[n] = sumc.filter(c => c.id in avg).reduce((a, c) => a + avg[c.id] * c.weight, 0) / den;
    }
    const den = Object.keys(gs).reduce((a, n) => a + groups[n].weight, 0);
    let vote = den ? Object.keys(gs).reduce((a, n) => a + gs[n] * groups[n].weight, 0) / den : 0;
    if (mult) {
      const parts = Object.keys(groups).filter(n => mult in (ga[n] || {})).map(n => [groups[n].weight, ga[n][mult]]);
      const ws = parts.reduce((a, [w]) => a + w, 0);
      if (ws) vote *= parts.reduce((a, [w, x]) => a + w * x, 0) / ws / cfg.scale;
    }
    out[gid] = vote;
  }
  return out;
}

const b = await chromium.launch();
let st = startDriver(18991);
const allErrs = [];
try {
  await st.ready;
  let { page, errs, ctx } = await openDesktop(b, st);
  const wait = ms => page.waitForTimeout(ms);
  chk('gerçek köprü kullanılıyor (pywebview yolu)', await page.evaluate(() => typeof Bridge.getCover === 'function' && !Bridge.__order && !!window.pywebview));

  // ---- Sunum: tuhaf adlar listelenir
  await page.evaluate(() => navigate('launcher'));
  await page.waitForFunction(n => typeof GAMES !== 'undefined' && GAMES.length === n, SPEC.length, { timeout: 15000 }).catch(() => {});
  const games = await page.evaluate(() => GAMES.map(g => ({ id: g.id, game: g.game, team: g.team, runnable: g.runnable, problem: g.problem })));
  chk(`${SPEC.length} sentetik oyun listelenir`, games.length === SPEC.length, JSON.stringify(games.map(g => g.game)));
  chk('aynı adlı iki oyun ayrı kimlikte', games.filter(g => g.game === 'Aynı Ad').length === 2 && new Set(games.map(g => g.id)).size === games.length);
  const lay = await page.evaluate(() => {
    const vw = innerWidth; const bad = [];
    document.querySelectorAll('#screen-launcher *').forEach(el => { const r = el.getBoundingClientRect(); if (r.width && r.right > vw + 1 && !el.closest('[class*="scroll"]')) bad.push(el.className || el.tagName); });
    return { hs: document.documentElement.scrollWidth > vw + 1, bad: [...new Set(bad)].slice(0, 5) };
  });
  chk('uzun/emoji/RTL adlarla Sunum ekranı taşmaz', !lay.hs && lay.bad.length === 0, JSON.stringify(lay));

  // ---- Oylama ayarı: jüri kodlu (60), ekip isim listesi (15), seyirci açık (25); Tema son çarpan
  const NAMES = ['Ali', 'Ayşe', 'İlker', 'Zeynep', 'Mert', 'Can', 'Ece', 'Deniz'];
  await st.call('_cfg', [{
    scale: 10, rateLimit: { enabled: true, windowSec: 10, max: 8 },
    categories: [
      { id: 'overall', label: 'Genel', weight: 30, enabled: true },
      { id: 'fun', label: 'Eğlence', weight: 25, enabled: true },
      { id: 'theme', label: 'Tema', weight: 15, enabled: true, multiplier: true },
      { id: 'art', label: 'Sanat', weight: 10, enabled: true }],
    groups: {
      jury: { enabled: true, weight: 60, label: 'Jüri', access: 'codes', codeCount: 6 },
      team: { enabled: true, weight: 15, label: 'Ekip', access: 'names', names: NAMES },
      audience: { enabled: true, weight: 25, label: 'Seyirci', access: 'open', limit: 0 } },
  }]);
  // arayüz yapılandırmayı yeniden okusun (Kurulum'dan değişmiş gibi)
  await page.evaluate(async () => { CONFIG = await Bridge.getConfig(); });
  const sv = await st.call('startVoting');
  chk('oylama sunucusu başlar', sv.ok, sv.error || sv.port);
  const vcfg = (await st.call('getConfig')).voting;

  // ---- Sunum akışı: her oyunu sırayla sun (elle mod — süreç yok), süreyi başlat, kısa süre dolsun
  await page.evaluate(() => { CONFIG.launcher = CONFIG.launcher || {}; });
  const order = await page.evaluate(() => GAMES.map(g => g.id));
  const presented = [];
  for (const gid of order.slice(0, 6)) {
    // arayüzden sun (Sunum ekranındaki "Sunumu başlat" ile aynı yol: startGame → Bridge.launchGame)
    await page.evaluate(id => startGame(GAMES.find(g => g.id === id), {}), gid);
    await page.waitForFunction(id => LL.liveId === id, gid, { timeout: 5000 }).catch(() => {});
    await new Promise(r => setTimeout(r, 150));
    const r = await st.call('startTimer', []);
    presented.push(gid);
    if (!r.ok) chk('sunum başlar ' + gid, false, JSON.stringify(r));
  }
  // süre dolması: son oyun 1.2 sn'lik süreyle yeniden (arayüz alt sınırı 30 sn)
  await st.call('launchManual', [presented[presented.length - 1], 0.02, {}]);
  await st.call('startTimer', []);
  await new Promise(r => setTimeout(r, 2500));   // son oyunun 1.2 sn'lik süresi dolsun
  chk('süre bitti olayı gelir', st.events.includes('timer:timesup') || st.events.includes('game:closed'), [...new Set(st.events)].join(','));

  // ---- 34 telefon eşzamanlı
  const info = await st.call('_votes');
  const base = `http://127.0.0.1:${info.port}`;
  const tok = info.tokens;
  const sent = []; const errsV = [];
  async function phone(i, group, gate) {
    const voter = `e2e_${group}_${i}_abcdef`;
    let [s, cur] = await http(base, `/api/current?t=${tok[group]}&voter=${voter}`);
    if (s !== 200) { errsV.push(['current', s]); return; }
    if (gate) { const [, r] = await http(base, '/api/access', { t: tok[group], voter, ...gate }); if (!r.ok) { errsV.push(['access', group, i, r.error]); return; } }
    const list = (cur.games || []).map(g => g.id);
    for (let k = 0; k < Math.min(list.length, 3 + (i % 3)); k++) {
      const gid = list[(i + k) % list.length];
      const scores = { overall: 1 + (i * 7 + k) % 10, fun: 1 + (i * 3 + k * 5) % 10, theme: 1 + (i + k * 2) % 10, art: 1 + (i * 5 + k) % 10 };
      if ((i + k) % 5 === 0) delete scores.art;
      const [vs2, r] = await http(base, '/api/vote', { t: tok[group], game_id: gid, voter, scores });
      if (r.ok) sent.push({ group, game_id: gid, voter, scores }); else errsV.push(['vote', vs2, r.error]);
    }
    // bağlantı koptu, telefon aynı oyu yeniden gönderir (aynı içerik) → tek oy
    const g0 = list[i % list.length];
    const again = sent.filter(v => v.voter === voter && v.game_id === g0).pop();
    if (again) { const [, r] = await http(base, '/api/vote', { t: tok[group], game_id: g0, voter, scores: again.scores }); if (r.ok) sent.push({ ...again }); }
  }
  const jobs = [];
  for (let i = 0; i < 6; i++) jobs.push(phone(i, 'jury', { code: info.codes[i] }));
  for (let i = 0; i < NAMES.length; i++) jobs.push(phone(i, 'team', { name: NAMES[i].toLowerCase() }));
  for (let i = 0; i < 20; i++) jobs.push(phone(i, 'audience', null));
  await Promise.all(jobs);
  chk('34 telefon: erişim + oylar hatasız', errsV.length === 0, JSON.stringify(errsV.slice(0, 4)));

  // ---- sonuçlandır → geç oy → yeniden aç → oy → sonuçlandır
  await page.evaluate(() => navigate('voting'));
  await wait(400);
  const fin = await st.call('finalizeVoting');
  const [ls, lr] = await http(base, '/api/vote', { t: tok.audience, game_id: presented[0], voter: 'e2e_late_abcdef', scores: { overall: 10 } });
  chk('sonuçlandırma sonrası gelen oy reddedilir', fin.ok && ls === 409 && lr.error === 'closed', `${ls} ${lr.error}`);
  await st.call('reopenVoting');
  const late = { group: 'audience', game_id: presented[1] || presented[0], voter: 'e2e_late_abcdef', scores: { overall: 9, fun: 9, theme: 9, art: 9 } };
  const [, lr2] = await http(base, '/api/vote', { t: tok.audience, ...late });
  if (lr2.ok) sent.push(late);
  chk('yeniden açınca oy kabul edilir', !!lr2.ok, JSON.stringify(lr2));
  await st.call('finalizeVoting');

  // ---- sonuçlar: bağımsız hesap
  const res = await st.call('getResults');
  const ref = reference(vcfg, sent);
  const diff = (res.games || []).filter(g => Math.abs(g.vote_weighted - (ref[g.id] || 0)) > 1e-6).map(g => [g.id, g.vote_weighted, ref[g.id]]);
  chk('sonuçlar bağımsız hesapla aynı', diff.length === 0 && (res.games || []).length === Object.keys(ref).length, JSON.stringify(diff.slice(0, 3)));
  const phonesSeen = new Set(sent.map(v => v.voter)).size;
  chk('katılım = tekil telefon', res.participants_total === phonesSeen, `${res.participants_total} / ${phonesSeen}`);

  // ---- Sonuçlar ekranı + tören (gerçek sonuçlarla)
  await page.evaluate(() => navigate('results'));
  await wait(800);
  await page.click('#rgAll').catch(() => {});
  await wait(500);
  const rs = await page.evaluate(() => ({ rows: document.querySelectorAll('#screen-results [data-game], #screen-results .res-row, #screen-results tr').length, txt: document.querySelector('#screen-results').innerText }));
  chk('Sonuçlar ekranı oyunları gösterir', /Aynı Ad|Normal Oyun|影の物語|لعبة/.test(rs.txt), rs.txt.slice(0, 300).replace(/\s+/g, ' '));
  // Excel
  const ex = await st.call('exportResults', []);
  const xlsx = path.join(lad, 'export.xlsx');
  chk('Excel dışa aktarılır', (ex.ok !== false) && fs.existsSync(xlsx), JSON.stringify(ex).slice(0, 200));

  // ---- oy aldıktan sonra bir oyunun klasörü kaldırıldı (takım çekildi) → yeniden tara
  const gone = presented[0];
  fs.renameSync(path.join(gamesDir, gone.split('/').pop()), path.join(root, 'removed'));
  await page.evaluate(() => navigate('launcher'));
  await page.evaluate(async () => { await llRescan(); });
  await page.waitForFunction(n => GAMES.length === n, SPEC.length - 1, { timeout: 10000 }).catch(() => {});
  await page.evaluate(() => { LAST_RESULTS = null; navigate('results'); });
  await wait(800); await page.click('#rgAll').catch(() => {}); await wait(300);
  await page.evaluate(() => { const s = [...document.querySelectorAll('#resultSeg button')].pop(); s && s.click(); });
  await wait(300);
  const goneName = SPEC.find(x => x[0] === gone.split('/').pop())[1];
  chk('kaldırılan oyun sonuçlarda adıyla kalır (oylar kaybolmaz)', (await page.evaluate(() => document.querySelector('#screen-results').innerText)).includes(goneName.slice(0, 20)), goneName.slice(0, 20));
  await page.evaluate(() => navigate('ceremony')); await wait(500);
  for (let k = 0; k < 8; k++) { await page.keyboard.press('Space'); await wait(120); }
  await page.keyboard.press('Escape'); await wait(300);
  const ex2 = await st.call('exportResults', []);
  chk('kaldırılan oyunla tören + Excel hatasız', ex2.ok !== false && (await page.evaluate(() => currentScreen)) === 'results', JSON.stringify(ex2).slice(0, 120));

  // ---- oy geldikten sonra ağırlık değişti (seyirci 25 → 40, jüri 60 → 45): sonuç yeni ağırlıkla
  const vcfg2 = JSON.parse(JSON.stringify(vcfg)); vcfg2.groups.audience.weight = 40; vcfg2.groups.jury.weight = 45;
  await st.call('_cfg', [{ groups: vcfg2.groups }]);
  await st.call('setVotingConfig', [vcfg2]);
  const resW = await st.call('getResults');
  const refW = reference(vcfg2, sent);
  const dW = (resW.games || []).filter(g => Math.abs(g.vote_weighted - (refW[g.id] || 0)) > 1e-6).map(g => [g.id, g.vote_weighted, refW[g.id]]);
  chk('ağırlık değişince sonuçlar yeni ağırlıkla (bağımsız hesap)', dW.length === 0, JSON.stringify(dW.slice(0, 2)));

  // ---- UYGULAMA KAPANIR / AÇILIR (oylama evresinde)
  const before = (await st.call('getResults')).games.map(g => [g.id, g.weighted]);
  allErrs.push(...errs);
  await ctx.close();
  await st.quit();
  st = startDriver(18991);
  await st.ready;
  ({ page, errs, ctx } = await openDesktop(b, st));
  const vs3 = await st.call('getVotingStatus');
  chk('yeniden açılış: sonuçlandırma kalıcı', vs3.closed === true, JSON.stringify(vs3));
  const sv2 = await st.call('startVoting');
  const after = (await st.call('getResults')).games.map(g => [g.id, g.weighted]);
  chk('yeniden açılış: oylar ve sıralama aynı', JSON.stringify(after) === JSON.stringify(before));
  const info2 = await st.call('_votes');
  const [, cur2] = await http(`http://127.0.0.1:${info2.port}`, `/api/current?t=${info2.tokens.audience}&voter=e2e_after_abcdef`);
  const listed = (cur2.games || []).map(g => g.id);
  const voted = [...new Set(sent.map(v => v.game_id))];
  chk('yeniden açılış: oy almış (sunulmuş) oyunlar telefon listesinde', voted.every(g => listed.includes(g)), `${listed.length} listed / ${voted.length} voted`);
  await page.evaluate(() => navigate('launcher'));
  await page.waitForFunction(n => typeof GAMES !== 'undefined' && GAMES.length === n, SPEC.length - 1, { timeout: 15000 }).catch(() => {});
  await wait(300);
  const pres2 = await page.evaluate(() => [...LL.presented]);
  chk('yeniden açılış: Sunum ilerlemesi (sunulanlar) geri gelir', presented.filter(g => g !== gone).every(g => pres2.includes(g)), `${pres2.length}/${presented.length - 1}`);
  await st.call('stopVoting');
  allErrs.push(...errs);
  await ctx.close();
} catch (e) {
  chk('beklenmeyen hata', false, e.stack || e.message);
} finally {
  await st.quit().catch(() => {});
  await b.close();
}
const real = allErrs.filter(e => !/blocked_in_test|favicon|ERR_FILE_NOT_FOUND/.test(e));
chk('arayüzde konsol/sayfa hatası yok', real.length === 0, real.slice(0, 3).join(' | '));
console.log(`\n${P}/${P + F} passed`);
try { fs.rmSync(root, { recursive: true, force: true }); } catch {}
process.exit(F ? 1 : 0);
