// Tek QR: sahnede, ara kartta ve Oylama ekranında tek kod (rol menüsü bağlantısı).
// Çalıştır: node tests/single_qr_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const d = path.dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1536, height: 864 } });
const errs = []; page.on('pageerror', e => errs.push(e.message));
await page.goto(pathToFileURL(path.resolve(d, '../frontend/index.html')).href);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
const log = []; const chk = (n, ok, x = '') => log.push(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  -> ' + JSON.stringify(x)}`);
const W = ms => page.waitForTimeout(ms);
const PUB = 'https://jam.example.ts.net';

// oylama açık + internet adresi hazır
await page.evaluate(async pub => {
  navigate('voting');
  const st = await Bridge.startVoting();
  _publicUrl = pub; _inetPending = false; _votingRunning = true;
  renderVoteLinks(st);
}, PUB); await W(300);

// Oylama ekranı
const rows = await page.evaluate(() => [...document.querySelectorAll('#voteLinks .link-row')].map(r => ({
  hub: r.classList.contains('link-hub'), url: r.querySelector('.url').dataset.copy, qr: !!r.querySelector('[data-qr]'), copy: !!r.querySelector('.copy-btn') })));
chk('ilk satır tek QR: /j/<hub token>', rows[0] && rows[0].hub && rows[0].url === PUB + '/j/H8sQ4dM2', rows[0]);
chk('QR düğmesi yalnız tek QR satırında', rows[0].qr && rows.slice(1).every(r => !r.qr), rows);
chk('grup bağlantıları duruyor (kopyalanabilir, /v/)', rows.length === 4 && rows.slice(1).every(r => r.copy && /\/v\/.+/.test(r.url)), rows);
await page.click('#voteLinks .link-hub [data-qr]'); await W(300);
chk('tek QR penceresi açılır', await page.evaluate(() => !!document.querySelector('.modal, [role="dialog"]')));
await page.keyboard.press('Escape'); await W(200);
await page.screenshot({ path: path.resolve(d, '../scratch/single-qr-voting.png') });

// QR sahnesi
await page.evaluate(() => navigate('qr')); await W(500);
const qs = await page.evaluate(() => ({ seg: !!document.querySelector('#qrSeg'), url: document.querySelector('.qr-stage-url')?.textContent,
  aria: document.querySelector('.qrs-kod')?.getAttribute('aria-label'), chips: [...document.querySelectorAll('.qrs-grup')].map(x => x.dataset.g),
  step2: document.querySelector('.qrs-adim > div:nth-child(2) b')?.textContent, canvas: document.querySelector('#qrStageCanvas')?.width }));
chk('sahnede grup sekmesi yok', qs.seg === false);
chk('sahnedeki kod tek QR bağlantısı', qs.url === 'jam.example.ts.net/j/H8sQ4dM2' && qs.aria.endsWith(PUB + '/j/H8sQ4dM2') && qs.canvas > 100, qs);
chk('açık gruplar kod yanında yazılı', qs.chips.join() === 'jury,audience,team', qs.chips);
chk('2. adım: "Grubunuzu seçin"', qs.step2 === 'Grubunuzu seçin', qs.step2);
const fit = await page.evaluate(() => { const r = document.querySelector('.qrs-sag').getBoundingClientRect(), k = document.querySelector('.qrs-kod').getBoundingClientRect(), f = document.querySelector('.qrs-alt').getBoundingClientRect();
  return { over: document.documentElement.scrollWidth > innerWidth + 1, sagBottom: r.bottom, kodBottom: k.bottom, footTop: f.top }; });
chk('sahne taşmıyor, içerik alt şeride binmiyor', !fit.over && fit.sagBottom <= fit.footTop + 1 && fit.kodBottom <= fit.footTop + 1, fit);
await page.screenshot({ path: path.resolve(d, '../scratch/single-qr-stage.png') });

// bir grup kapalıysa
await page.evaluate(() => { CONFIG.voting.groups.team.enabled = false; renderQrStage(); }); await W(200);
chk('kapalı grup sahnede listelenmez', await page.evaluate(() => [...document.querySelectorAll('.qrs-grup')].map(x => x.dataset.g).join() === 'jury,audience'));
await page.evaluate(() => { CONFIG.voting.groups.jury.enabled = false; renderQrStage(); }); await W(200);
chk('tek grup açıksa 2. adım "Giriş yapın" kalır, kod yine tek QR', await page.evaluate(() => document.querySelector('.qrs-adim > div:nth-child(2) b').textContent === t('qr_step2_t') && document.querySelector('.qr-stage-url').textContent.includes('/j/')));
await page.evaluate(() => { CONFIG.voting.groups.team.enabled = true; CONFIG.voting.groups.jury.enabled = true; });

// ara kart ve telefondan yönetim
chk('ara karttaki küçük QR da tek QR', await page.evaluate(() => llStageQrUrl()) === PUB + '/j/H8sQ4dM2');
chk('telefondan yönetimde grup seçimi yok', await page.evaluate(() => { const q = admSnap().qr; return q.groups.length === 0 && q.cur === null; }));
chk('telefondan "QR sahnesi" eski grup parametresiyle de çalışır', await page.evaluate(async () => { navigate('voting'); const r = await admRun({ action: 'stage.show', args: { view: 'qr', group: 'team' } }); return !!(r && r.ok) && currentScreen === 'qr'; }).catch(e => false) === true);
// eski sunucu yanıtı (hub yok) → ilk açık grup
chk('hub token yoksa ilk açık grubun bağlantısına düşer', await page.evaluate(() => voteHubLink({ group_tokens: { jury: 'JJ', audience: 'AA' } })) === PUB + '/v/JJ');
chk('internet adresi yoksa bağlantı yok', await page.evaluate(() => { const p = _publicUrl; _publicUrl = null; const r = voteHubLink(_voteState); _publicUrl = p; return r; }) === '');
chk('7 dilde yeni metinler var', await page.evaluate(() => ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'].every(l => JAMDECK_I18N[l].app.qr_step2m_t && JAMDECK_I18N[l].app.vote_one_qr)));
chk('konsol hatası yok', errs.length === 0, errs);
await b.close();
console.log(log.join('\n'));
process.exit(log.some(l => l.startsWith('FAIL')) ? 1 : 0);
