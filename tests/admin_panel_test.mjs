// Telefondan yönetim paneli — uçtan uca: gerçek JamDeckAPI + VotingServer (Python sürücüsü, geçici
// LOCALAPPDATA, 127.0.0.1) ↔ telefon sayfası (Playwright mobil) ↔ masaüstü arayüzü (frontend/index.html,
// mock köprü). Masaüstüne giden "admin:*" olayları sürücünün stdout'undan masaüstü sayfasına
// window.JamDeck.emit ile aktarılır; masaüstünün adminReport/adminAck çağrıları sürücüye geri gider.
// Akış (390×844 ve 360×640): eşleştirme (kod telefonda, onay masaüstü kartında; ret + yeniden dene);
// başlat → (oyun açılıyor) → süreyi başlat → bitir → sıradaki; atla; sırala (oklar + sürükle);
// oylamayı kapat (onaylı); tören başlat/ilerlet; sayaç başlat/durdur; QR sahneye.
// Ekran görüntüleri: tasarim/yeniden/pusula/uygulama-shots/v3-admin-*.png, v4-admin-eslestirme-*.png
// Çalıştır: node tests/admin_panel_test.mjs
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
const shots = path.join(repo, 'tasarim', 'yeniden', 'pusula', 'uygulama-shots');
fs.mkdirSync(shots, { recursive: true });

const R = []; const chk = (n, ok, x = '') => { R.push(!!ok); console.log((ok ? 'PASS  ' : 'FAIL  ') + n + (x !== '' ? ' — ' + x : '')); };

const driver = `
import json, os, sys, tempfile, threading, urllib.request
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_admin_e2e_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
import api as API
OUT = threading.Lock()
def say(o):
    with OUT:
        sys.stdout.write(json.dumps(o) + "\\n"); sys.stdout.flush()
class Win:
    def evaluate_js(self, js):
        pre = "window.JamDeck.emit("
        if not js.startswith(pre): return
        body = js[len(pre):-1]
        ev, _, payload = body.partition(", ")
        ev = json.loads(ev)
        if ev.startswith("admin:"): say({"t": "ev", "ev": ev, "p": json.loads(payload)})
api = API.JamDeckAPI(); api.set_window(Win())
api._games = {"g%d" % i: {"id": "g%d" % i} for i in range(24)}
cfg = api._load_config(); cfg["voting"]["port"] = int(sys.argv[2]); cfg["voting"]["rateLimit"] = {"enabled": False}
cfg["language"] = "tr"; api.saveConfig(cfg)
r = api.startVoting(); srv = api._voting
for g in range(1, 6):
    srv.set_current({"id": "g%d" % g, "name": "Game %d" % g})
    for i in range(3):
        rq = urllib.request.Request("http://127.0.0.1:%d/api/vote" % r["port"], method="POST",
            data=json.dumps({"t": r["group_tokens"]["audience"], "game_id": "g%d" % g, "voter": "v%d" % i, "scores": {"overall": 2 + g + i}}).encode(),
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(rq).read()
api.adminSetEnabled(True)
say({"t": "info", "port": r["port"], "token": api._admin_p._token})
def handle(m):
    try:
        if m["m"] == "_status": res = {"closed": srv.closed, "devices": api._admin_p.device_count()}
        elif m["m"] == "_regen": api.adminRegenerate(); res = {"token": api._admin_p._token}
        elif m["m"] == "_cool": api._admin_p._ip_cool.clear(); res = {"ok": True}
        elif m["m"] in ("adminInfo", "adminSetEnabled", "adminRegenerate", "adminApprove", "adminReject",
                        "adminRejectAll", "adminKick", "adminReport", "adminAck"):
            res = getattr(api, m["m"])(*m.get("a", []))
        else: res = {"ok": False}
    except Exception as e:
        res = {"ok": False, "error": repr(e)}
    say({"t": "res", "id": m["id"], "r": res})
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    if line == "quit": break
    threading.Thread(target=handle, args=(json.loads(line),), daemon=True).start()
api.stopVoting()
`;
const dfile = path.join(os.tmpdir(), 'jd_admin_driver.py'); fs.writeFileSync(dfile, driver);
const py = spawn('python', ['-I', dfile, repo, '18973'], { stdio: ['pipe', 'pipe', 'inherit'] });
let desktop = null, infoRes = null; const pend = new Map(); let seq = 0, buf = '';
const infoP = new Promise(r => { infoRes = r; });
py.stdout.on('data', d => {
  buf += String(d); let i;
  while ((i = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1); if (!line) continue;
    const m = JSON.parse(line);
    if (m.t === 'info') infoRes(m);
    else if (m.t === 'res') { const f = pend.get(m.id); pend.delete(m.id); f && f(m.r); }
    else if (m.t === 'ev' && desktop) desktop.evaluate(([e, p]) => window.JamDeck.emit(e, p), [m.ev, m.p]).catch(() => {});
  }
});
const call = (m, a = []) => new Promise(r => { const id = ++seq; pend.set(id, r); py.stdin.write(JSON.stringify({ id, m, a }) + '\n'); });

const info = await infoP;
const base = `http://127.0.0.1:${info.port}`;
const b = await chromium.launch();
const errs = [];
try {
  // ---------------- masaüstü (mock köprü + yönetim köprüsü sürücüye)
  const dctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  desktop = await dctx.newPage();
  desktop.on('pageerror', e => errs.push('desk: ' + e.message));
  await desktop.exposeFunction('__jdCall', (m, a) => call(m, a));
  await desktop.addInitScript(() => {
    window.__jdAdminApi = {
      adminInfo: () => window.__jdCall('adminInfo', []),
      adminSetEnabled: on => window.__jdCall('adminSetEnabled', [on]),
      adminRegenerate: () => window.__jdCall('adminRegenerate', []),
      adminApprove: id => window.__jdCall('adminApprove', [id]),
      adminReject: id => window.__jdCall('adminReject', [id]),
      adminRejectAll: () => window.__jdCall('adminRejectAll', []),
      adminKick: id => window.__jdCall('adminKick', [id]),
      adminReport: s => window.__jdCall('adminReport', [s]),
      adminAck: (id, r) => window.__jdCall('adminAck', [id, r]),
    };
  });
  await desktop.goto(pathToFileURL(path.join(repo, 'frontend', 'index.html')).href);
  await desktop.waitForFunction(() => document.querySelector('#screen-setup.active'));
  await desktop.evaluate(() => navigate('launcher'));
  await desktop.waitForFunction(() => typeof GAMES !== 'undefined' && GAMES.length > 5);
  await desktop.evaluate(() => { selectedGameId = null; renderGameRows(); renderHero(); });
  const D = (fn, arg) => desktop.waitForFunction(fn, arg, { timeout: 8000 }).then(() => true, () => false);

  // masaüstü kartı: QR sır değil → açıkken görünür; PIN / gizli değer yok; sahne (kiosk) ekranında QR yok
  await desktop.evaluate(() => navigate('voting'));
  await desktop.waitForSelector('#admCard #admToggle');
  await desktop.waitForSelector('#admCard #admQr');
  chk('masaüstü kartı: QR görünür, PIN alanı yok', await desktop.evaluate(() => !!document.querySelector('#admQr') && !document.querySelector('#admPin') && !document.querySelector('#admShow')));
  await desktop.evaluate(() => { document.body.classList.add('kiosk-mode'); admRender(); });
  chk('sahne (kiosk) modunda QR yok', await desktop.evaluate(() => !document.querySelector('#admQr')));
  await desktop.evaluate(() => { document.body.classList.remove('kiosk-mode'); admRender(); });

  async function phone(vw, vh, tag) {
    const ctx = await b.newContext({ viewport: { width: vw, height: vh }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(tag + ': ' + e.message));
    // beklenen 401/403/çevrimdışı yanıtların tarayıcı günlüğü hata sayılmaz
    p.on('console', m => { if (m.type() === 'error' && !/^Failed to load resource/.test(m.text())) errs.push(tag + ' console: ' + m.text()); });
    return { ctx, p };
  }
  // masaüstü kartında telefondaki koda ait isteği bul ve düğmesine bas (gerçek arayüz yolu)
  const deskReq = async (code, act) => {
    await desktop.evaluate(() => navigate('voting'));
    await desktop.evaluate(async () => { await admRefresh(); admRender(); });
    const sel = `#admReqs li:has(.adm-code:text-is("${code}")) [data-adm="${act}"]`;
    await desktop.waitForSelector(sel, { timeout: 8000 });
    await desktop.click(sel);
  };
  const phoneCode = async p => { await p.waitForFunction(() => /^\d{4}$/.test(document.querySelector('#pairCode').textContent), null, { timeout: 8000 });
    return p.textContent('#pairCode'); };
  const login = async (p, tok) => {
    await p.goto(`${base}/admin/${tok}`);
    await p.waitForSelector('body[data-scr="gate"]');
    await deskReq(await phoneCode(p), 'approve');
    await p.waitForSelector('body[data-scr="main"]', { timeout: 8000 });
    await desktop.evaluate(() => navigate('launcher'));
  };
  const main = p => p.evaluate(() => MAIN && MAIN.act);
  const idle = p => p.waitForFunction(() => !BUSY, null, { timeout: 10000 });
  const tab = async (p, t) => { await p.click(`#tab-${t}`); await p.waitForFunction(t => TAB === t && document.querySelector('#tp-' + t + '.on'), t); };
  const overflow = p => p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

  // ================= 390×844: tam akış
  {
    const { ctx, p } = await phone(390, 844, 'p390');
    await p.goto(`${base}/admin/${info.token}`);
    await p.waitForSelector('body[data-scr="gate"]');
    const code1 = await phoneCode(p);
    chk('telefon kendi ekranında 4 haneli kod + "onay bekleniyor"', /^\d{4}$/.test(code1) && await p.isVisible('#pairWait'), code1);
    await p.screenshot({ path: path.join(shots, 'v4-admin-eslestirme-telefon-koyu.png') });
    await p.evaluate(() => { document.documentElement.classList.add('light'); syncMode(); });
    await p.screenshot({ path: path.join(shots, 'v4-admin-eslestirme-telefon-acik.png') });
    await p.evaluate(() => { document.documentElement.classList.remove('light'); syncMode(); });
    // masaüstü: bekleyen istek kartta (kod + cihaz özeti), onay/ret düğmeleri
    await desktop.evaluate(() => navigate('voting'));
    await desktop.waitForFunction(c => [...document.querySelectorAll('#admReqs .adm-code')].some(e => e.textContent === c), code1, { timeout: 8000 });
    chk('masaüstü kartında bekleyen istek: telefondaki kod', true);
    for (const m of ['dark', 'light']) {
      await desktop.evaluate(m => document.documentElement.setAttribute('data-mode', m), m);
      await desktop.locator('#admCard').screenshot({ path: path.join(shots, `v4-admin-eslestirme-masaustu-${m === 'dark' ? 'koyu' : 'acik'}.png`) });
    }
    await desktop.evaluate(() => document.documentElement.setAttribute('data-mode', 'dark'));
    // ret → telefonda net mesaj + yeniden dene (bekleme süresi)
    await deskReq(code1, 'reject');
    await p.waitForFunction(() => PAIR.st === 'rejected', null, { timeout: 8000 });
    chk('ret → telefonda "reddedildi" + yeniden dene', (await p.textContent('#pairMsg')).length > 0 && await p.isVisible('#pairRetry'));
    await p.screenshot({ path: path.join(shots, 'v4-admin-eslestirme-red-koyu.png') });
    await p.click('#pairRetry');
    await p.waitForFunction(() => PAIR.st === 'cooldown', null, { timeout: 8000 });
    chk('ret sonrası hemen yeniden dene → bekleme mesajı', /\d/.test(await p.textContent('#pairMsg')));
    await call('_cool');
    await p.click('#pairRetry');
    const code2 = await phoneCode(p);
    await p.waitForFunction(() => PAIR.st === 'pending');
    await deskReq(code2, 'approve');
    await p.waitForSelector('body[data-scr="main"]', { timeout: 8000 });
    await desktop.evaluate(() => navigate('launcher'));
    chk('onay sonrası ana ekran, adres /admin/ (token adres çubuğunda yok)', new URL(p.url()).pathname === '/admin/');
    chk('masaüstü kartında 1 bağlı cihaz', (await call('_status')).devices === 1);
    chk('PIN sonrası ana ekran, adres /admin/ (token adres çubuğunda yok)', new URL(p.url()).pathname === '/admin/');
    await p.waitForFunction(() => ST && ST.desk && ST.desk.games && ST.desk.games.length > 5, null, { timeout: 8000 });
    chk('telefon masaüstü oyun listesini gösterir', await p.evaluate(() => document.querySelectorAll('#orderList li').length) >= 20);
    chk('390: yatay taşma yok', (await overflow(p)) <= 0);

    // seç → başlat → süreyi başlat → bitir → sıradaki
    await p.click('[data-act="present.select"][data-gid="g0"]'); await idle(p);
    chk('seç → masaüstünde seçili', await D(() => selectedGameId === 'g0'));
    await p.waitForFunction(() => MAIN.act === 'present.start');
    await p.click('[data-min="0.5"]');
    await p.click('#mainBtn'); await idle(p);
    chk('başlat → masaüstünde oyun sahnede', await D(() => LL.liveId === 'g0' && window.__llMinutes === 5.5));
    // oyun penceresi gelmeden ("loading"): telefonda "Oyun açılıyor…", süreyi başlat pasif
    await desktop.evaluate(() => { window.__admPrevTimer = LL.timer; LL.timer = { state: 'loading', remaining: 330 }; admPush(true); });
    await p.waitForFunction(() => MAIN.disabled && MAIN.sub === T('game_loading'), null, { timeout: 8000 });
    chk('oyun açılıyor: ana düğme pasif + "Oyun açılıyor…"', await p.evaluate(() => document.querySelector('#mainBtn').disabled
      && document.querySelector('.clock small').textContent === T('game_loading')));
    await p.screenshot({ path: path.join(shots, 'v4-admin-oyun-aciliyor-koyu.png') });
    await desktop.evaluate(() => { LL.timer = window.__admPrevTimer && window.__admPrevTimer.state !== 'loading' ? window.__admPrevTimer : { state: 'waiting', remaining: 330 }; admPush(true); });
    await p.waitForFunction(() => MAIN.act === 'timer.start', null, { timeout: 8000 });
    await p.screenshot({ path: path.join(shots, 'v3-admin-sunum-kapi-koyu.png') });
    await p.click('#mainBtn'); await idle(p);
    chk('süreyi başlat → masaüstünde süre çalışıyor', await D(() => LL.timer && LL.timer.state === 'running'));
    await p.waitForFunction(() => MAIN.act === 'present.finish', null, { timeout: 8000 });
    // yük altında sabit bekleme oynaktı (tek anlık değer 05:2x beklentisi): akışı bekle
    const ss = t => { const m = /^(\d\d):(\d\d)$/.exec(t || ''); return m ? +m[1] * 60 + +m[2] : -1; };
    const c0 = ss(await p.textContent('#liveClock'));
    await p.waitForFunction(c => { const m = /^(\d\d):(\d\d)$/.exec(document.querySelector('#liveClock').textContent); return m && +m[1] * 60 + +m[2] < c; }, c0, { timeout: 8000 }).catch(() => {});
    const clk = await p.textContent('#liveClock');
    chk('telefonda kalan süre akıyor (5,5 dk)', ss(clk) > 240 && ss(clk) <= 330 && ss(clk) < c0, `${c0} → ${clk}`);
    await p.screenshot({ path: path.join(shots, 'v3-admin-sunum-koyu.png') });
    const nxt = await p.evaluate(() => ST.desk.nextId);
    await p.click('#mainBtn'); await idle(p);
    chk('bitir → masaüstünde sunuldu', await D(() => !LL.liveId && LL.presented.has('g0')));
    chk('bitir → masaüstü sıradakini seçti', await D(id => selectedGameId === id, nxt), nxt);
    await p.waitForFunction(id => MAIN.act === 'present.start' && MAIN.args.gameId === id, nxt, { timeout: 8000 });
    chk('telefonda ana düğme: sıradakini başlat', true);
    // tamamlanmış oyunu seçince ana düğme "sıradakine geç" olur
    await p.click('[data-act="present.select"][data-gid="g0"]'); await idle(p);
    await p.waitForFunction(() => MAIN.act === 'present.select', null, { timeout: 8000 });
    await p.click('#mainBtn'); await idle(p);
    chk('sıradakine geç → masaüstünde seçili', await D(id => selectedGameId === id, nxt), nxt);

    // art arda iki farklı komut (< 350 ms; masaüstündeki llAct çift tıklama kilidi admRun'ı etkilememeli)
    const two = await p.evaluate(async () => { const a = await req('/admin/api/cmd', { action: 'present.select', args: { gameId: 'g2' } });
      const b = await req('/admin/api/cmd', { action: 'present.select', args: { gameId: 'g3' } }); return [a.ok, b.ok]; });
    chk('350 ms içinde iki komut: ikisi de uygulanır', two[0] && two[1] && await D(() => selectedGameId === 'g3'), String(two));
    const par = await p.evaluate(async () => { const r = await Promise.all([req('/admin/api/cmd', { action: 'present.select', args: { gameId: 'g4' } }),
      req('/admin/api/cmd', { action: 'present.select', args: { gameId: 'g5' } })]); return r.map(x => x.ok ? 'ok' : x.error); });
    chk('eşzamanlı iki komut: biri uygulanır, diğeri AÇIK hata (sessiz düşme yok)',
      par.filter(x => x === 'ok').length >= 1 && par.every(x => x === 'ok' || x === 'busy'), String(par));
    await p.evaluate(id => req('/admin/api/cmd', { action: 'present.select', args: { gameId: id } }), nxt);
    await D(id => selectedGameId === id, nxt);
    // atla
    await p.waitForFunction(id => ST.desk.selectedId === id, nxt);
    await p.click('[data-act="present.skip"]'); await idle(p);
    chk('atla → masaüstünde ertelendi', await D(id => LL.deferred.has(id), nxt));

    // sırala: oklar
    const before = await desktop.evaluate(() => GAMES.map(g => g.id));
    await p.click('#ordEdit');
    await p.click('#orderList li:nth-child(1) [data-mv="1"]');
    await p.screenshot({ path: path.join(shots, 'v3-admin-sira-duzenle-koyu.png') });
    // sürükle: 4. satırı tutamaçtan iki satır yukarı
    const g4 = await p.evaluate(() => EDIT[3]);
    const grip = await p.locator('#orderList li:nth-child(4) .grip').boundingBox();
    const rowH = (await p.locator('#orderList li:nth-child(4)').boundingBox()).height;
    await p.mouse.move(grip.x + grip.width / 2, grip.y + grip.height / 2); await p.mouse.down();
    for (let k = 1; k <= 8; k++) await p.mouse.move(grip.x + grip.width / 2, grip.y + grip.height / 2 - k * rowH * 2 / 8);
    await p.mouse.up();
    chk('sürükle → yerel sıra değişti', await p.evaluate(g => EDIT.indexOf(g) === 1, g4), await p.evaluate(() => EDIT.slice(0, 4).join(',')));
    const want = await p.evaluate(() => EDIT.slice());
    await p.click('[data-act="present.order"]'); await idle(p);
    chk('sırayı kaydet → masaüstü sırası aynı', await D(w => GAMES.map(g => g.id).join() === w.join(), want),
      before.slice(0, 4).join(',') + ' → ' + want.slice(0, 4).join(','));

    // sahne: QR → masa
    await p.click('[data-act="stage.show"][data-view="qr"]'); await idle(p);
    chk('QR sahneye → masaüstü qr ekranı', await D(() => currentScreen === 'qr'));
    await p.click('[data-act="stage.show"][data-view="off"]'); await idle(p);
    chk('masaya dön → masaüstü oylama ekranı', await D(() => currentScreen === 'voting'));
    // QR sahnesinde grup seçimi (jüri dışındaki grubun kodu da yansıtılabilmeli)
    await desktop.evaluate(async () => { _voteState = { running: true, group_tokens: { jury: 'tj', audience: 'ta', team: 'tt' }, urls: {} }; await admPush(true); });
    const qg = await desktop.evaluate(() => admQrGroups().map(x => x.k));
    await p.evaluate(() => document.querySelector('[role="tab"][data-tab="vote"]')?.click()); await idle(p);
    await p.waitForSelector('#tp-vote [data-act="stage.show"][data-group]', { timeout: 8000 }).catch(() => {});
    const gb = await p.evaluate(() => [...document.querySelectorAll('[data-act="stage.show"][data-group]')].map(b => b.getAttribute('data-group')));
    chk('telefonda QR grubu düğmeleri masaüstü gruplarıyla aynı', qg.length > 1 && gb.join() === qg.join(), JSON.stringify({ qg, gb }));
    const pick = qg[qg.length - 1];
    await p.click(`[data-act="stage.show"][data-group="${pick}"]`); await idle(p);
    chk('grup seç → masaüstü QR ekranı o grupta', await D(k => currentScreen === 'qr' && QR_GROUP === k, pick), await desktop.evaluate(() => currentScreen + " " + QR_GROUP));
    chk('telefonda seçili grup işaretli', await p.evaluate(k => document.querySelector(`[data-group="${k}"]`)?.getAttribute('aria-pressed') === 'true', pick));
    await p.click(`[data-act="stage.show"][data-group="${qg[0]}"]`); await idle(p);
    chk('QR ekranındayken başka gruba geç', await D(k => currentScreen === 'qr' && QR_GROUP === k, qg[0]));
    await p.click('#tp-vote [data-act="stage.show"][data-view="off"]'); await idle(p);
    await p.click('#tab-present'); await idle(p);

    // zorla kapat onayı (oyun başlat, kapat → vazgeç → evet)
    await p.click(`[data-act="present.select"][data-gid="${want[5]}"]`); await idle(p);
    await p.waitForFunction(() => MAIN.act === 'present.start');
    await p.click('#mainBtn'); await idle(p);
    await D(() => !!LL.liveId);
    await p.waitForSelector('[data-act="present.close"]');
    await p.click('[data-act="present.close"]');
    await p.waitForSelector('#sheet:not([hidden])');
    await p.screenshot({ path: path.join(shots, 'v3-admin-onay-koyu.png') });
    await p.click('#shNo');
    await p.waitForTimeout(400);
    chk('onayda vazgeç → oyun açık kalır', await desktop.evaluate(() => !!LL.liveId));
    await p.click('[data-act="present.close"]'); await p.click('#shYes'); await idle(p);
    chk('onayla → oyun kapandı', await D(() => !LL.liveId));

    // oylama: kapat (onaylı)
    await tab(p, 'vote');
    await p.waitForFunction(() => MAIN.act === 'vote.close');
    await p.screenshot({ path: path.join(shots, 'v3-admin-oylama-koyu.png') });
    await p.click('#mainBtn'); await p.click('#shYes'); await idle(p);
    chk('oylamayı kapat → sunucu kapalı', (await call('_status')).closed === true);
    chk('masaüstü karar şeridi kapalı', await D(() => _voteClosed === true));
    await p.waitForFunction(() => MAIN.act === 'vote.open');

    // sonuç: tören
    await tab(p, 'results');
    await p.waitForFunction(() => MAIN.act === 'cer.start');
    await p.screenshot({ path: path.join(shots, 'v3-admin-sonuc-koyu.png') });
    await p.click('[data-depth="3"]');
    await p.click('#mainBtn'); await idle(p);
    chk('töreni başlat → masaüstü tören ekranı, derinlik 3', await D(() => currentScreen === 'ceremony' && CEREMONY.depth === 3));
    await p.waitForFunction(() => MAIN.act === 'cer.next', null, { timeout: 8000 });
    await p.click('#mainBtn'); await idle(p);
    chk('ilerlet → masaüstünde 1 sıra açıklandı', await D(() => CEREMONY.pos === 1));
    await p.waitForFunction(() => ST.desk.cer && ST.desk.cer.pos === 1, null, { timeout: 8000 });
    await p.screenshot({ path: path.join(shots, 'v3-admin-toren-koyu.png') });
    chk('telefon açıklanan sırayı gösterir, açıklanmayanları göstermez',
      await p.evaluate(() => document.querySelectorAll('.reveal').length === 1 && !JSON.stringify(ST).includes('weighted')));
    await p.click('[data-act="cer.exit"]'); await idle(p);
    chk('törenden çık → masaüstü sonuç ekranı', await D(() => currentScreen === 'results'));

    // sayaç
    await tab(p, 'timer');
    await p.waitForFunction(() => MAIN.act === 'cd.start');
    await p.click('#mainBtn'); await idle(p);
    chk('sayacı başlat → masaüstü yapılandırmasında başlangıç', await D(() => !!(CONFIG.countdown && CONFIG.countdown.startAt)));
    await p.waitForFunction(() => MAIN.act === 'cd.stop', null, { timeout: 8000 });
    await p.waitForTimeout(1200);
    await p.screenshot({ path: path.join(shots, 'v3-admin-sayac-koyu.png') });
    await p.click('#mainBtn'); await p.click('#shYes'); await idle(p);
    chk('sayacı durdur (onaylı) → başlangıç silindi', await D(() => !CONFIG.countdown.startAt));

    // çift dokunma: ana düğmeye arka arkaya iki dokunuş tek komut
    await tab(p, 'vote');
    await p.waitForFunction(() => MAIN.act === 'vote.open');
    let cmds = 0; p.on('request', r => { if (r.url().endsWith('/admin/api/cmd')) cmds++; });
    await p.evaluate(() => { const b = document.querySelector('#mainBtn'); b.click(); b.click(); });
    await idle(p); await p.waitForTimeout(300);
    chk('çift dokunma → tek istek', cmds === 1, cmds);

    // bağlantı yok bandı
    await ctx.setOffline(true);
    await p.waitForSelector('body.offline', { timeout: 8000 });
    chk('bağlantı yok bandı görünür', await p.isVisible('#bandOff'));
    await p.screenshot({ path: path.join(shots, 'v3-admin-baglanti-yok-koyu.png') });
    await ctx.setOffline(false);
    await p.waitForFunction(() => !document.body.classList.contains('offline'), null, { timeout: 12000 });
    chk('bağlantı geri gelince bant kalkar', true);

    // açık mod + tüm sekmeler; de + ja
    for (const [mode, lang] of [['koyu', null], ['acik', null], ['koyu', 'de'], ['acik', 'ja']]) {
      await p.evaluate(m => { document.documentElement.classList.toggle('light', m === 'acik'); syncMode(); }, mode);
      if (lang) await p.selectOption('#langSel', lang);
      for (const t of ['present', 'vote', 'results', 'timer']) {
        await tab(p, t); await p.waitForTimeout(150);
        if (!lang && mode === 'koyu') continue;   // koyu tr görüntüleri akış sırasında alındı
        const of = await overflow(p);
        if (of > 0) chk(`taşma yok ${t} ${mode} ${lang || 'tr'}`, false, of);
        await p.screenshot({ path: path.join(shots, `v3-admin-${t}-${mode}${lang ? '-' + lang : ''}.png`) });
      }
    }
    chk('dil değişimi: ja sekme adı', (await p.textContent('#tab-present span')) === '発表');
    // ana düğme sekme çubuğunun üstünde, görünür
    const mb = await p.locator('#mainBtn').boundingBox(), tb = await p.locator('#tabs').boundingBox();
    chk('ana düğme sekmelerin üstünde, ≥52px', mb.y + mb.height <= tb.y + 1 && mb.height >= 52, `${mb.height}`);
    await p.selectOption('#langSel', 'tr');

    // bağlantıyı yenile → telefon oturumu düşer
    await call('_regen');
    await p.waitForSelector('body[data-scr="ended"]', { timeout: 8000 });
    chk('bağlantı yenilenince telefon "oturum kapandı" ekranına düşer', true);
    await p.screenshot({ path: path.join(shots, 'v3-admin-oturum-kapandi.png') });
    await ctx.close();
  }

  // ================= 360×640: küçük ekran akışı
  {
    const st = await call('_regen');
    const { ctx, p } = await phone(360, 640, 'p360');
    await login(p, st.token);
    await p.waitForFunction(() => ST && ST.desk && ST.desk.games && ST.desk.games.length > 5, null, { timeout: 8000 });
    chk('360: yatay taşma yok', (await overflow(p)) <= 0);
    const gid = await desktop.evaluate(() => GAMES.find(g => !LL.presented.has(g.id) && !LL.deferred.has(g.id) && !llIsProblem(g)).id);
    await p.click(`[data-act="present.select"][data-gid="${gid}"]`); await idle(p);
    await p.waitForFunction(() => MAIN.act === 'present.start');
    await p.click('#mainBtn'); await idle(p);
    chk('360: başlat', await D(id => LL.liveId === id, gid));
    await p.waitForFunction(() => MAIN.act === 'timer.start', null, { timeout: 8000 });
    await p.click('#mainBtn'); await idle(p);
    chk('360: süreyi başlat', await D(() => LL.timer && LL.timer.state === 'running'));
    await p.waitForFunction(() => MAIN.act === 'present.finish', null, { timeout: 8000 });
    const mb = await p.locator('#mainBtn').boundingBox();
    chk('360: ana düğme ekranda', mb.y + mb.height <= 640 && mb.y > 400, `${mb.y}`);
    await p.screenshot({ path: path.join(shots, 'v3-admin-360-sunum-koyu.png') });
    await p.click('#mainBtn'); await idle(p);
    chk('360: bitir', await D(() => !LL.liveId));
    await tab(p, 'results');
    // oylama yeniden açıktı: "Kapat ve sonuçlandır" (onaylı) → sonuç kapısı sahnede
    await p.waitForFunction(() => MAIN.act === 'vote.close' && MAIN.chain === 'results.open');
    await p.click('#mainBtn'); await p.click('#shYes');
    chk('360: sonuçlandır → oylama kapalı + masaüstü sonuç ekranı',
      await D(() => currentScreen === 'results') && (await call('_status')).closed === true);
    await p.waitForFunction(() => MAIN.act === 'cer.start', null, { timeout: 8000 });
    await p.click('#mainBtn'); await idle(p);
    await p.waitForFunction(() => MAIN.act === 'cer.next', null, { timeout: 8000 });
    await p.click('#mainBtn'); await idle(p);
    await p.waitForFunction(() => MAIN.act === 'cer.next' && ST.desk.cer.pos === 1, null, { timeout: 8000 });
    await p.click('#mainBtn'); await idle(p);
    chk('360: tören 2 adım ilerledi', await D(() => CEREMONY.pos === 2));
    await p.screenshot({ path: path.join(shots, 'v3-admin-360-toren-koyu.png') });
    chk('360: yatay taşma yok (tören)', (await overflow(p)) <= 0);
    await ctx.close();
  }
  chk('sayfa hatası yok', errs.length === 0, errs.slice(0, 5).join(' | '));
} catch (e) {
  console.error(e); R.push(false);
} finally {
  await b.close();
  py.stdin.write('quit\n');
  await new Promise(r => { const t = setTimeout(() => { py.kill(); r(); }, 5000); py.on('exit', () => { clearTimeout(t); r(); }); });
}
const ok = R.filter(Boolean).length;
console.log(`\n${ok}/${R.length} passed`);
process.exit(ok === R.length ? 0 : 1);
