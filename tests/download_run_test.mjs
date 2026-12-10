// İndir ekranı "Bu indirme" listesi: gerçek itch-dl çıktı biçiminden üretilen olaylarla (backend
// ItchProgressParser — tests/download_progress_test.py aynı dökümü üretir) sıra numaraları, üst
// sayaç, konsol temizliği ve Konsol başlığının odak halkası. Ağ/itch.io anahtarı yok.
// Çalıştır: node tests/download_run_test.mjs
import { chromium } from 'playwright';
import { spawnSync } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
const P = []; const chk = (n, ok, x = '') => { P.push(ok); console.log((ok ? 'PASS  ' : 'FAIL  ') + n + (x ? ' — ' + x : '')); };

const dump = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'jd_dlrun_')), 'events.json');
const py = spawnSync('python', ['tests/download_progress_test.py'], { cwd: repo, env: { ...process.env, JD_DLP_DUMP: dump }, encoding: 'utf-8' });
chk('ayrıştırıcı testi + olay dökümü', py.status === 0 && fs.existsSync(dump), (py.stdout || '').split('\n').filter(l => l.startsWith('FAIL')).join(' | '));
const EV = JSON.parse(fs.readFileSync(dump, 'utf-8'));

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = []; page.on('pageerror', e => errors.push(e.message));
await page.goto(pathToFileURL(path.join(repo, 'frontend', 'index.html')).href);
await page.waitForFunction(() => typeof Bridge !== 'undefined' && Bridge && document.querySelector('#screen-setup'), null, { timeout: 15000 });
await page.waitForTimeout(600);
await page.evaluate(() => { setLanguage('tr'); navigate('download'); });
await page.waitForTimeout(300);

async function play(events, finish) {
  await page.evaluate(([evs, finish]) => {
    Bridge.startDownload = () => {
      const emit = window.JamDeck.emit;
      evs.forEach(([k, p]) => emit(k, p));
      if (finish) emit('download:done', finish);
      return Promise.resolve({ ok: true });
    };
    document.querySelector('#dlUrl').value = 'https://itch.io/jam/test-jam';
    document.querySelector('#dlStart').click();
  }, [events, finish]);
  await page.waitForTimeout(300);
}
const rows = () => page.$$eval('#dlList .dl-row', rs => rs.map(r => ({ no: r.querySelector('.no').textContent.trim(),
  name: r.querySelector('.ad b').textContent.trim(), cls: r.className.replace('dl-row', '').trim() })));

// 1) ilk koşu (indirme sürerken: son oyun iniyor)
await play(EV.run1, null);
let r = await rows();
const nos = r.map(x => x.no);
chk('satır sayısı = iş sayısı (4)', r.length === 4, JSON.stringify(r));
chk('numaralar benzersiz 01..04', [...nos].sort().join() === '01,02,03,04', nos.join());
chk('en yeni üstte (04 iniyor)', r[0].no === '04' && r[0].cls === 'down', JSON.stringify(r[0]));
chk('atlanan oyun "zaten var" durumunda', r.find(x => x.no === '01')?.cls === 'skip', JSON.stringify(r));
chk('indirme hatası yazılan oyun "indi" değil hata satırı (03)', r.find(x => x.no === '03')?.cls === 'err' && r.find(x => x.no === '02')?.cls === 'ok', JSON.stringify(r));
chk('biten oyunlar numarasını korur', r.find(x => x.no === '02')?.name.startsWith('bloodlines') && r.find(x => x.no === '03')?.name.startsWith('pixabros'));
const cur = await page.$eval('#dlCur', e => e.textContent.trim()), tot = await page.$eval('#dlTot', e => e.textContent.trim());
chk('üst sayaç = inen satırın numarası', cur === '4' && tot === '4', `${cur} / ${tot}`);
const consoleTxt = await page.$eval('#homeConsole', e => e.textContent);
chk('konsolda ESC[A artığı yok', !consoleTxt.includes('[A') && !/[\u0000-\u0008\u001b]/.test(consoleTxt));
const bars = await page.$$eval('#homeConsole .ln[data-prog]', ls => ls.map(l => l.dataset.prog));
chk('her ilerleme çubuğu tek satır (yerinde güncellenir)', bars.length > 0 && new Set(bars).size === bars.length, `${bars.length} çubuk satırı`);
chk('upload 111 çubuğu tek satır, son değer (100%)', (await page.$$eval('#homeConsole .ln[data-prog*="upload/111"]', ls => ls.map(l => l.textContent))).every(t => t.includes('100%')));

// isteğe bağlı görsel kanıt: JD_DLR_SHOT=<dosya.png> (konsol açık, indirme sürerken)
if (process.env.JD_DLR_SHOT) {
  const was = await page.evaluate(() => { const d = document.querySelector('#dlConsoleBox'), w = d && d.open; if (d) d.open = true; return w; });
  await page.waitForTimeout(150);
  await page.screenshot({ path: process.env.JD_DLR_SHOT });
  await page.evaluate(w => { const d = document.querySelector('#dlConsoleBox'); if (d) d.open = w; }, was);
}

// 2) bitti → sonra yeniden dene: liste sıfırlanır, atlananlar 01..03, iner 04
await page.evaluate(() => window.JamDeck.emit('download:done', { ok: false }));
await page.waitForTimeout(150);
await play(EV.run2, null);
r = await rows();
chk('yeniden deneme: 4 satır, tekrar yok', r.length === 4 && new Set(r.map(x => x.no)).size === 4, JSON.stringify(r));
chk('yeniden deneme: 01–03 atlandı, 04 iniyor', r.filter(x => x.cls === 'skip').length === 3 && r[0].no === '04' && r[0].cls === 'down');
const meta = await page.$eval('#dlListMeta', e => e.textContent.trim());
chk('liste başlığı sayacı tutarlı (3 / 4)', meta === '3 / 4', meta);
const skipTxt = await page.$eval('#dlList .dl-row.skip .st', e => e.textContent.trim());
chk('atlanan satır metni çevrilmiş', skipTxt && !skipTxt.includes('dl_row_skip'), skipTxt);

// 3) Konsol başlığı: fare tıklaması odak/halka bırakmaz; klavye odağında ince halka
const wasOpen = await page.$eval('#dlConsoleBox', d => d.open);
await page.click('#dlConsoleBox summary');
await page.waitForTimeout(100);
const st = await page.evaluate(() => { const s = document.querySelector('#dlConsoleBox summary');
  return { open: document.querySelector('#dlConsoleBox').open, focused: document.activeElement === s,
    fv: s.matches(':focus-visible'), outline: getComputedStyle(s).outlineStyle }; });
chk('tıklama konsolu açıp kapatır', st.open === !wasOpen);
chk('tıklama sonrası odak halkası yok', !st.fv && st.outline === 'none', JSON.stringify(st));
await page.evaluate(() => document.querySelector('#dlConsoleBox summary').focus({ focusVisible: true }));
await page.keyboard.press('Shift+Tab'); await page.keyboard.press('Tab');
const kb = await page.evaluate(() => { const s = document.querySelector('#dlConsoleBox summary'), cs = getComputedStyle(s);
  return { active: document.activeElement === s, style: cs.outlineStyle, w: parseFloat(cs.outlineWidth) }; });
chk('klavye odağında ince halka', kb.active && kb.style === 'solid' && kb.w > 0 && kb.w <= 2, JSON.stringify(kb));

chk('sayfa hatası yok', errors.length === 0, errors.join(' | '));
await browser.close();
console.log(`\n${P.filter(Boolean).length}/${P.length} passed`);
process.exit(P.every(Boolean) ? 0 : 1);
