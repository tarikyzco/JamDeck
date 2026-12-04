// README ekran görüntüleri — güncel arayüzden, istenen dilde, 1600×900.
// Kullanım (repo kökünden):
//   node tools/capture_screens.mjs en        → docs/*-en.png
//   node tools/capture_screens.mjs tr        → docs/*.png (ek yok)
// Masaüstü ekranları sahte (mock) köprüyle çekilir; telefon ekranı için gerçek
// oylama sunucusu kısa süreliğine başlatılır (python gerekir).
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
const JAM = 'Demo Jam';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
await page.goto(pathToFileURL(path.join(repo, 'frontend', 'index.html')).href);
// Bridge/CONFIG üst düzey `let` → window'da değil, global isimle erişilir
await page.waitForFunction(() => typeof Bridge !== 'undefined' && Bridge && typeof CONFIG !== 'undefined' && CONFIG, null, { timeout: 15000 });
await page.waitForTimeout(1200);

async function setup(fn, arg) { await page.evaluate(fn, arg); await page.waitForTimeout(900); }
async function clean() {   // anlık bildirimler kareye girmesin
  await page.evaluate(() => document.querySelectorAll('.toast-stack').forEach(e => e.remove()));
}
async function shot(name) { await clean(); await page.screenshot({ path: out(name) }); console.log('✓', path.basename(out(name))); }
const theme = preset => setup(p => { CONFIG.theme.preset = p; CONFIG.theme.colors = { ...THEME_PRESETS[p].colors }; applyConfig(CONFIG); }, preset);

await setup(([l, jam]) => { CONFIG.jam.name = jam; CONFIG.jam.language = l; setLanguage(l); }, [lang, JAM]);

// 1) Sunum
await theme('frostbite');
await setup(() => navigate('launcher'));
await page.waitForTimeout(800);
await shot('sunum');

// 2) Kurulum / temalar
await setup(() => navigate('setup'));
await shot('kurulum-temalar');

// 3) Oylama — sunucu çalışıyor, public linkler + canlı yük göstergesi
await theme('ember');
await setup(() => navigate('voting'));
await page.click('#voteToggle');
await page.waitForTimeout(2500);
await shot('oylama');

// 4) Sayaç kurulumu
await theme('frostbite');
await setup(() => {
  const d = new Date(Date.now() + (46 * 3600 + 8 * 60 + 16) * 1000);
  const p = n => String(n).padStart(2, '0');
  CONFIG.countdown.startAt = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  CONFIG.countdown.style = 'neon';
  navigate('countdown');
});
await shot('sayac-kurulum');

// 5) Sonuçlar — ilk 3 podyum (demo verisinde bazı oyunların kapağı yok → hepsine ver)
await setup(async () => {
  GAMES.forEach((g, i) => { if (!g.cover) g.cover = mockCover(i + 40); });
  LAST_RESULTS = await Bridge.getResults();
  navigate('results');
});
await page.waitForTimeout(800);
await page.click('#rgAll').catch(() => {});
await page.waitForTimeout(900);
await shot('sonuclar');

// 6) Piksel sayaç sahnesi
await setup(() => { CONFIG.countdown.style = 'pixel'; navigate('countdownstage'); });
await page.waitForTimeout(1200);
const fit = await page.evaluate(() => { const d = document.getElementById('cdDigits');
  return { right: Math.round(d.lastElementChild.getBoundingClientRect().right), w: innerWidth, font: d.style.fontSize }; });
if (fit.right > fit.w) console.warn('UYARI: sayaç taşıyor', fit);
await shot('sayac-pixel');
await browser.close();

// 7) Telefon oy ekranı (gerçek sunucu)
const driver = `
import json, os, sys, tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_shot_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
import api
cfg = json.loads(json.dumps(api.DEFAULT_CONFIG["voting"]))
api.localize_vote_defaults(cfg, sys.argv[2])
cfg["rateLimit"] = {"enabled": False}
vs = VotingServer()
r = vs.start(port=8975, config=cfg, brand={"jamName": sys.argv[3], "language": sys.argv[2]})
vs.set_current({"id": "g1", "name": "Hollow"})
vs.set_current({"id": "g2", "name": "Ascent II"})
print(json.dumps({"port": r["port"], "tok": r["group_tokens"]["audience"]}), flush=True)
sys.stdin.readline(); vs.stop()
`;
const dfile = path.join(os.tmpdir(), 'jd_shot_driver.py'); fs.writeFileSync(dfile, driver);
const py = spawn('python', ['-I', dfile, repo, lang, JAM], { stdio: ['pipe', 'pipe', 'inherit'] });
const info = await new Promise(r => py.stdout.once('data', d => r(JSON.parse(String(d)))));
const b2 = await chromium.launch();
const ctx = await b2.newContext({ viewport: { width: 390, height: 820 }, isMobile: true, hasTouch: true });
await ctx.addInitScript(l => localStorage.setItem('jamdeck_voter_lang', l), lang);
const ph = await ctx.newPage();
await ph.goto(`http://127.0.0.1:${info.port}/v/${info.tok}`);
await ph.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
const picks = [8, 9, 7];   // ilk üç kategori puanlanmış, gerçekçi ara durum
for (const [i, blk] of (await ph.$$('.cat-block')).slice(0, 3).entries()) { const bs = await blk.$$('.rating button'); await bs[picks[i] - 1].click(); }
await ph.waitForTimeout(500);
await ph.screenshot({ path: out('telefon-oylama') });
console.log('✓', path.basename(out('telefon-oylama')));
await b2.close();
py.stdin.write('\n');
