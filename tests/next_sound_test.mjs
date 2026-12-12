// Sunum sahnesinde "sıradaki oyun" geçiş sesi: kart gelince çalar, oyun sahnedeyken ve kapalıyken çalmaz.
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
const errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
let fail = 0;
const chk = (n, ok, x) => { if (!ok) fail++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok || x === undefined ? '' : ' — ' + JSON.stringify(x)}`); };
const W = ms => page.waitForTimeout(ms);
const nexts = () => page.evaluate(() => CerSound.log.filter(x => x.kind === 'next').length);

await page.goto(url); await W(1200);
await page.evaluate(() => navigate('launcher')); await W(700);

// 1) her pakette duyulur, kısa ve törenin birincilik sesinden küçük
const pr = await page.evaluate(async () => { const o = {}; for (const p of CER_SOUNDS) o[p] = { n: await CerSound.probe(p, 'next', 0), w: await CerSound.probe(p, 'reveal', 1) }; return o; });
for (const [p, r] of Object.entries(pr)) {
  chk(`${p}: geçiş sesi duyulur, bozuk örnek yok`, r.n.peak > 0.02 && r.n.bad === 0 && r.n.peak <= 1, r.n);
  chk(`${p}: 1,2 sn'den kısa`, r.n.dur > 0.05 && r.n.dur < 1.2, r.n.dur);
  chk(`${p}: birincilik sesinden kısa ve hafif`, r.n.dur < r.w.dur && r.n.rms < r.w.rms * 0.6, { n: r.n.rms, w: r.w.rms });
}

// 2) masada (sahne kapalı) kart çizilse de ses yok
chk('masada ses yok', await nexts() === 0);

// 3) sahne: açılış kartında ses yok; "Başla" ile ilk oyun kartı gelince bir kez
await page.evaluate(() => llSetStaged(true)); await W(400);
chk('açılış kartı gösterilir, ses yok', !!(await page.$('#llInterBegin')) && await nexts() === 0);
await page.click('#llInterBegin'); await W(300);
chk('ilk oyun kartı → bir geçiş sesi', await nexts() === 1, await nexts());
await page.evaluate(() => renderHero()); await W(200);
chk('aynı kart yeniden çizilince tekrar çalmaz', await nexts() === 1, await nexts());

// 4) sıradaki oyuna geçince bir kez daha; paket ayarını izler
await page.evaluate(() => { const g = llNextOf(GAMES.find(x => x.id === _llStageShown)); LL.browse = false; llSelect(g.id); }); await W(300);
chk('sıradaki oyun → ikinci geçiş sesi', await nexts() === 2, await nexts());
chk('tören paketini kullanır', await page.evaluate(() => CerSound.log.filter(x => x.kind === 'next').pop().pack === cerSoundCfg().pack));

// 5) anahtar kapalı → çalmaz
await page.evaluate(() => { CONFIG.launcher.nextSound = false; const g = llNextOf(GAMES.find(x => x.id === _llStageShown)); llSelect(g.id); }); await W(300);
chk('anahtar kapalıyken çalmaz', await nexts() === 2, await nexts());
await page.evaluate(() => { CONFIG.launcher.nextSound = true; });

// 6) paket "Sessiz" → kayıt düşer ama ses üretilmez (cue false)
chk('paket Sessiz ise ses üretilmez', await page.evaluate(() => { const k = CONFIG.ceremony.sound; CONFIG.ceremony.sound = 'off'; const r = CerSound.cue('next', 0); CONFIG.ceremony.sound = k; return r === false; }));

// 7) oyun sahnedeyken kart ilk kez çizilse de çalmaz
const live = await page.evaluate(() => { const before = CerSound.log.filter(x => x.kind === 'next').length;
  const g = llNextOf(GAMES.find(x => x.id === _llStageShown)); LL.liveId = g.id; _llStageShown = null; renderInterlude(g);
  const after = CerSound.log.filter(x => x.kind === 'next').length; LL.liveId = null; return { before, after }; });
chk('oyun sahnedeyken çalmaz', live.before === live.after, live);
await page.evaluate(() => llSetStaged(false)); await W(300);

// 8) Kurulum anahtarı: görünür, varsayılan açık, kapatınca ayara yazılır
await page.evaluate(() => navigate('setup')); await W(600);
const sw = await page.evaluate(() => { const c = document.querySelector('#suNextSound'); if (!c) return null; const was = c.checked;
  c.checked = false; c.dispatchEvent(new Event('change', { bubbles: true })); const off = CONFIG.launcher.nextSound;
  c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); return { was, off, on: CONFIG.launcher.nextSound }; });
chk('Kurulum anahtarı çalışır', !!sw && sw.was === true && sw.off === false && sw.on === true, sw);

// 9) 7 dilde metin
chk('7 dilde çeviri var', await page.evaluate(() => Object.keys(JAMDECK_I18N).every(l => JAMDECK_I18N[l].app.next_sound && JAMDECK_I18N[l].app.next_sound_sub)));
chk('konsol hatası yok', errors.length === 0, errors);
await browser.close();
console.log(fail ? `${fail} FAILED` : 'all passed');
process.exit(fail ? 1 : 0);
