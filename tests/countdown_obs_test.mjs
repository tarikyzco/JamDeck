import { chromium } from 'playwright';
import { execSync } from 'child_process';
import { fileURLToPath } from 'url';
import http from 'http';
import path from 'path';
import fs from 'fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, '..');
const htmlPath = path.join(__dirname, '_cd.html');

// countdown_page.py içindeki PAGE'i ve gerçek sunucunun CSP başlığını al (CSP altında çalışmalı)
execSync(`python -c "from backend.countdown_page import PAGE, PAGE_CSP; open(r'${htmlPath}','w',encoding='utf-8').write(PAGE); open(r'${htmlPath}.csp','w',encoding='utf-8').write(PAGE_CSP)"`, { cwd: root });
const HTML = fs.readFileSync(htmlPath, 'utf-8');
const CSP = fs.readFileSync(htmlPath + '.csp', 'utf-8');
fs.unlinkSync(htmlPath); fs.unlinkSync(htmlPath + '.csp');

const CFG = {
  countdown: { startAt: new Date(Date.now() + 3600e3).toISOString(), durationHours: 48, style: "neon" },
  jam: { name: "Demo", logo: null, language: "tr" },
  theme: { colors: { bg:"#050a14", bg2:"#080e1c", surface:"#0f1629", surface2:"#141d33", border:"#1e293b", accent:"#00f2ff", accent2:"#0062ff", text:"#ffffff", textMuted:"#94a3b8", error:"#ff1744" } },
  effect: { name: "confetti", intensity: 120, enabled: true },
  cdtext: { pre:"BAŞLAMASINA", main:"KALAN SÜRE", done:"SÜRE DOLDU", empty:"" }
};

// gerçek HTTP sunucusu (file:// fetch kısıtını aşar)
const server = http.createServer((req, res) => {
  const p = req.url.split('?')[0];
  if (p === '/config.json') { res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify(CFG)); }
  else { res.writeHead(200, {'Content-Type':'text/html; charset=utf-8', 'Content-Security-Policy': CSP}); res.end(HTML); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const log = [];
const step = (n, ok, x='') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`);
const browser = await chromium.launch();
const errors = [];

async function openPage(transparent){
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.addInitScript(() => document.addEventListener('securitypolicyviolation',
    e => console.error('CSPV ' + e.violatedDirective + ' ' + (e.blockedURI || 'inline'))));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  await page.goto(base + (transparent ? '/?transparent=1' : '/'));
  await page.waitForTimeout(700);
  return page;
}

// ── normal mod ──
let page = await openPage(false);
const fx = await page.$eval('#fx', el => ({ cw: el.clientWidth, bw: el.width, disp: getComputedStyle(el).display }));
step('effect canvas sized by controller (width set)', fx.cw > 0 && fx.bw > 800 && fx.disp !== 'none', JSON.stringify(fx));
// birim etiketleri (saat/dakika/saniye) #digits içinde: yalnız rakam ve ayırıcıları oku
const digitsTxt = await page.$eval('#digits', el => { const c = el.cloneNode(true); c.querySelectorAll('.cd-u').forEach(u => u.remove()); return c.textContent.replace(/\s/g,''); });
step('digits show a countdown value', /\d\d:\d\d:\d\d/.test(digitsTxt), digitsTxt);
// Pusula ölçeği: --t-clock = clamp(110px, 15vw, 300px) → 1400w'de ~210px (eski ~182px tavanının üstünde)
const fpx = await page.$eval('#digits', el => parseFloat(getComputedStyle(el).fontSize));
step('digits sized to stage scale (past old ~182px cap on 1400w)', fpx > 200, `fontSize=${Math.round(fpx)}px`);
const digitsW = await page.$eval('#digits', el => el.scrollWidth);
step('digits span most of the screen width (with side margin)', digitsW > 1400 * 0.6 && digitsW <= 1400 * 0.92, `w=${digitsW}`);
const st = await page.$eval('#stage', el => ({ cls: el.className, units: el.querySelectorAll('.cd-u').length,
  font: getComputedStyle(el.querySelector('.cd-n')).fontFamily }));
step('removed style "neon" falls back to Pusula with unit labels', /cd-style-pusula/.test(st.cls) && st.units === 3, JSON.stringify(st));
step('Pusula digits use Alfa Slab One', /Alfa Slab One/.test(st.font), st.font);
const bg = await page.evaluate(() => [getComputedStyle(document.body).backgroundColor, getComputedStyle(document.documentElement).getPropertyValue('--stage-bg').trim()]);
// tema zemini koyu (#050a14) → koyu sahne: vurgu %30 + karbon, düz hex (color-mix yok)
step('dark stage background derived as plain hex', /^#[0-9a-f]{6}$/.test(bg[1]) && bg[1] !== '#00f2ff', JSON.stringify(bg));
await page.close();

// ── kayıtlı eski "tabela" kimliği bozulmaz ──
CFG.countdown.style = 'tabela';
page = await openPage(false);
const tab = await page.$eval('#stage', el => el.className);
step('saved style id "tabela" still renders (as Pusula)', /cd-style-pusula/.test(tab), tab);
await page.close();
CFG.countdown.style = 'pixel';
page = await openPage(false);
const pix = await page.$eval('#stage', el => [el.className, el.querySelectorAll('.cd-px').length]);
step('other styles keep their id and character (pixel grid)', /cd-style-pixel/.test(pix[0]) && pix[1] >= 8, JSON.stringify(pix));
await page.close();
CFG.countdown.style = 'neon';

// ── CSP: logolar + arka plan görseli (data: URL, style="background-image…") çalışır
const PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
Object.assign(CFG.countdown, { style: 'pusula', background: PNG, logoLeft: PNG, logoRight: PNG });
page = await openPage(false);
const media = await page.evaluate(() => ({ bg: getComputedStyle(document.querySelector('.cd-bg') || document.body).backgroundImage,
  imgs: [...document.querySelectorAll('.cd-side img')].map(i => i.complete && i.naturalWidth > 0) }));
step('CSP altında arka plan görseli + logolar yüklenir', /data:image\/png/.test(media.bg) && media.imgs.length === 2 && media.imgs.every(Boolean), JSON.stringify(media).slice(0, 160));
step('CSP: betik özetli, eval/dış kaynak yok', /script-src [^;]*'sha256-/.test(CSP) && !/unsafe-eval|https?:/.test(CSP) && /default-src 'none'/.test(CSP), CSP.slice(0, 90));
await page.close();
Object.assign(CFG.countdown, { style: 'neon', background: null, logoLeft: null, logoRight: null });

// ── şeffaf (OBS overlay) mod: efekt kapalı, sol-alt plaka ──
page = await openPage(true);
const fxT = await page.$eval('#fx', el => getComputedStyle(el).display);
step('transparent mode hides effect canvas', fxT === 'none', `display=${fxT}`);
const plate = await page.evaluate(() => { const p = document.querySelector('.cd-plate'); const d = document.getElementById('digits');
  return p && d ? { body: getComputedStyle(document.body).backgroundColor, txt: d.textContent.replace(/\s/g,''), b: p.getBoundingClientRect().bottom, l: p.getBoundingClientRect().left } : null; });
step('transparent mode shows bottom-left plate over a clear page', !!plate && /\d\d:\d\d:\d\d/.test(plate.txt) && plate.body === 'rgba(0, 0, 0, 0)' && plate.l < 100 && plate.b > 800, JSON.stringify(plate));
await page.close();

await browser.close();
server.close();

console.log('\n' + log.join('\n'));
console.log('\nConsole errors: ' + (errors.length ? '\n  ' + errors.join('\n  ') : 'none'));
const failed = log.filter(l => l.startsWith('FAIL')).length;
console.log(`\n${failed || errors.length ? 'FAILED ' + (failed+errors.length) : 'ALL PASSED'} (${log.length} checks)`);
process.exit(failed || errors.length ? 1 : 0);
