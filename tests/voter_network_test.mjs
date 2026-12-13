// Telefon oy sayfası — kısa bağlantı kopmalarına dayanıklılık.
// Jam'de görülen: bazı telefonlarda oy verirken bağlantı "kopuyor", bir süre sonra düzeliyordu.
// Neden: salon Wi-Fi'si / mobil veri / tünel bir isteği YUTUNCA (yanıt da hata da gelmez) istek
// tarayıcının kendi sınırına kadar asılı kalıyor, bu sürede ne oy gidiyor ne ekran güncelleniyordu.
// Artık: her istek zaman aşımlı, ilk başarısızlıklar hemen yeniden denenir, telefona geri dönünce
// beklemeden tazelenir, erişim kodu isteği geçici hatada kendiliğinden yinelenir.
// Çalıştır: node tests/voter_network_test.mjs
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
let P = 0, F = 0;
const chk = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x !== '' ? ' — ' + x : ''}`); };

const driver = `
import json, os, sys, tempfile
sys.stdin.reconfigure(encoding="utf-8"); sys.stdout.reconfigure(encoding="utf-8")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_vnet_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
cats = [{"id": c, "label": c.title(), "weight": 10, "enabled": True} for c in ("overall", "fun")]
cfg = {"scale": 10, "categories": cats, "rateLimit": {"enabled": False},
       "groups": {"audience": {"enabled": True, "weight": 50, "label": "Seyirci", "access": "open", "limit": 0},
                  "team": {"enabled": True, "weight": 50, "label": "Ekip", "access": "pin", "pin": "2468", "limit": 0}}}
vs = VotingServer(); r = vs.start(port=8979, config=cfg, brand={"jamName": "Test Jam", "language": "tr"})
vs.set_current({"id": "g1", "name": "Bir"})
print(json.dumps({"port": r["port"], "tok": r["group_tokens"]["audience"], "team": r["group_tokens"]["team"]}), flush=True)
n = 1
for line in sys.stdin:
    c = line.strip()
    if c == "next": n += 1; vs.set_current({"id": "g%d" % n, "name": "Oyun %d" % n}); print("g%d" % n, flush=True)
    elif c == "votes": print(json.dumps(vs.votes), flush=True)
    elif c == "quit": vs.stop(); break
`;
const dfile = path.join(os.tmpdir(), 'jd_voter_network_driver.py'); fs.writeFileSync(dfile, driver);
const py = spawn('python', ['-I', dfile, repo], { stdio: ['pipe', 'pipe', 'inherit'] });
py.stdout.setEncoding('utf8');
const lines = []; let waiter = null;
py.stdout.on('data', d => { String(d).split('\n').filter(Boolean).forEach(l => { lines.push(l); if (waiter) { const w = waiter; waiter = null; w(); } }); });
const nextLine = () => new Promise(r => { if (lines.length) return r(lines.shift()); waiter = () => r(lines.shift()); });
const cmd = async c => { py.stdin.write(c + '\n'); return nextLine(); };
const info = JSON.parse(await nextLine());
const base = `http://127.0.0.1:${info.port}`;
const b = await chromium.launch();
const votesOf = async gid => JSON.parse(await cmd('votes')).filter(v => v.game_id === gid);
try {
  const ctx = await b.newContext({ viewport: { width: 360, height: 640 }, isMobile: true, hasTouch: true });
  const p = await ctx.newPage();
  await p.goto(`${base}/v/${info.tok}`);
  await p.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  await p.evaluate(() => { NET_T = 500; });
  const vote = (v) => p.evaluate(v => { cats.forEach(c => selected[c.id] = v); document.getElementById('submitBtn').disabled = false; document.getElementById('submitBtn').click(); }, v);

  // 1) oy isteği YUTULUR (yanıt hiç gelmez) → zaman aşımıyla iptal, hemen yeniden denenir
  let hung = 0;
  await p.route('**/api/vote', async route => { if (hung++ === 0) return; /* asılı bırak */ await route.continue(); });
  let t0 = Date.now();
  await vote(7);
  const ok1 = await p.waitForFunction(() => pendingCount() === 0, null, { timeout: 5000 }).then(() => true, () => false);
  const d1 = Date.now() - t0;
  chk('yutulan oy isteği: asılı kalmaz, oy teslim edilir', ok1 && (await votesOf('g1')).length === 1, `${d1} ms`);
  chk('yutulan oy isteği: 3 sn\'lik turu beklemeden (< 2,5 sn)', ok1 && d1 < 2500, `${d1} ms`);
  chk('yutulan oy isteği: "kaydedildi" durumu', /ok/.test(await p.evaluate(() => document.getElementById('status').className)));
  await p.unroute('**/api/vote');

  // 2) tek 502 (tünel) → hemen yeniden denenir, oy tam bir kez sayılır
  await cmd('next');   // g2
  await p.waitForFunction(() => displayed() && displayed().id === 'g2', null, { timeout: 8000 });
  let bad = 0;
  await p.route('**/api/vote', async route => { if (bad++ === 0) return route.fulfill({ status: 502, contentType: 'text/html', body: '<h1>502</h1>' }); await route.continue(); });
  t0 = Date.now();
  await vote(8);
  const ok2 = await p.waitForFunction(() => pendingCount() === 0, null, { timeout: 5000 }).then(() => true, () => false);
  const d2 = Date.now() - t0, v2 = await votesOf('g2');
  chk('tek 502: oy hızlıca teslim edilir (< 2 sn)', ok2 && d2 < 2000, `${d2} ms`);
  chk('tek 502: oy tam bir kez sayılır', v2.length === 1 && v2[0].scores.overall === 8, JSON.stringify(v2));
  await p.unroute('**/api/vote');

  // 3) üst üste hata: istek yağdırılmaz (ilk iki hızlı deneme, sonra 3 sn'lik tur)
  await cmd('next');   // g3
  await p.waitForFunction(() => displayed() && displayed().id === 'g3', null, { timeout: 8000 });
  let tries = 0;
  await p.route('**/api/vote', route => { tries++; return route.fulfill({ status: 502, contentType: 'text/html', body: 'x' }); });
  await vote(5);
  await p.waitForTimeout(6000);
  chk('sürekli 502: 6 sn\'de en çok 6 deneme (yük bindirmez)', tries >= 3 && tries <= 6, String(tries));
  chk('sürekli 502: oy kuyrukta bekler, kaybolmaz', await p.evaluate(() => pendingCount() === 1));
  await p.unroute('**/api/vote');
  const ok3 = await p.waitForFunction(() => pendingCount() === 0, null, { timeout: 6000 }).then(() => true, () => false);
  chk('sürekli 502 bitince oy teslim edilir', ok3 && (await votesOf('g3')).length === 1);

  // 4) yoklama isteği yutulur → zaman aşımı + hızlı deneme: sıradaki oyun telefona gecikmeden düşer
  await p.evaluate(() => { _pollMs = 4000; });
  await p.waitForTimeout(300);
  let hungPoll = 0;
  await p.route('**/api/current**', async route => { if (hungPoll++ === 0) return; await route.continue(); });
  await cmd('next');   // g4
  t0 = Date.now();
  const ok4 = await p.waitForFunction(() => games.some(g => g.id === 'g4'), null, { timeout: 15000 }).then(() => true, () => false);
  const d4 = Date.now() - t0;
  // en kötü: sıradaki tur (≤4,8 sn) + zaman aşımı (0,5) + hızlı deneme (≤1,5) ≈ 6,8 sn; eskiden istek hiç dönmezdi
  chk('yutulan yoklama: yeni oyun yine de gelir', ok4 && hungPoll >= 2, `${d4} ms, ${hungPoll} istek`);
  chk('yutulan yoklama: tek hızlı deneme (normal aralığı beklemez)', ok4 && d4 < 7500, `${d4} ms`);
  await p.unroute('**/api/current**');

  // 5) telefon kilitlenip geri gelince bir sonraki turu beklemeden tazelenir
  // önceden kurulmuş (kısa aralıklı) tur bir kez daha yoklar; ondan sonraki tur 60 sn'ye kurulur
  const lastShort = p.waitForRequest(q => q.url().includes('/api/current'), { timeout: 12000 });
  await p.evaluate(() => { _pollMs = 60000; });
  await lastShort; await p.waitForTimeout(150);
  await cmd('next');   // g5
  await p.waitForTimeout(300);
  chk('uzun aralık: yeni oyun henüz gelmedi (ön koşul)', await p.evaluate(() => !games.some(g => g.id === 'g5')));
  t0 = Date.now();
  await p.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  const ok5 = await p.waitForFunction(() => games.some(g => g.id === 'g5'), null, { timeout: 4000 }).then(() => true, () => false);
  chk('geri dönüşte hemen tazelenir', ok5, `${Date.now() - t0} ms`);

  // 6) aynı anda iki yoklama uçmaz (yanıtlar ekranı yarıştırmasın)
  let inflight = 0, maxIn = 0;
  await p.route('**/api/current**', async route => { inflight++; maxIn = Math.max(maxIn, inflight); await new Promise(r => setTimeout(r, 250)); inflight--; await route.continue(); });
  await p.evaluate(() => { fetchCurrent(); fetchCurrent(); fetchCurrent(); });
  await p.waitForTimeout(1200);
  chk('tek uçuş: eşzamanlı yoklama yok', maxIn === 1, String(maxIn));
  await p.unroute('**/api/current**');

  // 7) erişim kapısı (PIN): ilk istek ağda kaybolur → seçmene hata göstermeden yinelenir
  const q = await ctx.newPage();
  await q.goto(`${base}/v/${info.team}`);
  await q.waitForFunction(() => document.getElementById('gate') && document.getElementById('gate').dataset.mode, null, { timeout: 15000 });
  let acc = 0;
  await q.route('**/api/access', async route => { if (acc++ === 0) return route.abort('connectionreset'); await route.continue(); });
  await q.fill('#gateInput', '2468');
  await q.click('#gateBtn');
  const ok7 = await q.waitForFunction(() => authed === true, null, { timeout: 6000 }).then(() => true, () => false);
  chk('erişim: kaybolan ilk istekten sonra kendiliğinden girer', ok7 && acc === 2, `istek=${acc}`);
  chk('erişim: seçmene bağlantı hatası gösterilmez', (await q.evaluate(() => document.getElementById('gateErr').textContent)) === '');
  await q.unroute('**/api/access');

  // 8) erişim: yanlış PIN yeniden DENENMEZ (kalıcı ret), hata gösterilir
  const ctx2 = await b.newContext({ viewport: { width: 360, height: 640 }, isMobile: true, hasTouch: true });   // başka telefon (ayrı seçmen kimliği)
  const r = await ctx2.newPage();
  await r.goto(`${base}/v/${info.team}`);
  await r.waitForFunction(() => document.getElementById('gate') && document.getElementById('gate').dataset.mode, null, { timeout: 15000 });
  let acc2 = 0;
  await r.route('**/api/access', async route => { acc2++; await route.continue(); });
  await r.fill('#gateInput', '0000');
  await r.click('#gateBtn');
  await r.waitForFunction(() => document.getElementById('gateErr').textContent !== '', null, { timeout: 6000 }).catch(() => {});
  await r.waitForTimeout(1800);
  chk('erişim: yanlış PIN tek istek, hata gösterilir', acc2 === 1 && (await r.evaluate(() => !authed && document.getElementById('gateErr').textContent !== '')), `istek=${acc2}`);

  // 9) erişim: bağlantı hiç gelmezse 3 denemeden sonra hata gösterilir, düğme yeniden kullanılabilir
  let acc3 = 0;
  await r.unroute('**/api/access');
  await r.route('**/api/access', route => { acc3++; return route.abort('connectionreset'); });
  await r.fill('#gateInput', '2468');
  await r.click('#gateBtn');
  await r.waitForFunction(() => !document.getElementById('gateBtn').disabled, null, { timeout: 9000 }).catch(() => {});
  const s9 = await r.evaluate(() => ({ err: document.getElementById('gateErr').textContent, conn: S.err_conn, dis: document.getElementById('gateBtn').disabled }));
  chk('erişim: kalıcı kopmada 3 deneme + bağlantı hatası', acc3 === 3 && s9.err === s9.conn && !s9.dis, JSON.stringify({ acc3, ...s9 }));
  await ctx2.close();
  await ctx.close();
} catch (e) {
  chk('beklenmeyen hata', false, e.stack);
} finally {
  py.stdin.write('quit\n');
  await b.close();
}
console.log(`\n${P}/${P + F} passed`);
process.exit(F ? 1 : 0);
