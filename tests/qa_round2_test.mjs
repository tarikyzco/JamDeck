// Gece QA 2. tur — arayüz kusurları (her biri önce bu testle yeniden üretildi, sonra düzeltildi).
// 1) OBS / LAN sayaç sayfası: startAt dilimsiz yerel saat; sayfa onu İZLEYEN cihazın saat diliminde
//    çözüyordu → başka dilimdeki yayın PC'si / telefon sayacı saatlerce kaymış gösteriyordu; cihaz saati
//    kayıksa da kayıyordu. Gerçek arka uç (api.startCountdownServer, geçici LOCALAPPDATA) + 3 saat dilimi
//    + 1 saat ileri saatli cihaz.
// 2) İndir: oyun klasörüne yazılamayınca (games_dir) şerit genel "linki/anahtarı kontrol et" diyordu.
// 3) Boş Sunum ekranı var olmayan "Ana ekran"a yönlendiriyordu, İndir'e götüren bir yol yoktu.
// Ağ yok. Çalıştır: node tests/qa_round2_test.mjs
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
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'jd_qa2_ui_'));
const lad = path.join(root, 'lad'); fs.mkdirSync(lad);

// ---- gerçek sayaç sunucusu: başlangıç = bu bilgisayarda şimdi + 2 saat (datetime-local biçimi, arayüzün sakladığı gibi)
const drv = path.join(root, 'cd_driver.py');
fs.writeFileSync(drv, `
import datetime, json, os, sys
os.environ["LOCALAPPDATA"] = sys.argv[1]
sys.path.insert(0, os.path.join(sys.argv[2], "backend"))
import api as A
assert str(A.DATA_DIR).startswith(sys.argv[1]), A.DATA_DIR
api = A.JamDeckAPI()
cfg = api._load_config()
start = (datetime.datetime.now() + datetime.timedelta(hours=2)).replace(second=0, microsecond=0)
cfg["countdown"]["startAt"] = start.strftime("%Y-%m-%dT%H:%M")
cfg["countdown"]["durationHours"] = 48
cfg["paths"]["gamesDir"] = os.path.join(sys.argv[1], "games")
api.saveConfig(cfg)
r = api.startCountdownServer()
print(json.dumps({"port": api._cd_port, "startMs": int(start.timestamp() * 1000), "hhmm": start.strftime("%H:%M")}), flush=True)
sys.stdin.readline()
api.stopCountdownServer()
`);
const py = spawn('python', ['-I', drv, lad, repo], { stdio: ['pipe', 'pipe', 'inherit'] });
const info = await new Promise((res, rej) => { py.stdout.once('data', d => res(JSON.parse(String(d)))); py.once('exit', c => rej(new Error('driver exit ' + c))); });

const b = await chromium.launch();
const errs = [];
try {
  const seen = [];
  for (const [tz, skewH] of [['Europe/Istanbul', 0], ['UTC', 0], ['America/New_York', 0], ['Asia/Tokyo', 1]]) {
    const ctx = await b.newContext({ timezoneId: tz, viewport: { width: 1280, height: 720 } });
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(e.message));
    if (skewH) await p.clock.install({ time: Date.now() + skewH * 3600e3 });   // cihaz saati 1 saat ileri
    await p.goto(`http://127.0.0.1:${info.port}/`);
    await p.waitForFunction(() => typeof CFG !== 'undefined' && CFG && CFG.countdown, null, { timeout: 8000 });
    if (skewH) await p.clock.runFor(1500);
    const s = await p.evaluate(() => { const st = computeState(); return { phase: st.phase, h: st.deltaMs / 3600e3, txt: document.body.innerText.replace(/\s+/g, ' ') }; });
    const expectH = (info.startMs - Date.now()) / 3600e3;
    seen.push(`${tz}${skewH ? '+1h' : ''}: ${s.h.toFixed(2)}`);
    chk(`OBS sayacı ${tz}${skewH ? ' (cihaz saati 1 saat ileri)' : ''}: kalan süre JamDeck bilgisayarına göre`,
      s.phase === 'pre' && Math.abs(s.h - expectH) < 0.02, `${s.h.toFixed(3)} sa, beklenen ${expectH.toFixed(3)}`);
    chk(`OBS sayacı ${tz}: başlangıç saati mekanın saatiyle yazılır (${info.hhmm})`, s.txt.includes(info.hhmm), s.txt.slice(0, 120));
    await ctx.close();
  }

  // ---- arayüz (sahte köprü): İndir şeridi + boş Sunum ekranı
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await ctx.newPage();
  page.on('pageerror', e => errs.push(e.message));
  await page.goto(pathToFileURL(path.join(repo, 'frontend', 'index.html')).href);
  await page.waitForFunction(() => typeof Bridge !== 'undefined' && Bridge && document.querySelector('#screen-setup'), null, { timeout: 15000 });
  await page.waitForTimeout(600);
  for (const lang of ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja']) {
    const r = await page.evaluate(async lang => {
      setLanguage(lang); navigate('download');
      Bridge.startDownload = () => { setTimeout(() => window.JamDeck.emit('download:done', { ok: false, error: 'games_dir', message: 'x' }), 30); return Promise.resolve({ ok: true }); };
      document.querySelector('#dlUrl').value = 'https://itch.io/jam/qa-jam';
      document.querySelector('#dlStart').click();
      await new Promise(r => setTimeout(r, 250));
      const sm = document.querySelector('#dlBanner small');
      return { shown: !document.querySelector('#dlBanner').hidden, txt: sm ? sm.textContent : '', want: t('dl_e_dir'), key: 'dl_e_dir' in (window.JAMDECK_I18N[lang].app || {}) };
    }, lang);
    chk(`İndir şeridi (${lang}): yazılamayan klasör için klasör seçmeyi söyleyen açıklama`, r.shown && r.key && r.txt === r.want && r.want !== 'dl_e_dir', r.txt.slice(0, 70));
  }
  await page.evaluate(() => setLanguage('tr'));
  await page.evaluate(() => { Bridge.scanGames = () => Promise.resolve([]); gamesLoaded = false; navigate('launcher'); });
  await page.waitForTimeout(700);
  const es = await page.evaluate(() => ({ sub: (document.querySelector('[data-t="no_games_sub"]') || {}).textContent || '', btn: !!document.querySelector('#llGoDownload'), nav: t('nav_download') }));
  chk('boş Sunum: açıklama var olan İndir ekranını adıyla anar ("Ana ekran" değil)', es.sub.includes(es.nav) && !/Ana ekran/i.test(es.sub), es.sub);
  chk('boş Sunum: İndir ekranına götüren düğme var', es.btn);
  if (es.btn) {
    const cls = await page.$eval('#llGoDownload', e => e.className);
    chk('boş Sunum düğmesi ikincil (ekranda tek vurgu düğmesi kuralı)', !cls.includes('btn-primary'), cls);
    await page.focus('#llGoDownload'); await page.keyboard.press('Enter'); await page.waitForTimeout(300);
    chk('boş Sunum düğmesi klavyeyle İndir ekranını açar', await page.evaluate(() => currentScreen) === 'download');
  }
  await ctx.close();
} catch (e) {
  chk('beklenmeyen hata', false, e.stack || e.message);
} finally {
  await b.close();
  try { py.stdin.end(); } catch {}
  await new Promise(r => { py.once('exit', r); setTimeout(r, 4000); });
  try { py.kill(); } catch {}
}
chk('sayfa hatası yok', errs.length === 0, errs.slice(0, 3).join(' | '));
console.log(`\n${P}/${P + F} passed`);
try { fs.rmSync(root, { recursive: true, force: true }); } catch {}
process.exit(F ? 1 : 0);
