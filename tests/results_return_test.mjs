// Sonuç spoiler kapısı: tam ekrandan (ESC / ✕) dönüşte TEKRAR sorulmaz; başka ekrandan
// gelişte (kaza koruması) yine sorulur. Uçtan uca testte bulundu.
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const P = []; const chk = (n, ok, x = '') => { P.push(ok); console.log((ok ? 'PASS  ' : 'FAIL  ') + n + (x ? ' — ' + x : '')); };
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1400, height: 900 } });
const errs = []; p.on('pageerror', e => errs.push(String(e)));
await p.goto(pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href); await p.waitForTimeout(1200);
await p.evaluate(async () => { await Bridge.startVoting(); GAMES = await Bridge.scanGames(); LAST_RESULTS = await Bridge.getResults(); navigate('results'); });
await p.waitForTimeout(600);
chk('ilk girişte kapı var', !!(await p.$('#resStage .res-gate')));
await p.click('#rgAll'); await p.waitForTimeout(400);
await p.click('#resFull'); await p.waitForTimeout(400);
chk('tam ekran sonuç açıldı', await p.evaluate(() => currentScreen) === 'resultstage');
await p.keyboard.press('Escape'); await p.waitForTimeout(500);
chk('ESC ile dönüşte kapı YOK, sonuçlar açık', !(await p.$('#resStage .res-gate')) && !!(await p.$('#resStage .podium')));
await p.click('#resFull'); await p.waitForTimeout(400);
await p.click('#resStageExit'); await p.waitForTimeout(500);
chk('✕ ile dönüşte kapı YOK', !(await p.$('#resStage .res-gate')) && !!(await p.$('#resStage .podium')));
await p.evaluate(() => navigate('voting')); await p.waitForTimeout(300);
await p.evaluate(() => navigate('results')); await p.waitForTimeout(500);
chk('başka ekrandan gelişte kapı YİNE var (kaza koruması)', !!(await p.$('#resStage .res-gate')));
chk('sayfa hatası yok', errs.length === 0, errs.join(' | '));
await b.close();
console.log(`\n${P.filter(Boolean).length}/${P.length} passed`);
process.exit(P.every(Boolean) ? 0 : 1);
