// Ayrı sayaç penceresi sayfası (?win=…): tam ekran düğmesi yalnız fare oynayınca; F11/çift tık/düğme isteği yollar.
// Çalıştır: node tests/countdown_window_test.mjs
import { chromium } from 'playwright';
import { fileURLToPath } from 'url';
import path from 'path';
import { spawn } from 'child_process';
const d = path.dirname(fileURLToPath(import.meta.url));
const py = spawn('python', ['-c', `
import sys,time,json
sys.path.insert(0, r'${path.resolve(d, '..')}')
from backend.countdown_page import start_countdown_server
hits=[]
def act(name,key):
    hits.append([name,key]); open(r'${path.resolve(d, '../scratch/cdwin_hits.json')}','w').write(json.dumps(hits)); return key=='tok'
st={"countdown":{"startAt":"2020-01-01T00:00","durationHours":999999,"startMs":1577836800000,"serverNow":int(time.time()*1000),"tzOffsetMin":0,"style":"pusula"},"jam":{"name":"Test Jam","language":"tr"},"theme":{"colors":{},"mode":"dark"},"effect":{"enabled":False},"cdtext":{}}
h,p=start_countdown_server(lambda: st, port=0, on_action=act)
print(p, flush=True)
time.sleep(60)
`], { stdio: ['ignore', 'pipe', 'inherit'] });
const port = await new Promise(r => py.stdout.once('data', b => r(String(b).trim())));
const fs = await import('fs');
const hitsFile = path.resolve(d, '../scratch/cdwin_hits.json'); try { fs.unlinkSync(hitsFile); } catch (e) {}
const hits = () => { try { return JSON.parse(fs.readFileSync(hitsFile, 'utf8')); } catch (e) { return []; } };
const b = await chromium.launch();
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const errs = [];
try {
  const page = await b.newPage({ viewport: { width: 1280, height: 720 } });
  page.on('pageerror', e => errs.push(e.message)); page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto(`http://127.0.0.1:${port}/?win=tok`); await page.waitForSelector('#stage .cd-digits .cd-d');
  const op = () => page.evaluate(() => ({ o: +getComputedStyle(document.getElementById('fsBtn')).opacity, pe: getComputedStyle(document.getElementById('fsBtn')).pointerEvents, hid: document.getElementById('fsBtn').hidden }));
  let s = await op();
  chk('düğme başta görünmez', s.o === 0 && s.pe === 'none' && !s.hid, s);
  await page.mouse.move(300, 300); await page.mouse.move(340, 320); await page.waitForTimeout(450);
  s = await op();
  chk('fare oynayınca düğme çıkar', s.o > 0.8 && s.pe === 'auto', s);
  await page.screenshot({ path: path.resolve(d, '../scratch/cdwin.png') });
  await page.click('#fsBtn'); await page.waitForTimeout(300);
  chk('düğme tam ekran isteği yollar (anahtarla)', JSON.stringify(hits()) === JSON.stringify([['fullscreen', 'tok']]), hits());
  await page.keyboard.press('F11'); await page.waitForTimeout(300);
  chk('F11 tam ekran isteği yollar', hits().length === 2 && hits()[1][0] === 'fullscreen', hits());
  await page.keyboard.press('Escape'); await page.waitForTimeout(300);
  chk('Esc çıkış isteği yollar', hits().length === 3 && hits()[2][0] === 'exitfullscreen', hits());
  await page.waitForTimeout(2700);
  s = await op();
  chk('fare durunca düğme ve imleç gizlenir', s.o === 0 && await page.evaluate(() => getComputedStyle(document.body).cursor === 'none'), s);
  // tarayıcı/OBS adresinde (win yok) düğme hiç yok, F11 istek yollamaz
  const p2 = await b.newPage(); await p2.goto(`http://127.0.0.1:${port}/`); await p2.waitForSelector('#stage');
  await p2.mouse.move(200, 200); await p2.mouse.move(260, 260); await p2.keyboard.press('F11'); await p2.waitForTimeout(400);
  chk('normal sayfada düğme yok, istek yok', await p2.evaluate(() => document.getElementById('fsBtn').hidden) && hits().length === 3, hits());
  chk('konsol/CSP hatası yok', errs.length === 0, errs);
} finally { await b.close(); py.kill(); }
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
