// Tören sesi: dört paket, sıraya göre farklı efekt, sessiz seçenek, kapıda seçim.
// Çalıştır: node tests/ceremony_sound_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1536, height: 864 } });
const errs = []; page.on('pageerror', e => errs.push(e.message));
await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const W = ms => page.waitForTimeout(ms);

// 1) her paket × her an gerçekten ses üretir (çevrimdışı işleme), bozuk örnek yok, kırpma yok
const table = await page.evaluate(async () => {
  const out = {};
  for (const p of CER_SOUNDS) {
    out[p] = {};
    for (const [k, kind, rank, ms] of [['n9', 'reveal', 9], ['n4', 'reveal', 4], ['r3', 'reveal', 3], ['r2', 'reveal', 2], ['r1', 'reveal', 1],
      ['pre1', 'pre', 1, 2800], ['pre3', 'pre', 3, 1200], ['podium', 'podium', 0]]) out[p][k] = await CerSound.probe(p, kind, rank, ms);
  }
  return out;
});
for (const p of Object.keys(table)) {
  const t = table[p];
  const audible = ['n9', 'n4', 'r3', 'r2', 'r1', 'podium', 'pre1'].filter(k => !(t[k].peak > 0.02 && t[k].rms > 0.001));
  chk(`${p}: açılışlar, kürsü ve birincinin bekleyişi duyulur`, audible.length === 0, { audible, t });
  chk(`${p}: bozuk örnek yok, tepe 1'i aşmaz`, Object.values(t).every(x => x.bad === 0 && x.peak <= 1.0), t);
  chk(`${p}: birinci > ikinci > üçüncü > diğerleri (uzunluk)`, t.r1.dur > t.r2.dur && t.r2.dur >= t.r3.dur && t.r3.dur > t.n9.dur * 0.9 && t.r1.dur > t.n4.dur,
    { r1: t.r1.dur, r2: t.r2.dur, r3: t.r3.dur, n4: t.n4.dur, n9: t.n9.dur });
  chk(`${p}: birinci en zengin efekt (ses sayısı)`, t.r1.nodes > t.r3.nodes && t.r3.nodes > t.n9.nodes, { r1: t.r1.nodes, r3: t.r3.nodes, n9: t.n9.nodes });
}
chk('sıra yükseldikçe nota yükselir (4. > 7. > 11.)', await page.evaluate(() => CerSound.lift(4) > CerSound.lift(7) && CerSound.lift(7) > CerSound.lift(11) && CerSound.lift(30) === 0));
chk('dört paket birbirinden farklı (birinci açılışı)', new Set(Object.values(table).map(t => t.r1.nodes + ':' + t.r1.dur.toFixed(2))).size === 4);

// 2) törene bağlı: bekleyiş → açılış → kürsü; sıra bilgisi doğru
await page.evaluate(() => { navigate('launcher'); }); await page.waitForFunction(() => GAMES.length > 5);
const start = (depth) => page.evaluate((depth) => {
  const gs = GAMES.slice(0, 6).map((g, i) => ({ id: g.id, name: g.game, weighted: 9 - i * 0.7, rank: i + 1 }));
  LAST_RESULTS = { scale: 10, games: gs }; CerSound.log.length = 0; CEREMONY.depth = depth; navigate('ceremony');
}, depth);
chk('varsayılan paket: bando, ses düzeyi 70', await page.evaluate(() => cerSoundCfg().pack === 'fanfare' && cerSoundCfg().vol === 0.7));
await start(4);
await page.waitForFunction(() => document.querySelector('#cerStage .cer-intro'));
const step = async () => { await page.waitForFunction(() => !CEREMONY.lock); await page.evaluate(() => cerNext()); await page.waitForFunction(() => CEREMONY.phase === 'open' && !CEREMONY.lock, null, { timeout: 8000 }); };
await step();
let L = await page.evaluate(() => CerSound.log.map(x => x.kind + x.rank));
chk('4. sıra: kısa bekleyiş + açılış sesi', L.join() === 'pre4,reveal4', L);
chk('ses bağlamı çalışıyor', await page.evaluate(() => CerSound.state() === 'running'), await page.evaluate(() => CerSound.state()));
await step(); await step(); await step();
L = await page.evaluate(() => CerSound.log.map(x => x.kind + x.rank));
chk('sırayla 3, 2, 1: her biri kendi bekleyişi ve açılışıyla', L.join() === 'pre4,reveal4,pre3,reveal3,pre2,reveal2,pre1,reveal1', L);
await page.evaluate(() => cerSettle()); await W(200);
chk('kürsü tablosunda kapanış sesi', await page.evaluate(() => CerSound.log.at(-1).kind === 'podium'));
await page.evaluate(() => { CerSound.log.length = 0; cerBack(); }); await W(150);
chk('geri gidince ses çalmaz', await page.evaluate(() => CerSound.log.length === 0));
await page.evaluate(() => exitCeremony()); await W(300);

// 3) sessiz: hiçbir ses düğümü kurulmaz
await page.evaluate(() => { CONFIG.ceremony = { sound: 'off', volume: 70 }; }); await start(3);
await page.waitForFunction(() => document.querySelector('#cerStage .cer-intro'));
const n0 = await page.evaluate(async () => (await CerSound.probe('fanfare', 'reveal', 9)).nodes);
await step();
chk('sessizde an kaydedilir ama çalınmaz', await page.evaluate(() => CerSound.log.every(x => x.pack === 'off') && CerSound.cue('reveal', 1) === false), n0);
await page.evaluate(() => exitCeremony()); await W(300);

// 4) kapıda seçim: paket, dinle, ses düzeyi; ayar kaydedilir
await page.evaluate(() => { window.__saved = 0; const o = Bridge.saveConfig.bind(Bridge); Bridge.saveConfig = c => { window.__saved++; return o(c); }; navigate('results'); });
await page.waitForSelector('#rgCer'); await page.click('#rgCer'); await W(200);
chk('kapıda ses seçimi var: sessiz + dört paket', await page.evaluate(() => [...document.querySelectorAll('#rgSound option')].map(o => o.value).join() === 'off,fanfare,arcade,drums,chime'));
chk('sessizken "Dinle" ve ses düzeyi kapalı', await page.evaluate(() => document.querySelector('#rgSound').value === 'off' && document.querySelector('#rgSoundTry').disabled && document.querySelector('#rgSoundVol').disabled));
await page.selectOption('#rgSound', 'arcade'); await W(200);
chk('paket seçilince kaydedilir ve örnek çalar', await page.evaluate(() => CONFIG.ceremony.sound === 'arcade' && window.__saved >= 1 && CerSound.log.at(-1).pack === 'arcade' && !document.querySelector('#rgSoundTry').disabled));
await page.evaluate(() => { const v = document.querySelector('#rgSoundVol'); v.value = 35; v.dispatchEvent(new Event('input', { bubbles: true })); v.dispatchEvent(new Event('change', { bubbles: true })); }); await W(150);
chk('ses düzeyi kaydedilir', await page.evaluate(() => CONFIG.ceremony.volume === 35 && cerSoundCfg().vol === 0.35));
await page.click('#rgSoundTry'); await W(1200);
chk('"Dinle" sıradan → üçüncü dizisini çalar', await page.evaluate(() => CerSound.log.slice(-2).map(x => x.kind + x.rank).join() === 'reveal6,reveal3'), await page.evaluate(() => CerSound.log.slice(-3)));
await page.screenshot({ path: path.resolve(d, '../scratch/cer-sound-gate.png') });
await page.click('#rgStart'); await W(1600);
chk('tören başlayınca örnek kesilir (birinci örneği çalmaz)', await page.evaluate(() => !CerSound.log.slice(-1).some(x => x.kind === 'reveal' && x.rank === 1)));
chk('7 dilde ses metinleri var', await page.evaluate(() => ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'].every(l => ['cer_sound', 'cer_sound_off', 'cer_sound_fanfare', 'cer_sound_arcade', 'cer_sound_drums', 'cer_sound_chime', 'cer_sound_try', 'cer_sound_vol'].every(k => JAMDECK_I18N[l].app[k]))));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
