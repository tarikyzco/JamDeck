// Sayaç: 8 yeni stil (Kontur, Bilet, Mühür, Halka, İkili, Mekanik, Fiş, Çetele) + Sunum masa görünümünde sahne efekti.
// Çalıştır: node tests/countdown_styles_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
import fs from 'fs';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1536, height: 864 } });
const errs = []; page.on('pageerror', e => errs.push(e.message));
await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
await page.waitForTimeout(1500);
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const W = ms => page.waitForTimeout(ms);
const NEW = ['kontur', 'bilet', 'muhur', 'halka', 'ikili', 'mekanik', 'fis', 'cetele'];

await page.evaluate(() => { CONFIG.effect.enabled = false; Object.assign(CONFIG.countdown, { armed: false, startAt: new Date(Date.now() - 13.3 * 3600e3).toISOString(), durationHours: 48 }); navigate('countdown'); });
await W(600);
let s = await page.evaluate(() => ({ ids: CD_STYLE_IDS.length, cards: document.querySelectorAll('.cd-style-card').length, names: [...document.querySelectorAll('.cd-style-card .cd-sn')].map(e => e.textContent.trim()) }));
chk('16 stil kartı', s.ids === 16 && s.cards === 16, s);
chk('her kartın adı çevrilmiş (anahtar görünmüyor)', s.names.every(n => n && !n.startsWith('cd_sn_')), s.names);
chk('7 dilde stil adları var', await page.evaluate(N => Object.keys(JAMDECK_I18N).length === 7 && Object.keys(JAMDECK_I18N).every(l => N.every(k => JAMDECK_I18N[l].app['cd_sn_' + k])), NEW));

for (const k of NEW) {
  await page.evaluate(k => { CONFIG.countdown.style = k; navigate('countdown'); navigate('countdownstage'); }, k); await W(700);
  const r = await page.evaluate(() => { const st = document.querySelector('#cdStage'), dg = st.querySelector('.cd-digits'), a = st.getBoundingClientRect(), c = dg.getBoundingClientRect();
    return { cls: st.className, txt: dg.dataset.v, inside: c.left >= a.left - 1 && c.right <= a.right + 1 && c.top >= a.top && c.bottom <= a.bottom, w: Math.round(c.width), h: Math.round(c.height),
      foot: st.querySelector('.cd-foot').getBoundingClientRect().top >= c.bottom - 1 }; });
  chk(`${k}: sahneye sığıyor, alt cetvele binmiyor`, r.cls.includes('cd-style-' + k) && r.inside && r.foot && r.w > 200 && r.h > 60 && /^\d\d:\d\d:\d\d$/.test(r.txt), r);
}
// stil-özel yapı
const struct = async (k, fn) => { await page.evaluate(k => { CONFIG.countdown.style = k; navigate('countdown'); navigate('countdownstage'); }, k); await W(500); return page.evaluate(fn); };
chk('bilet: üç koçan, birim adlarıyla', await struct('bilet', () => document.querySelectorAll('#cdStage .cd-tk').length === 3 && [...document.querySelectorAll('#cdStage .cd-tk .cd-u')].every(u => u.textContent.trim())));
chk('halka: saniye halkası kalan saniyeyi gösterir', await struct('halka', () => { const c = [...document.querySelectorAll('#cdStage .cd-rg')].pop(); const v = +c.querySelector('.cd-n').textContent; return Math.abs(parseFloat(c.querySelector('.v').getAttribute('stroke-dasharray')) - v / 60 * 100) < 0.2; }));
chk('ikili: noktalar rakamın ikilik karşılığı', await struct('ikili', () => [...document.querySelectorAll('#cdStage .cd-bn')].every(c => { const on = [...c.querySelectorAll('i')].map(i => i.classList.contains('on') ? 1 : 0); return on[0] * 8 + on[1] * 4 + on[2] * 2 + on[3] === +c.querySelector('b').textContent; })));
chk('çetele: 48 saat = 48 kutu, 13 geçmiş + 1 şimdiki', await struct('cetele', () => { const t = document.querySelector('#cdStage .cd-tally'); return t.children.length === 48 && t.querySelectorAll('.x').length === 13 && t.querySelectorAll('.now').length === 1 && getComputedStyle(t).display === 'grid'; }));
chk('çetele kutuları başka stilde görünmez', await struct('pusula', () => getComputedStyle(document.querySelector('#cdStage .cd-tally')).display === 'none'));
chk('mekanik: değişen hane yuvarlanır', await (async () => { await struct('mekanik', () => 1); await W(1300); return page.evaluate(() => document.querySelectorAll('#cdStage .cd-od').length === 6 && document.querySelectorAll('#cdStage .cd-od.roll').length >= 1); })());
// OBS saydam plakası yeni stillerde de düz rakam
await page.evaluate(() => { CONFIG.countdown.style = 'bilet'; navigate('countdown'); cdPvMode = 'obs'; cdPvRender(); }); await W(400);
chk('OBS plakasında yapılı stil düz rakama düşer', await page.evaluate(() => { const p = document.querySelector('#cdPv .cd-plate'); return !!p && !p.querySelector('.cd-tk') && p.querySelectorAll('.cd-digits .cd-d').length === 6; }));
await page.evaluate(() => { cdPvMode = 'stage'; CONFIG.countdown.style = 'pusula'; });
// tarayıcı/OBS sayfası aynı stilleri taşır
const py = fs.readFileSync(path.resolve(d, '../backend/countdown_page.py'), 'utf8');
chk('tarayıcı sayaç sayfası 16 stili ve kurallarını taşır', NEW.every(k => py.includes('"' + k + '"')) && ['.cd-tk{', '.cd-st{', '.cd-rg{', '.cd-bn{', '.cd-od{', '.cd-style-fis', '.cd-tally{'].every(x => py.includes(x)));

// Sunum: masa görünümünde de sahne efekti
await page.evaluate(() => { CONFIG.effect.enabled = true; CONFIG.effect.name = 'snow'; navigate('launcher'); }); await W(1500);
const fx = await page.evaluate(() => { const c = document.querySelector('#llFx'); const x = c.getContext('2d'); const dt = x.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < dt.length; i += 4) if (dt[i]) n++;
  return { n, disp: getComputedStyle(c).display, staged: document.body.classList.contains('ll-staged'), ctl: !!STAGE_FX.ctl }; });
chk('Sunum masa görünümünde efekt oynuyor', fx.n > 50 && fx.disp === 'block' && !fx.staged && fx.ctl, fx);
await page.screenshot({ path: path.resolve(d, '../scratch/ll-desk-fx.png') });
await page.evaluate(() => { CONFIG.effect.enabled = false; navigate('setup'); navigate('launcher'); }); await W(400);
chk('efekt kapalıysa Sunum\'da çalışmaz', await page.evaluate(() => !STAGE_FX.ctl));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
