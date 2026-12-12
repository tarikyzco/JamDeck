// Sahne açılış kartı: ilk oyun, "Sunumları başlat"a basılana dek seyirciye gösterilmez.
// Çalıştır: node tests/stage_preshow_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
const errs = []; page.on('pageerror', e => errs.push(e.message));
await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
await page.waitForTimeout(1200);
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const W = ms => page.waitForTimeout(ms);
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => GAMES.length > 5);
await page.evaluate(() => { LL.presented.clear(); LL.begun = false; llSelect(GAMES[0].id); llSetStaged(true); }); await W(500);
const card = () => page.evaluate(() => { const c = document.querySelector('.ll-inter-card'); return { txt: c.textContent, pre: !!c.querySelector('.li-pre'), begin: !!c.querySelector('#llInterBegin'), start: !!c.querySelector('#llInterStart'),
  no: !!c.querySelector('.li-no'), art: !!c.querySelector('.li-art'), go: c.querySelectorAll('.li-go').length, name0: GAMES[0].game, name1: GAMES[1].game,
  over: document.documentElement.scrollWidth > innerWidth || document.documentElement.scrollHeight > innerHeight }; });
let s = await card();
chk('açılış kartı görünür, tek ana düğme "Sunumları başlat"', s.pre && s.begin && !s.start && s.go === 1, s);
chk('ilk oyunun adı, numarası ve kapağı sahnede yok', !s.txt.includes(s.name0) && !s.no && !s.art, s.txt);
chk('bekleme yazısı var', s.txt.includes(await page.evaluate(() => t('ll_pre_title'))));
chk('taşma yok', !s.over);
// ←/→ ile gezinmek de oyunu açığa çıkarmaz
await page.keyboard.press('ArrowRight'); await W(300);
s = await card();
chk('ok tuşuyla gezinince de oyun adı görünmez', s.pre && !s.txt.includes(s.name0) && !s.txt.includes(s.name1), s.txt);
await page.evaluate(() => llSelect(GAMES[0].id)); await W(200);
// logo varsa büyük logo
await page.evaluate(() => { CONFIG.jam.logo = 'data:image/svg+xml;utf8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"><rect width="400" height="200" fill="red"/></svg>'); renderInterlude(GAMES[0]); }); await W(300);
const lg = await page.evaluate(() => { const i = document.querySelector('.li-pre-logo'); return i ? i.getBoundingClientRect().height : 0; });
chk('jam logosu büyük görünür', lg > 300, lg);
chk('logo yazının sağında', await page.evaluate(() => document.querySelector('.li-pre-logo').getBoundingClientRect().left > document.querySelector('.li-pre .li-name').getBoundingClientRect().right - 5));
await page.screenshot({ path: path.resolve(d, '../scratch/pre-logo.png') });
// başlat → ilk oyun kartı
await page.click('#llInterBegin'); await W(400);
s = await card();
chk('"Sunumları başlat"tan sonra ilk oyun kartı gelir', !s.pre && s.start && s.no && s.txt.includes(s.name0), s);
// sahneden çıkıp girince açılışa dönmez
await page.evaluate(() => { llSetStaged(false); }); await W(200); await page.evaluate(() => llSetStaged(true)); await W(300);
chk('sahneye yeniden girince açılış kartı tekrarlanmaz', !(await card()).pre);
// gösteriyi sıfırla → açılış geri gelir
await page.evaluate(() => { llClearPresented(); renderInterlude(GAMES[0]); }); await W(300);
chk('sunum sıfırlanınca açılış kartı geri gelir', (await card()).pre);
// bir oyun sunulduysa (ör. masadan başlatıldı) açılış kartı çıkmaz
await page.evaluate(() => { LL.presented.add(GAMES[0].id); llSelect(GAMES[1].id); renderInterlude(GAMES[1]); }); await W(300);
chk('oyun sunulmuşsa açılış kartı yok', !(await card()).pre);
chk('7 dilde metinler var', await page.evaluate(() => ['tr','en','fr','de','es','pt','ja'].every(l => ['ll_pre_title','ll_pre_sub','ll_pre_sub_vote','ll_pre_begin'].every(k => JAMDECK_I18N[l].app[k]))));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
