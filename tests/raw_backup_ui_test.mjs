// 10. madde — ham indirme yedeği + yedekten geri yükleme (İndir ekranı, tarayıcı demosu köprüsü)
// Çalıştır: node tests/raw_backup_ui_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
const url = pathToFileURL(path.resolve(repo, 'frontend/index.html')).href;
let P = 0, F = 0;
const chk = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${(!ok && x) ? ' — ' + String(x).slice(0, 300) : ''}`); };

const browser = await chromium.launch();
const errors = [];
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
page.on('dialog', d => { errors.push('NATIVE DIALOG'); d.dismiss(); });
await page.goto(url);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
await page.evaluate(() => setLanguage('tr'));
const W = ms => page.waitForTimeout(ms);
const primaries = () => page.evaluate(() => {
  const vis = e => { const s = getComputedStyle(e), b = e.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && b.width > 0 && b.height > 0 && !e.closest('[hidden]'); };
  return [...document.querySelectorAll('#screen-download .btn-primary')].filter(vis).map(b => b.id || b.textContent.trim().slice(0, 24));
});

await page.evaluate(() => navigate('download'));
await page.waitForSelector('#screen-download.active');
let s = await page.evaluate(() => ({
  sw: !!document.querySelector('#dlBkKeep.sw[type=checkbox]'), checked: document.querySelector('#dlBkKeep').checked,
  label: document.querySelector('label[for=dlBkKeep]').textContent,
  bkStageHidden: document.querySelector('#dlStages .stage[data-stage="backup"]').hidden,
  nums: [...document.querySelectorAll('#dlStages .stage')].filter(x => !x.hidden).map(x => x.querySelector('.num').textContent).join(','),
  where: document.querySelector('#dlBkWhere').hidden, acts: document.querySelector('#dlBkActs').hidden,
  def: DEFAULT_CONFIG.backup && DEFAULT_CONFIG.backup.keep,
}));
chk('anahtar var, varsayılan KAPALI, Türkçe etiket', s.sw && !s.checked && s.def === false && /yedeğini tut/.test(s.label), JSON.stringify(s));
chk('kapalıyken yedek aşaması gizli, aşamalar 1-4', s.bkStageHidden && s.nums === '1,2,3,4', s.nums);
chk('yedek yokken konum ve geri yükle gizli', s.where && s.acts);

await page.click('#dlBkKeep');
s = await page.evaluate(async () => ({ cfg: CONFIG.backup.keep, saved: (await Bridge.getConfig()).backup?.keep,
  bkStageHidden: document.querySelector('#dlStages .stage[data-stage="backup"]').hidden,
  label: document.querySelector('#dlStages .stage[data-stage="backup"] b').textContent,
  nums: [...document.querySelectorAll('#dlStages .stage')].filter(x => !x.hidden).map(x => x.querySelector('.num').textContent).join(',') }));
chk('açınca ayara kalıcı yazılır', s.cfg === true && s.saved === true, JSON.stringify(s));
chk('açıkken "Yedekleniyor" aşaması 2. sırada, 1-5', !s.bkStageHidden && s.label === 'Yedekleniyor' && s.nums === '1,2,3,4,5', JSON.stringify(s));
chk('İndir ekranında en çok bir vurgu düğmesi', (await primaries()).length <= 1, JSON.stringify(await primaries()));

// indirme → yedek aşaması (çıkarmadan önce) → konum + boyut
const seen = await page.evaluate(() => new Promise(res => {
  const order = [];
  Bridge.on('download:done', () => order.push('download:done'));
  Bridge.on('backup:start', () => order.push('backup:start'));
  Bridge.on('backup:progress', () => { if (!order.includes('backup:progress')) order.push('backup:progress');
    if (!window.__bkActive) window.__bkActive = document.querySelector('#dlStages .stage[data-stage="backup"]').classList.contains('active'); });
  Bridge.on('backup:done', () => order.push('backup:done'));
  Bridge.on('log', e => { if (e.channel === 'organize' && !order.includes('organize')) order.push('organize'); });
  Bridge.on('organize:done', () => res(order));
  document.querySelector('#dlUrl').value = 'https://itch.io/jam/test'; document.querySelector('#dlKey').value = 'DUMMY';
  document.querySelector('#dlStart').click();
}));
chk('sıra: indirme → yedek → çıkarma', seen.join(',') === 'download:done,backup:start,backup:progress,backup:done,organize', seen.join(','));
chk('yedek sürerken yedek aşaması etkin', await page.evaluate(() => window.__bkActive === true));
await W(300);
s = await page.evaluate(() => ({ where: document.querySelector('#dlBkWhere'), }) && ({
  hidden: document.querySelector('#dlBkWhere').hidden, txt: document.querySelector('#dlBkWhere').textContent,
  acts: document.querySelector('#dlBkActs').hidden,
  rb: document.querySelector('#dlRestore').className }));
chk('yedek konumu ve boyutu ekranda', !s.hidden && /-yedek/.test(s.txt) && /GB|MB/.test(s.txt) && /^Yedek:/.test(s.txt), JSON.stringify(s));
chk('"Yedekten geri yükle" düz düğme (vurgu değil)', !s.acts && /\bbtn\b/.test(s.rb) && !/btn-primary/.test(s.rb), s.rb);
chk('bittiğinde en çok bir vurgu düğmesi', (await primaries()).length <= 1, JSON.stringify(await primaries()));

// geri yükleme: onay penceresi neyin değişeceğini söyler
await page.click('#dlRestore');
await page.waitForSelector('.modal-backdrop.show');
s = await page.evaluate(() => ({ t: document.querySelector('.modal h3').textContent, b: document.querySelector('.modal p').textContent,
  ok: document.querySelector('.modal [data-ok]').textContent }));
chk('onay: başlık + kaç oyunun değişeceği + dokunulmayanlar', /geri yüklensin/.test(s.t) && /24 oyun/.test(s.b) && /değiştirilecek/.test(s.b)
  && /oylara/.test(s.b) && /İnternet gerekmez/.test(s.b) && s.ok === 'Değiştir ve yeniden aç', JSON.stringify(s));
await page.click('.modal [data-cancel]');
await W(300);
chk('vazgeç: hiçbir şey başlamaz', await page.evaluate(() => dlState !== 'running'));

const r = await page.evaluate(() => new Promise(res => {
  const ev = [];
  Bridge.on('restore:start', () => { ev.push('start'); window.__rs = { label: document.querySelector('#dlStages .stage[data-stage="backup"] b').textContent,
    cancelTxt: document.querySelector('#dlStart .btn-txt').textContent, restoreDis: document.querySelector('#dlRestore').disabled }; });
  Bridge.on('restore:done', d => ev.push('done:' + d.ok));
  Bridge.on('organize:done', () => res(ev));
  document.querySelector('#dlRestore').click();
  setTimeout(() => document.querySelector('.modal [data-ok]').click(), 300);
}));
const rs = await page.evaluate(() => window.__rs);
chk('geri yükleme → çıkarma/düzenleme', r.join(',') === 'start,done:true', r.join(','));
chk('geri yükleme sırasında aşama "Yedekten yükleniyor", ana düğme iptal, geri yükle kapalı',
  rs.label === 'Yedekten yükleniyor' && rs.cancelTxt === 'İptal' && rs.restoreDis, JSON.stringify(rs));
await W(200);
chk('bitince durum "done", aşama etiketi geri döndü', await page.evaluate(() => dlState === 'done'
  && document.querySelector('#dlStages .stage[data-stage="backup"] b').textContent === 'Yedekleniyor'));

// iptal: aynı düğme
const c = await page.evaluate(() => new Promise(res => {
  Bridge.on('restore:done', d => { if (d.cancelled) setTimeout(() => res({ d, st: dlState, ban: !document.querySelector('#dlBanner').hidden }), 50); });
  Bridge.on('restore:progress', p => { if (p.current === 3) document.querySelector('#dlStart').click(); });
  document.querySelector('#dlRestore').click();
  setTimeout(() => document.querySelector('.modal [data-ok]').click(), 300);
}));
chk('iptal: geri yükleme durur, ekran boşta + iptal şeridi', c.d.cancelled && c.st === 'idle' && c.ban, JSON.stringify(c));

// hata kodu → 7 dilde metin
for (const lang of ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja']) {
  await page.evaluate(l => setLanguage(l), lang);
  const m = await page.evaluate(() => { Bridge._emit('backup:done', { ok: false, error: 'backup_no_space' });
    return { b: document.querySelector('#dlBanner').textContent, k: t('backup_no_space'), lab: document.querySelector('label[for=dlBkKeep]').textContent }; });
  chk(`hata şeridi ${lang}: yer yok metni`, m.k && m.k !== 'backup_no_space' && m.b.includes(m.k) && m.lab.trim().length > 3, JSON.stringify(m).slice(0, 200));
}
chk('sayfa hatası yok', !errors.length, errors.join(' | '));
await browser.close();
console.log(`${P}/${P + F} passed`);
process.exit(F ? 1 : 0);
