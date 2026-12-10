import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const htmlPath = path.resolve(__dirname, '../frontend/index.html');
const url = pathToFileURL(htmlPath).href;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });

const errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));

await page.goto(url);
await page.waitForTimeout(1500); // pywebview-detection timeout + init

const log = [];
const step = (name, ok, extra='') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? ' — ' + extra : ''}`);

// 1. nav item present
const navGuide = await page.$('.nav-item[data-nav="guide"]');
step('sidebar has Guide nav item', !!navGuide);

// 2. navigate to guide
await page.evaluate(() => navigate('guide'));
await page.waitForTimeout(400);
const active = await page.$eval('#screen-guide', el => el.classList.contains('active')).catch(()=>false);
step('guide screen activates', active);

// 3. afişin metni: başlık alanları + 5 numaralı kural, hepsi yerinde düzenlenir
const emVal = await page.$eval('[data-gkey="poster_em"]', el => el.value).catch(()=>'');
step('headline field = .exe veya web', /\.exe veya web/i.test(emVal), `"${emVal}"`);
step('no legacy name.txt / zip-tree content', !/name\.txt/i.test(await page.content()));
const rows = await page.$$('.gd-rules .gd-row');
step('5 numbered rules rendered', rows.length === 5, `count=${rows.length}`);
const fields = await page.$$('#guideContent [data-gkey]');
step('13 editable fields (3 heading + 5×2 rules)', fields.length === 13, `count=${fields.length}`);
step('no separate edit mode button', !(await page.$('#guideEditBtn')));

// 4. önizleme = indirilen afişin kendisi (satır içi SVG, aynı düzen)
const svgTxt = await page.$eval('#gdSheet svg', el => el.textContent).catch(()=>'');
step('poster preview is the inline SVG', svgTxt.length > 0);
step('poster shows .exe veya web', /\.exe veya web/i.test(svgTxt));
step('poster lists all 5 rules', await page.evaluate(() => GD_RULES.every(([k]) => document.querySelector('#gdSheet svg').textContent.includes(gplain(k)))));
const inBox = await page.evaluate(() => guidePosterLayout().texts.every(x => x.x >= 0 && x.y > 0 && x.y < 1920));
step('poster text stays inside 1080×1920', inBox);

// 4b. yerinde düzenleme: yazınca afiş anında değişir, override kaydedilir; boşaltınca varsayılana döner
step('reset hidden while nothing is customised', await page.$eval('#guideReset', el => el.hidden));
await page.fill('[data-gkey="tip2_t"]', 'Tek ZIP dosyası');
await page.waitForTimeout(100);
step('typing updates the poster live', (await page.$eval('#gdSheet svg', el => el.textContent)).includes('Tek ZIP dosyası'));
step('override stored in CONFIG.guide', await page.evaluate(() => CONFIG.guide.tip2_t === 'Tek ZIP dosyası'));
step('reset button appears', !(await page.$eval('#guideReset', el => el.hidden)));
await page.fill('[data-gkey="tip2_t"]', '');
await page.waitForTimeout(100);
step('clearing a field restores the default', await page.evaluate(() => !('tip2_t' in CONFIG.guide) && document.querySelector('#gdSheet svg').textContent.includes(gDefPlain('tip2_t'))));
await page.$eval('[data-gkey="tip2_t"]', el => el.blur());
step('emptied field shows the default again after blur', await page.$eval('[data-gkey="tip2_t"]', el => el.value.length > 0));
// uzun metin afişi taşırmaz
await page.fill('[data-gkey="poster_em"]', 'Windows için tek bir zip arşivi veya tarayıcıda çalışan HTML5 sürümü yükleyin lütfen');
await page.fill('[data-gkey="tip1_s"]', 'x '.repeat(400));
await page.waitForTimeout(100);
const longOk = await page.evaluate(() => { const L = guidePosterLayout(); const c = document.createElement('canvas').getContext('2d');
  return L.texts.every(x => { c.font = `${x.weight} ${x.size}px ${x.fam}`; return x.x + c.measureText(x.str).width <= 1080 - 60 && x.y < 1920; }); });
step('long custom text stays inside the poster', longOk);
await page.fill('[data-gkey="poster_em"]', ''); await page.fill('[data-gkey="tip1_s"]', '');
await page.waitForTimeout(100);

// 5. poster builder returns SVG
const posterOk = await page.evaluate(() => {
  const s = buildGuidePoster();
  return typeof s === 'string' && s.startsWith('<svg') && s.includes('</svg>');
});
step('buildGuidePoster() returns SVG', posterOk);

// 6. SVG -> PNG renders in canvas (the real export path, headless Chromium)
const pngOk = await page.evaluate(async () => {
  const png = await svgToPng(buildGuidePoster(), 1080, 1920);
  return typeof png === 'string' && png.startsWith('data:image/png;base64,') && png.length > 5000;
}).catch(e => { return 'ERR:' + e.message; });
step('svgToPng() produces PNG dataURL', pngOk === true, String(pngOk));

// 7. export button triggers a download
let dl = null;
page.on('download', d => { dl = d.suggestedFilename(); });
await page.click('#guideExport');
await page.waitForTimeout(800);
step('export triggers PNG download', !!dl, `file="${dl||''}"`);

// 8. language switch re-renders the fields and the poster
const trMsg = await page.$eval('[data-gkey="tile_win_s"]', el => el.value.trim());
await page.evaluate(() => setLanguage('en'));
await page.waitForTimeout(300);
const enMsg = await page.$eval('[data-gkey="tile_win_s"]', el => el.value.trim());
step('language switch re-renders guide', trMsg !== enMsg && enMsg.length > 0, `"${trMsg.slice(0,30)}" -> "${enMsg.slice(0,30)}"`);
step('poster follows the language', (await page.$eval('#gdSheet svg', el => el.textContent)).includes(enMsg));
await page.evaluate(() => setLanguage('tr'));
await page.waitForTimeout(300);

// 9. screenshot for visual confirmation
await page.screenshot({ path: path.resolve(__dirname, '../scratch/guide_screenshot.png'), fullPage: false });

console.log('\n=== GUIDE SCREEN TEST RESULTS ===');
console.log(log.join('\n'));
console.log('\n=== CONSOLE ERRORS (' + errors.length + ') ===');
console.log(errors.length ? errors.join('\n') : '(none)');

await browser.close();
const failed = log.filter(l => l.startsWith('FAIL')).length;
process.exit(failed + errors.length > 0 ? 1 : 0);
