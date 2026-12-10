// Telefon bağlantıyı kaybeder, oy kuyrukta bekler; bu arada organizatör oylamayı SONUÇLANDIRIR.
// Bağlantı gelince sunucu oyu kalıcı olarak reddeder (closed). QA buldu: telefon oyu kuyruktan sessizce
// atıp "Oy kaydedildi" yazıyor ve pusulayı (makbuz) sayılmış gibi gösteriyordu → seçmen oyunun
// sayıldığını sanıyordu. Artık: hata durumu (vote_lost) + yerel kayıt sunucunun kabul ettiği son hâle döner.
// Ayrıca: bağlantı kopukken gönderilip bağlantı gelince KABUL edilen oy tam bir kez sayılır.
// Çalıştır: node tests/voter_offline_test.mjs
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
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_voff_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
cats = [{"id": c, "label": c.title(), "weight": 10, "enabled": True} for c in ("overall", "fun")]
cfg = {"scale": 10, "categories": cats, "rateLimit": {"enabled": False},
       "groups": {"audience": {"enabled": True, "weight": 50, "label": "Seyirci", "access": "open", "limit": 0}}}
vs = VotingServer(); r = vs.start(port=8978, config=cfg, brand={"jamName": "Test Jam", "language": "tr"})
vs.set_current({"id": "g1", "name": "Bir"})
print(json.dumps({"port": r["port"], "tok": r["group_tokens"]["audience"]}), flush=True)
for line in sys.stdin:
    c = line.strip()
    if c == "close": vs.set_closed(True); print("ok", flush=True)
    elif c == "g2": vs.set_current({"id": "g2", "name": "İki"}); print("ok", flush=True)
    elif c == "votes": print(json.dumps(vs.votes), flush=True)
    elif c == "quit": vs.stop(); break
`;
const dfile = path.join(os.tmpdir(), 'jd_voter_offline_driver.py'); fs.writeFileSync(dfile, driver);
const py = spawn('python', ['-I', dfile, repo], { stdio: ['pipe', 'pipe', 'inherit'] });
py.stdout.setEncoding('utf8');
const lines = []; let waiter = null;
py.stdout.on('data', d => { String(d).split('\n').filter(Boolean).forEach(l => { lines.push(l); if (waiter) { const w = waiter; waiter = null; w(); } }); });
const nextLine = () => new Promise(r => { if (lines.length) return r(lines.shift()); waiter = () => r(lines.shift()); });
const cmd = async c => { py.stdin.write(c + '\n'); return nextLine(); };
const info = JSON.parse(await nextLine());
const b = await chromium.launch();
try {
  const ctx = await b.newContext({ viewport: { width: 360, height: 640 }, isMobile: true, hasTouch: true });
  const p = await ctx.newPage();
  await p.goto(`http://127.0.0.1:${info.port}/v/${info.tok}`);
  await p.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  const vote = (v) => p.evaluate(v => { cats.forEach(c => selected[c.id] = v); document.getElementById('submitBtn').disabled = false; document.getElementById('submitBtn').click(); }, v);

  // 1) çevrimdışı oy → bağlantı gelince kabul → tam bir kez sayılır
  await ctx.setOffline(true);
  await vote(6);
  await p.waitForTimeout(300);
  chk('çevrimdışı: oy kuyrukta ("gönderiliyor")', await p.evaluate(() => pendingCount() === 1 && !document.getElementById('status').classList.contains('ok')));
  await ctx.setOffline(false);
  await p.evaluate(() => flushOutbox());
  await p.waitForFunction(() => pendingCount() === 0, null, { timeout: 8000 }).catch(() => {});
  const v1 = JSON.parse(await cmd('votes'));
  chk('bağlantı gelince oy bir kez kaydedilir', v1.length === 1 && v1[0].scores.overall === 6, JSON.stringify(v1));

  // 2) çevrimdışıyken puanı DEĞİŞTİRİR, bu arada oylama sonuçlandırılır → ret; eski (kabul edilen) puan kalır
  await ctx.setOffline(true);
  await p.evaluate(() => { editing = true; submitted = false; updateSubmit(); });
  await vote(9);
  await cmd('close');
  await ctx.setOffline(false);
  await p.evaluate(() => flushOutbox());
  await p.waitForFunction(() => pendingCount() === 0, null, { timeout: 8000 }).catch(() => {});
  await p.waitForTimeout(200);
  const s2 = await p.evaluate(() => ({ cls: document.getElementById('status').className, txt: document.getElementById('status').textContent, saved: votedScores.g1 && votedScores.g1.overall, lost: S.vote_lost }));
  chk('ret: "kaydedildi" DEMEZ, sayılmadı uyarısı (err)', /err/.test(s2.cls) && s2.txt === s2.lost && !!s2.lost, JSON.stringify(s2));
  chk('ret: pusula sunucunun kabul ettiği son puana döner (6, 9 değil)', s2.saved === 6, String(s2.saved));
  const v2 = JSON.parse(await cmd('votes'));
  chk('sunucuda oy değişmedi', v2.length === 1 && v2[0].scores.overall === 6);

  // 3) hiç kabul edilmemiş oy reddedilirse yerel kayıt silinir (makbuz "verildi" göstermez)
  const p2 = await ctx.newPage();
  await p2.goto(`http://127.0.0.1:${info.port}/v/${info.tok}`);
  await p2.waitForTimeout(1200);
  await p2.evaluate(() => { localStorage.clear(); ackedScores = {}; votedScores = {}; votedAt = {}; });
  await p2.evaluate(() => { enqueueVote('g1', { overall: 3, fun: 3 }); });
  await p2.waitForFunction(() => pendingCount() === 0, null, { timeout: 8000 }).catch(() => {});
  await p2.waitForTimeout(200);
  const s3 = await p2.evaluate(() => ({ saved: !!votedScores.g1, cls: document.getElementById('status').className }));
  chk('ilk oy reddedildi: yerel "oy verildi" kaydı kalmaz', !s3.saved && /err/.test(s3.cls), JSON.stringify(s3));
  await ctx.close();
} catch (e) {
  chk('beklenmeyen hata', false, e.stack);
} finally {
  py.stdin.write('quit\n');
  await b.close();
}
console.log(`\n${P}/${P + F} passed`);
process.exit(F ? 1 : 0);
