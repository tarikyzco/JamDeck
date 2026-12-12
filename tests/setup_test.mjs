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
function step(name, ok, extra='') { log.push(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? ' — ' + extra : ''}`); }

// 1. shell rendered
// Tabela: kabuk artık üst bant (header#sidebar.topbar); id geri uyum için korunur
step('shell renders (top band present)', !!(await page.$('header#sidebar.topbar')));
// Tabela: logo yüklenmemişse Sunum'da yer tutucu YOK ("GAME JAM LOGO" kutusu kaldırıldı) — boş kalır
step('no logo -> no placeholder in Present brand', await page.$eval('#presentBrand', el => !el.querySelector('img,.logo-ph') && !el.textContent.trim()).catch(()=>false));

// 2. navigate to setup
await page.evaluate(() => navigate('setup'));
await page.waitForTimeout(500);
step('setup screen activates', await page.$eval('#screen-setup', el => el.classList.contains('active')).catch(()=>false));

// 3. theme preset gallery: 19 cards with previews (16 palet + Studio koyu/açık + Ayaz)
const themeCards = await page.$$('.theme-card');
step('19 theme preset cards', themeCards.length === 19, `count=${themeCards.length}`);

// 4. fx gallery: 22 canvas thumbnails (14 + 8 new effects), sized (live previews)
const fxThumbs = await page.$$('.fx-thumb');
step('22 effect thumbnails present', fxThumbs.length === 22, `count=${fxThumbs.length}`);
const thumbSize = fxThumbs.length ? await fxThumbs[1].evaluate(c => ({w:c.width,h:c.height})) : {w:0,h:0};
step('effect thumbnail canvas sized', thumbSize.w > 0 && thumbSize.h > 0, JSON.stringify(thumbSize));

// 5. change jam name -> sidebar brand updates live
await page.fill('#suName', 'NeonJam 2027');
await page.waitForTimeout(150);
const brandName = await page.$eval('#sidebar .jam-name', el => el.textContent).catch(()=>'');
step('jam name updates top band brand', brandName === 'NeonJam 2027', `brand="${brandName}"`);

// 6. pick a preset -> accent + accent-ink vars change
const accentBefore = await page.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--accent').trim());
await page.click('[data-preset="synthwave"]');
await page.waitForTimeout(200);
const accentAfter = await page.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--accent').trim());
step('preset switch changes --accent', accentBefore !== accentAfter, `${accentBefore} -> ${accentAfter}`);
const ink = await page.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--accent-ink').trim());
step('--accent-ink applied', ink.length > 0, ink);
// Tabela: vurgu üstü yazı WCAG kontrastıyla seçilir (siyah/beyazdan yüksek olanı), preset değeri değil
const inkCr = await page.evaluate(()=>{ const cs=getComputedStyle(document.documentElement); const a=cs.getPropertyValue('--accent').trim(), i=cs.getPropertyValue('--accent-ink').trim();
  return { i, cr: contrastRatio(a,i), other: contrastRatio(a, i==='#ffffff'?'#111312':'#ffffff') }; });
step('--accent-ink is the higher-contrast ink', inkCr.cr >= inkCr.other && inkCr.cr >= 4.5, JSON.stringify(inkCr));

// 7. custom color (Tabela: yalnız vurgu + ikincil vurgu): accent değişir -> preset=custom, --accent canlı
await page.evaluate(()=>{
  const inp=document.querySelector('[data-col="accent"]'); inp.value='#5b34e6'; inp.dispatchEvent(new Event('input',{bubbles:true}));
});
await page.waitForTimeout(150);
const cfgColors = await page.evaluate(()=>({accent:CONFIG.theme.colors.accent, preset:CONFIG.theme.preset,
  css:getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()}));
step('custom accent sets accent + preset=custom + --accent', cfgColors.accent==='#5b34e6' && cfgColors.preset==='custom' && cfgColors.css==='#5b34e6', JSON.stringify(cfgColors));

// 8. Tabela'da etkisiz ayarlar (köşe, parıltı, zemin/yüzey/metin rengi, ad/slogan boyutu, arka plan görseli):
//    kontrolleri yok; eski config değerleri hata vermeden okunur ve arayüz köşesi 3px kalır
const legacyCtl = await page.evaluate(()=>['#suRadius','#suGlow','#suNameSize','#suTagSize','#dzBg','[data-col="bg"]','[data-col="surface"]','[data-col="text"]']
  .filter(sel=>document.querySelector(sel)));
step('ineffective setting controls removed', legacyCtl.length === 0, JSON.stringify(legacyCtl));
const radiusVar = await page.evaluate(()=>{ CONFIG.theme.radius=8; CONFIG.theme.glow=2; CONFIG.jam.nameSize=30; applyConfig(CONFIG);
  return { cfg: CONFIG.theme.radius, glow: CONFIG.theme.glow,
    r: getComputedStyle(document.documentElement).getPropertyValue('--r').trim(),
    btn: getComputedStyle(document.querySelector('.btn')).borderTopLeftRadius }; });
step('legacy radius/glow in config load, UI stays 3px (Tabela)', radiusVar.cfg === 8 && radiusVar.glow === 2 && radiusVar.r === '3px' && radiusVar.btn === '3px', JSON.stringify(radiusVar));

// 8b. görünüm segmenti: açık/koyu CONFIG.theme.uiMode'a yazılır ve data-mode'u değiştirir
await page.click('[data-su-mode="light"]');
await page.waitForTimeout(150);
const modeL = await page.evaluate(()=>({m:document.documentElement.dataset.mode, ui:CONFIG.theme.uiMode,
  pressed:document.querySelector('[data-su-mode="light"]').getAttribute('aria-pressed')}));
step('mode segment switches to light', modeL.m==='light' && modeL.ui==='light' && modeL.pressed==='true', JSON.stringify(modeL));
await page.click('[data-su-mode="dark"]');
await page.waitForTimeout(150);
step('mode segment switches back to dark', await page.evaluate(()=>document.documentElement.dataset.mode==='dark'));

// 9. language switch TR/EN
// dil seçici artık 7 dilli açılır liste (eskiden TR/EN butonları)
await page.evaluate(()=>suTab('app')); // Pusula: dil/dışa aktar "Uygulama" sekmesinde
await page.selectOption('#suLang', 'en').catch(()=>{});
await page.waitForTimeout(250);
// Pusula #12: büyük Kaydet yok (oto-kayıt) → "Kaydedildi ✓" çipi
const saveLabel = await page.$eval('#suSaved [data-t="su_saved"]', el=>el.textContent).catch(()=>'');
step('language switch to EN works', saveLabel==='Saved', `saveLabel="${saveLabel}"`);
step('no big Save button (autosave)', !(await page.$('#suSave')));

// 10. export triggers a download (mock path -> blob)
let downloadHappened = false;
page.on('download', () => { downloadHappened = true; });
await page.click('#suExport').catch(()=>{});
await page.waitForTimeout(400);
step('export triggers file download', downloadHappened);

// 11. reset flow -> modal confirm -> setup rebuilt, thumbs alive
await page.click('#suReset').catch(()=>{});
await page.waitForTimeout(250);
await page.click('.modal-backdrop.show [data-ok]').catch(()=>{});
await page.waitForTimeout(700);
const thumbsAfter = await page.$$('.fx-thumb');
const thumbAfterSize = thumbsAfter.length ? await thumbsAfter[1].evaluate(c=>({w:c.width,h:c.height})) : {w:0,h:0};
step('setup rebuilt after reset (22 thumbs alive)', thumbsAfter.length === 22 && thumbAfterSize.w > 0, `count=${thumbsAfter.length} ${JSON.stringify(thumbAfterSize)}`);

await page.screenshot({ path: path.resolve(__dirname, '../scratch/setup_screenshot.png'), fullPage: false });

console.log('\n=== SETUP SCREEN TEST RESULTS ===');
console.log(log.join('\n'));
console.log('\n=== CONSOLE ERRORS (' + errors.length + ') ===');
console.log(errors.length ? errors.join('\n') : '(none)');

await browser.close();
const failed = log.filter(l=>l.startsWith('FAIL')).length;
process.exit(failed + errors.length > 0 ? 1 : 0);
