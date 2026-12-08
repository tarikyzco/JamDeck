// Sonuç PNG'si jam temasının renkleriyle mi çıkıyor? (uçtan uca testte varsayılan mavi çıkıyordu)
// Ember (turuncu) tema → dışa aktarılan görselde turuncu vurgu olmalı, Frostbite camgöbeği olmamalı.
import { chromium } from 'playwright';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const P = []; const chk = (n, ok, x = '') => { P.push(ok); console.log((ok ? 'PASS  ' : 'FAIL  ') + n + (x ? ' — ' + x : '')); };
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1400, height: 900 } });
const errs = []; p.on('pageerror', e => errs.push(String(e)));
await p.goto(pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href); await p.waitForTimeout(1200);
const r = await p.evaluate(async () => {
  CONFIG.theme.preset = 'ember'; CONFIG.theme.colors = { ...THEME_PRESETS.ember.colors }; applyConfig(CONFIG);
  await Bridge.startVoting(); GAMES = await Bridge.scanGames(); LAST_RESULTS = await Bridge.getResults();
  navigate('results'); await new Promise(r => setTimeout(r, 600));
  const all = document.getElementById('rgAll'); if (all) all.click();
  await new Promise(r => setTimeout(r, 600));
  const url = await domToPng(document.getElementById('resStage'), 1);
  const img = new Image(); await new Promise(res => { img.onload = res; img.src = url; });
  const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
  const x = c.getContext('2d'); x.drawImage(img, 0, 0);
  const d = x.getImageData(0, 0, c.width, c.height).data;
  let orange = 0, cyan = 0;
  for (let i = 0; i < d.length; i += 16) {
    const R = d[i], G = d[i + 1], B = d[i + 2];
    if (R > 200 && G > 70 && G < 150 && B < 90) orange++;
    if (R < 60 && G > 200 && B > 200) cyan++;
  }
  return { w: c.width, h: c.height, orange, cyan, accent: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() };
});
chk('PNG üretildi', r.w > 100 && r.h > 100, `${r.w}×${r.h}`);
chk('jam teması (Ember turuncu) görselde', r.orange > 20 /* sonuç ekranında puan rozetleri artık yok: turuncu yalnız kenarlık/zeminde */, `turuncu=${r.orange} (accent ${r.accent})`);
// not: jüri grubu rengi temadan bağımsız camgöbeğidir → camgöbeği sayısı ölçüt değil
chk('sayfa hatası yok', errs.length === 0, errs.join(' | '));
await b.close();
console.log(`\n${P.filter(Boolean).length}/${P.length} passed`);
process.exit(P.every(Boolean) ? 0 : 1);
