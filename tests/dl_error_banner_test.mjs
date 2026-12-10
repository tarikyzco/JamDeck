// İndirme hatasının NEDENİ şeritte yazar (konsola bakmak gerekmez): download:done {error: kod} → dl_e_* metni.
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
await page.goto(url);
await page.waitForTimeout(1500);
await page.evaluate(() => navigate('download'));
await page.waitForTimeout(300);

const log = [];
const step = (name, ok, extra = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? ' — ' + extra : ''}`);
const sub = code => page.evaluate(c => { dlBanner('err', c); return document.querySelector('#dlBanner small').textContent; }, code);

const cases = { not_jam: 'dl_e_url', jam_not_found: 'dl_e_notfound', no_entries: 'dl_e_empty', bad_key: 'dl_e_key',
  rate_limited: 'dl_e_busy', network: 'dl_e_net', itch_dl_failed: 'dl_err_sub', undefined: 'dl_err_sub' };
for (const [code, key] of Object.entries(cases)) {
  const got = await sub(code === 'undefined' ? undefined : code);
  const want = await page.evaluate(k => t(k), key);
  step(`error "${code}" → ${key}`, got === want && got !== key, `"${got.slice(0, 50)}"`);
}
step('every mapped key exists in all 7 languages', await page.evaluate(() =>
  [...new Set(Object.values(DL_ERR_KEYS))].every(k => Object.values(window.JAMDECK_I18N).every(L => typeof L.app[k] === 'string' && L.app[k].length > 10))));
step('language switch re-translates the banner', await page.evaluate(async () => {
  dlBanner('err', 'no_entries'); const a = document.querySelector('#dlBanner small').textContent;
  setLanguage('en'); await new Promise(r => setTimeout(r, 200));
  const b = document.querySelector('#dlBanner small').textContent; setLanguage('tr'); return a !== b && b === t('dl_e_empty') || b === window.JAMDECK_I18N.en.app.dl_e_empty;
}));
step('cancel banner unchanged', await page.evaluate(() => { dlBanner('cancel'); return document.querySelector('#dlBanner small').textContent === t('dl_cancel_sub'); }));
step('no page errors', errors.length === 0, errors.join(' | '));

console.log(log.join('\n'));
await browser.close();
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
