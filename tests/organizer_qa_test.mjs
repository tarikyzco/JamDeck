// Gece QA'sında (organizatör gibi bütün etkinlik) bulunan arayüz hataları — mock köprü:
//  1) Kurulum'da/kenar çubuğunda dil değişince Sunum listesi eski dilde kalıyordu (satır durumları
//     "Sıradaki/Sorunlu", sayaçlar): yalnız Sunum o an açıksa yeniden çiziliyordu.
//  2) Sunum ilerlemesi (sunulan oyunlar) yalnız bellekteydi: uygulama kapanıp açılınca her oyun
//     "sunulmadı" görünüyor, "Sıradaki" 01'e dönüyordu. Artık CONFIG.presentation.presented'a yazılır,
//     taramada geri yüklenir; oylar sıfırlanınca / başka oyun klasörüne geçince temizlenir.
// Çalıştır: node tests/organizer_qa_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;
let P = 0, F = 0;
const chk = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x !== '' ? ' — ' + x : ''}`); };
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1366, height: 768 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(url);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
const wait = ms => page.waitForTimeout(ms);
await page.evaluate(() => navigate('launcher'));
await page.waitForFunction(() => typeof GAMES !== 'undefined' && GAMES.length > 5);
await wait(300);

// ---- 1) dil başka ekranda değişir
await page.evaluate(() => navigate('setup'));
await page.evaluate(() => { const s = document.querySelector('#sideLang'); s.value = 'en'; s.dispatchEvent(new Event('change')); });
await page.evaluate(() => navigate('launcher'));
await wait(300);
const lt = await page.evaluate(() => ({ txt: document.querySelector('#llRows').innerText, tips: [...document.querySelectorAll('#llRows .st')].map(e => e.title).filter(Boolean) }));
chk('başka ekranda dil değişti → Sunum listesi yeni dilde', !/Sıradaki|Sorunlu|Sunuldu/.test(lt.txt + lt.tips.join(' ')) && lt.tips.includes('Up next'), JSON.stringify(lt.tips.slice(0, 3)));
await page.evaluate(() => { const s = document.querySelector('#sideLang'); s.value = 'tr'; s.dispatchEvent(new Event('change')); });

// ---- 2) sunum ilerlemesi kalıcı
const ids = await page.evaluate(() => GAMES.map(g => g.id));
await page.evaluate(id => startGame(GAMES.find(g => g.id === id), {}), ids[0]);
await wait(500);
await page.evaluate(id => startGame(GAMES.find(g => g.id === id), {}), ids[1]);
await wait(600);
const saved = await page.evaluate(() => (CONFIG.presentation.presented || []).slice());
chk('sunulan oyunlar CONFIG.presentation.presented\'a yazılır', saved.includes(ids[0]) && saved.includes(ids[1]), JSON.stringify(saved));
const persisted = await page.evaluate(async () => ((await Bridge.getConfig()).presentation || {}).presented || []);
chk('kayıt köprüye (saveConfig) gider', persisted.includes(ids[0]) && persisted.includes(ids[1]), JSON.stringify(persisted));
// "yeniden açılış": bellekteki durum boş, kayıtlı listeden tarama sonrası geri yüklenir
await page.evaluate(async () => { const id = LL.liveId; if (id) { Bridge._emit('game:closed', {}); } LL.presented.clear(); await llRescan(); });
await wait(300);
const restored = await page.evaluate(() => [...LL.presented]);
chk('taramada sunulanlar geri yüklenir (Sıradaki 03\'ten sürer)', restored.includes(ids[0]) && restored.includes(ids[1]) &&
  (await page.evaluate(() => { const n = GAMES.find(g => llCandidate(g)); return n && llIndex(n); })) === 2, JSON.stringify(restored));

// ---- 3) oylar sıfırlanınca sunum baştan
await page.evaluate(() => navigate('voting'));
await wait(200);
await page.evaluate(() => resetVotes());
await wait(200);
await page.evaluate(() => { const btn = [...document.querySelectorAll('.modal button, [role=dialog] button')].find(x => /danger|primary/.test(x.className)); btn && btn.click(); });
await wait(600);
chk('oylar sıfırlanınca sunum ilerlemesi temizlenir', await page.evaluate(() => LL.presented.size === 0 && (CONFIG.presentation.presented || []).length === 0),
  await page.evaluate(() => JSON.stringify([...LL.presented])));

// ---- 4) başka oyun klasörü → temizlenir
await page.evaluate(() => navigate('launcher'));
await wait(200);
await page.evaluate(id => startGame(GAMES.find(g => g.id === id), {}), ids[3]);
await wait(500);
await page.evaluate(() => { Bridge._emit('game:closed', {}); CONFIG.paths.gamesDir = 'C:\\BaskaJam'; onGamesDirChanged(); });
await wait(500);
chk('oyun klasörü değişince sunum ilerlemesi temizlenir', await page.evaluate(() => LL.presented.size === 0 && (CONFIG.presentation.presented || []).length === 0));

// ---- 5) oyun penceresi açılmadan kapandı (çöktü): "sunuldu" işaretlenmez, organizatör uyarılır
await page.evaluate(async () => { await llRescan(); });
await wait(300);
const g5 = await page.evaluate(() => GAMES.find(g => llCandidate(g)).id);
await page.evaluate(id => startGame(GAMES.find(g => g.id === id), {}), g5);
await wait(400);
await page.evaluate(() => Bridge._emit('game:closed', { failed: true }));
await wait(300);
const c5 = await page.evaluate(id => ({ pres: LL.presented.has(id), live: LL.liveId, saved: (CONFIG.presentation.presented || []).includes(id),
  toast: [...document.querySelectorAll('.toast-stack .toast, .toast-stack > *')].map(t => t.textContent).join(' | '), next: (GAMES.find(g => llCandidate(g)) || {}).id }), g5);
chk('çöken oyun: sunulmadı kalır, Sıradaki yine o', !c5.pres && !c5.saved && !c5.live && c5.next === g5, JSON.stringify(c5));
chk('çöken oyun: hata bildirimi', c5.toast.includes(await page.evaluate(() => t('ll_exited_early'))), c5.toast.slice(0, 80));
chk('ll_exited_early 7 dilde', await page.evaluate(() => Object.values(window.JAMDECK_I18N).every(L => L.app.ll_exited_early && L.voter.vote_lost)));

chk('konsol/sayfa hatası yok', errors.length === 0, errors.slice(0, 3).join(' | '));
await b.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F ? 1 : 0);
