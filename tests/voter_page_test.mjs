// Telefon oy sayfası (v2.2 düzeni): gerçek VotingServer + mobil tarayıcı.
// Kontroller: oyun adı büyük, ilerleme, alt Gönder çubuğu, kaydırınca üst şerit,
// oy gönderme, yeni oyun geçişi, kod kapısı, ölçek 5.  Çalıştır: node tests/voter_page_test.mjs
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');

const P = []; const chk = (n, ok, x = '') => { P.push(ok); console.log((ok ? 'PASS  ' : 'FAIL  ') + n + (x ? ' — ' + x : '')); };

// küçük Python sürücüsü: sunucuyu başlatır, stdin'den komut alır (next = yeni oyun)
const driver = `
import json, os, sys, tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_vp_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
cats = [{"id": c, "label": c.title(), "weight": 10, "enabled": True} for c in ("overall", "fun", "art", "theme", "audio", "story", "polish")]
cfg = {"scale": 5, "categories": cats, "rateLimit": {"enabled": False},
       "groups": {"audience": {"enabled": True, "weight": 50, "label": "Seyirci", "access": "open", "limit": 0},
                  "jury": {"enabled": True, "weight": 50, "label": "Jüri", "access": "codes", "codeCount": 2}}}
vs = VotingServer(); r = vs.start(port=8961, config=cfg, brand={"jamName": "Test Jam", "language": "tr"})
vs.set_current({"id": "g1", "name": "Çok Uzun Bir Oyun Adı: Karanlık Ormanın Son Bekçisi"})
codes = [c["code"] for c in vs.access["codes"]["jury"]]
print(json.dumps({"port": r["port"], "tok": r["group_tokens"], "codes": codes}), flush=True)
for line in sys.stdin:
    cmd = line.strip()
    if cmd == "next": vs.set_current({"id": "g2", "name": "İkinci Oyun"}); print("ok", flush=True)
    elif cmd == "votes": print(json.dumps(vs.votes), flush=True)
    elif cmd == "quit": vs.stop(); break
`;
const dfile = path.join(os.tmpdir(), 'jd_voter_driver.py'); fs.writeFileSync(dfile, driver);
const py = spawn('python', ['-I', dfile, repo], { stdio: ['pipe', 'pipe', 'inherit'] });
const lines = []; let waiter = null;
py.stdout.on('data', d => { String(d).split('\n').filter(Boolean).forEach(l => { lines.push(l); if (waiter) { const w = waiter; waiter = null; w(); } }); });
const nextLine = () => new Promise(r => { if (lines.length) return r(lines.shift()); waiter = () => r(lines.shift()); });
const cmd = async c => { py.stdin.write(c + '\n'); return nextLine(); };

const info = JSON.parse(await nextLine());
const base = `http://127.0.0.1:${info.port}`;
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
const p = await ctx.newPage();
const errs = []; p.on('pageerror', e => errs.push(String(e)));
try {
  await p.goto(`${base}/v/${info.tok.audience}`);
  await p.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  const fs1 = await p.$eval('#gName', e => parseFloat(getComputedStyle(e).fontSize));
  chk('oyun adı büyük (≥30px)', fs1 >= 30, fs1 + 'px');
  const nameOk = await p.$eval('#gName', e => e.scrollWidth <= e.clientWidth + 1);
  chk('uzun oyun adı taşmıyor', nameOk);
  chk('ölçek 5 → kategori başına 5 buton', (await p.$$('.cat-block:first-child .rating button')).length === 5);
  chk('hata ayıklama satırı gizli', !(await p.isVisible('#dbg')));
  chk('başta Gönder pasif', await p.$eval('#submitBtn', e => e.disabled));
  const barBottom = await p.$eval('.actionbar', e => Math.round(e.getBoundingClientRect().bottom));
  chk('Gönder çubuğu ekranın altında görünür', barBottom <= 844 && barBottom > 780, 'bottom=' + barBottom);
  const blocks = await p.$$('.cat-block');
  for (const [i, blk] of blocks.entries()) { const bs = await blk.$$('.rating button'); await bs[i % 5].click(); }
  chk('ilerleme 7/7', (await p.textContent('#heroProg')).includes('7/7'), await p.textContent('#heroProg'));
  chk('puan sağda görünür', (await p.textContent('.cat-block:first-child .picked')).startsWith('1'));
  await p.evaluate(() => window.scrollTo(0, 400)); await p.waitForTimeout(500);
  await p.evaluate(() => window.scrollTo(0, 2000)); await p.waitForTimeout(500);
  const miniTop = await p.$eval('#mini', e => e.getBoundingClientRect().top);
  chk('kaydırınca üst şerit belirir', await p.evaluate(() => document.body.classList.contains('scrolled')) && miniTop >= -1, 'top=' + miniTop);
  await p.click('#submitBtn');
  await p.waitForFunction(() => document.getElementById('submitBtn').classList.contains('voted'));
  await p.waitForTimeout(800);
  const votes = JSON.parse(await cmd('votes'));
  chk('oy sunucuya ulaştı (doğru puanlar)', votes.length === 1 && JSON.stringify(votes[0].scores) === JSON.stringify({ overall: 1, fun: 2, art: 3, theme: 4, audio: 5, story: 1, polish: 2 }), JSON.stringify(votes[0]?.scores));
  // oy verilmişken yeni oyun gelir → sayfa kendiliğinden yeni oyuna geçer
  await cmd('next');
  await p.waitForFunction(() => document.getElementById('gName').textContent === 'İkinci Oyun', null, { timeout: 15000 });
  chk('yeni oyuna kendiliğinden geçti', true);
  chk('önceki oyun butonu aktif + seçicide eski oyun', !(await p.$eval('#prevBtn',e=>e.disabled)) && (await p.textContent('#gameSelect option:first-child')).includes('Çok Uzun'));
  chk('yeni oyunda seçim sıfırlandı', (await p.textContent('#heroProg')).includes('0/7'));

  // kod kapısı
  const p2 = await ctx.newPage();
  await p2.goto(`${base}/v/${info.tok.jury}`);
  await p2.waitForSelector('body[data-state="gate-code"]', { timeout: 15000 });
  chk('kod kapısı ortada kart (tam ekran değil)', (await p2.$eval('#gate .panel', e => e.getBoundingClientRect().height)) < 500);
  await p2.fill('#gateInput', 'ZZZZ'); await p2.click('#gateBtn'); await p2.waitForTimeout(600);
  chk('yanlış kod hata mesajı', (await p2.textContent('#gateErr')).length > 0);
  await p2.fill('#gateInput', info.codes[0]); await p2.click('#gateBtn');
  await p2.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  chk('doğru kodla oy ekranı açıldı', true);
  chk('sayfa hatası yok', errs.length === 0, errs.join(' | '));
} finally {
  await b.close();
  py.stdin.write('quit\n');
}
console.log(`\n${P.filter(Boolean).length}/${P.length} passed`);
process.exit(P.every(Boolean) ? 0 : 1);
