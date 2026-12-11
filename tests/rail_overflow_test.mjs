// Sol ray kaydırma çubuğu çıkarmamalı: görünmeyen ipucu (::after) rayı taşırıyordu (125% ölçekte görünür oluyordu).
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const log = [];
for (const [w, h, s] of [[1536, 864, 1.25], [1920, 1080, 1], [1280, 720, 1.5]]) {
  const page = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: s });
  await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
  await page.waitForTimeout(1500);
  for (const mini of [false, true]) {
    const r = await page.evaluate(m => { document.body.classList.toggle('rail-mini', m); const r = document.querySelector('.rail');
      return { sh: r.scrollHeight, ch: r.clientHeight, sw: r.scrollWidth, cw: r.clientWidth, ov: getComputedStyle(r).overflowY }; }, mini);
    const ok = r.ov === 'visible' || (r.sh <= r.ch && r.sw <= r.cw);
    log.push(`${ok ? 'PASS' : 'FAIL'}  rail has no overflow at ${w}x${h}@${s}${mini ? ' (mini)' : ''} — ${JSON.stringify(r)}`);
  }
  await page.close();
}
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
