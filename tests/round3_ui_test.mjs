// Üçüncü tur ürün kararları — arayüz:
//  4) tüm grup ağırlıkları 0 → "Sunucuyu başlat" devre dışı + yanında gerekçe (7 dil)
//  5) Oylama ekranında tek vurgu düğmesi (telefondan yönetim "Aç" ikincil); diğer ekranlarda da en çok bir
//  6) her hazır temada vurgu/vurgu-üstü-yazı ≥ 4.5:1 (Midnight düzeltildi, ton aynı)
//  7) İndir ekranında liste bilinince tek satırlık soluk not (itch.io sayacı gizli/kaldırılmış girdileri de sayar)
//  9) eşit puan = aynı sıra (1,2,2,4): sonuç ekranı, sahne, tören, PNG yedeği, telefon tören durumu; puan yok
// Çalıştır: node tests/round3_ui_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');
const url = pathToFileURL(path.resolve(repo, 'frontend/index.html')).href;
let P = 0, F = 0;
const chk = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${(!ok && x) ? ' — ' + String(x).slice(0, 300) : ''}`); };
const LANGS = ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'];

const browser = await chromium.launch();
const errors = [];
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
page.on('dialog', d => { errors.push('NATIVE DIALOG'); d.dismiss(); });
// telefondan yönetim kartı yalnız köprü varken çizilir: basit taklit (eşleşme isteği bekliyor)
await page.addInitScript(() => {
  let on = false;
  const info = () => ({ enabled: on, running: true, devices: 0, url: on ? 'https://demo.ts.net/admin/x' : null, localUrl: null,
    requests: on ? [{ id: 'r1', code: '123456', ua: 'Phone', age: 3, approved: false }] : [], deviceList: [] });
  window.__jdAdminApi = {
    adminInfo: async () => info(), adminSetEnabled: async v => { on = !!v; return info(); },
    adminRegenerate: async () => info(), adminApprove: async () => info(), adminReject: async () => info(),
    adminRejectAll: async () => info(), adminKick: async () => info(), adminReport: async () => ({ ok: true }), adminAck: async () => ({ ok: true }),
  };
});
await page.goto(url);
await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
const W = ms => page.waitForTimeout(ms);
await page.evaluate(() => setLanguage('tr'));

const primaries = () => page.evaluate(() => {
  const vis = e => { const s = getComputedStyle(e), b = e.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && b.width > 0 && b.height > 0 && !e.closest('[hidden]'); };
  return [...document.querySelectorAll('.btn-primary')].filter(vis).map(b => b.id || b.textContent.trim().slice(0, 24));
});

// ------------------------------------------------------------------ 5) tek vurgu düğmesi
await page.evaluate(() => navigate('voting')); await W(400);
await page.waitForSelector('#admCard #admToggle');
let pr = await primaries();
chk('Oylama (kapalı): "Aç" ikincil', await page.$eval('#admToggle', b => !b.classList.contains('btn-primary')));
chk('Oylama (kapalı): tek vurgu düğmesi = Sunucuyu başlat', pr.length === 1 && pr[0] === 'voteToggle', JSON.stringify(pr));
await page.evaluate(() => toggleVoting()); await W(900);
pr = await primaries();
chk('Oylama (açık): tek vurgu düğmesi = Sonuçlandır', pr.length === 1 && pr[0] === 'voteFinalize', JSON.stringify(pr));
await page.click('#admToggle'); await W(400);
pr = await primaries();
chk('Oylama (açık, eşleşme isteği bekliyor): Onayla ikincil, tek vurgu', pr.length === 1 && pr[0] === 'voteFinalize'
  && !!(await page.$('#admCard [data-adm="approve"]')), JSON.stringify(pr));
await page.evaluate(() => toggleVoting()); await W(400);
// diğer ekranlar / durumlar: en çok bir
const states = [
  ['setup', () => navigate('setup')], ['download', () => navigate('download')], ['launcher', () => navigate('launcher')],
  ['launcher+seçili', () => { navigate('launcher'); llSelect(GAMES[0].id); }], ['qr', () => navigate('qr')],
  ['countdown', () => navigate('countdown')], ['guide', () => navigate('guide')],
];
for (const [name, fn] of states) {
  await page.evaluate(fn); await W(500);
  pr = await primaries();
  chk(`${name}: en çok bir vurgu düğmesi`, pr.length <= 1, JSON.stringify(pr));
}

// ------------------------------------------------------------------ 4) ağırlıklar 0
await page.evaluate(() => { navigate('voting'); vtTab('groups'); }); await W(300);
const setW = async (k, v) => { await page.fill(`[data-grp-win="${k}"]`, String(v)); await page.dispatchEvent(`[data-grp-win="${k}"]`, 'change'); await W(80); };
for (const k of ['jury', 'audience', 'team']) await setW(k, 0);
await page.evaluate(() => vtTab('box')); await W(200);
let z = await page.evaluate(() => { const b = document.querySelector('#voteToggle'), w = document.querySelector('#voteZeroWhy');
  const vis = w && !w.hidden && getComputedStyle(w).display !== 'none';
  return { dis: b.disabled, vis, txt: w && w.textContent.trim(), want: t('vote_zero_weights'), near: !!(w && w.closest('.vt-s-acts') && b.closest('.vt-s-acts') === w.closest('.vt-s-acts')), desc: b.getAttribute('aria-describedby') }; });
chk('tüm ağırlıklar 0 → Sunucuyu başlat devre dışı', z.dis === true, JSON.stringify(z));
chk('gerekçe düğmenin yanında görünür', z.vis && z.near && z.txt === z.want && z.want.length > 10, JSON.stringify(z));
chk('düğme gerekçeye bağlı (aria-describedby)', z.desc === 'voteZeroWhy', JSON.stringify(z));
const before = await page.evaluate(() => Bridge.__voting && Bridge.__voting.running);
await page.evaluate(() => toggleVoting()); await W(400);
chk('devre dışıyken toggleVoting sunucu açmaz', await page.evaluate(() => !(Bridge.__voting && Bridge.__voting.running)) && !before);
await page.evaluate(() => vtTab('groups')); await setW('audience', 5); await page.evaluate(() => vtTab('box')); await W(150);
z = await page.evaluate(() => ({ dis: document.querySelector('#voteToggle').disabled, hid: document.querySelector('#voteZeroWhy').hidden }));
chk('bir grup > 0 → düğme açık, gerekçe gizli', !z.dis && z.hid, JSON.stringify(z));
// kapalı grubun ağırlığı sayılmaz
await page.evaluate(() => { CONFIG.voting.groups.audience.enabled = false; CONFIG.voting.groups.jury.weight = 0; CONFIG.voting.groups.team.weight = 0; updateVoteShares(); });
chk('yalnız kapalı grupta ağırlık var → yine devre dışı', await page.evaluate(() => document.querySelector('#voteToggle').disabled));
await page.evaluate(() => { CONFIG.voting.groups.audience.enabled = true; CONFIG.voting.groups.jury.weight = 60; updateVoteShares(); });
chk('vote_zero_weights 7 dilde', await page.evaluate(L => L.every(l => { const s = window.JAMDECK_I18N[l].app.vote_zero_weights; return typeof s === 'string' && s.length > 8; }), LANGS));
chk('backend reddi (zero_weights) da okunur metne çevrilir', await page.evaluate(() => typeof voteErrText === 'function' && voteErrText('zero_weights') === t('vote_zero_weights')));

// ------------------------------------------------------------------ 6) tema kontrastı
const th = await page.evaluate(() => Object.entries(THEME_PRESETS).map(([k, p]) => [k, +contrastRatio(p.colors.accent, inkOn(p.colors.accent)).toFixed(3)]));
const low = th.filter(([, c]) => c < 4.5);
chk('her hazır temada vurgu/yazı ≥ 4.5:1', !low.length, JSON.stringify(low));
const mid = await page.evaluate(() => {
  const hue = h => { const c = normHex(h), r = parseInt(c.substr(1, 2), 16) / 255, g = parseInt(c.substr(3, 2), 16) / 255, b = parseInt(c.substr(5, 2), 16) / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; let x = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; return (x * 60 + 360) % 360; };
  const a = THEME_PRESETS.midnight.colors.accent;
  const dist = (p, q) => { const A = hexToRgb(p), B = hexToRgb(q); return Math.max(Math.abs(A.r - B.r), Math.abs(A.g - B.g), Math.abs(A.b - B.b)); };
  return { a, dh: Math.abs(hue(a) - hue('#8b5cf6')), dist: dist(a, '#8b5cf6') };
});
chk('Midnight: ton aynı (≤1°), değişim küçük (kanal başına ≤8)', mid.a !== '#8b5cf6' && mid.dh <= 1 && mid.dist <= 8, JSON.stringify(mid));
const applied = await page.evaluate(() => { CONFIG.theme = themeFromPreset('midnight', CONFIG.theme); applyConfig(CONFIG);
  const cs = getComputedStyle(document.documentElement); return +contrastRatio(cs.getPropertyValue('--accent').trim(), cs.getPropertyValue('--accent-ink').trim()).toFixed(2); });
chk('Midnight uygulanınca bant kontrastı ≥ 4.5', applied >= 4.5, applied);
const migrated = await page.evaluate(() => { CONFIG.theme = { preset: 'midnight', colors: { ...THEME_PRESETS.midnight.colors, accent: '#8b5cf6' } }; applyConfig(CONFIG);
  return { stored: CONFIG.theme.colors.accent, css: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() }; });
chk('eski kayıtlı Midnight vurgusu yeni değere taşınır', migrated.stored === mid.a && migrated.css === mid.a, JSON.stringify(migrated));
await page.evaluate(() => { CONFIG.theme = themeFromPreset('studio', CONFIG.theme); applyConfig(CONFIG); });

// ------------------------------------------------------------------ 7) indirme notu
await page.evaluate(() => navigate('download')); await W(300);
chk('liste bilinmeden not yok', await page.evaluate(() => { const n = document.querySelector('#dlCountNote'); return !!n && n.hidden; }));
await page.evaluate(() => {
  Bridge.startDownload = () => { window.JamDeck.emit('download:progress', { current: 0, total: 12, index: 1, name: 'ilk-oyun', speed: '' }); return Promise.resolve({ ok: true }); };
  document.querySelector('#dlUrl').value = 'https://itch.io/jam/test-jam';
  document.querySelector('#dlStart').click();
});
await W(300);
const note = await page.evaluate(() => { const n = document.querySelector('#dlCountNote'), cs = getComputedStyle(n);
  return { vis: !n.hidden && cs.display !== 'none', txt: n.textContent.trim(), want: t('dl_count_note'), tag: n.tagName, muted: n.classList.contains('dl-hint'),
    banner: !document.querySelector('#dlBanner').hidden, toasts: document.querySelectorAll('.toast').length, lines: Math.round(n.getBoundingClientRect().height / parseFloat(cs.lineHeight || 20)) }; });
chk('liste bilinince tek soluk satır görünür', note.vis && note.txt === note.want && note.muted, JSON.stringify(note));
chk('şerit/bildirim değil', !note.banner && note.toasts === 0, JSON.stringify(note));
chk('dl_count_note 7 dilde, kısa', await page.evaluate(L => L.every(l => { const s = window.JAMDECK_I18N[l].app.dl_count_note; return typeof s === 'string' && s.length > 10 && s.length < 140; }), LANGS));
await page.evaluate(() => { window.JamDeck.emit('download:done', { cancelled: true }); });

// ------------------------------------------------------------------ 9) eşit puan = aynı sıra
const setRes = (ws) => page.evaluate(ws => { LAST_RESULTS = { scale: 10, closed: true, running: true, categories: [],
  games: ws.map((w, i) => ({ id: GAMES[i].id, name: GAMES[i].game, weighted: w, groups: {}, total_votes: 3 })) }; }, ws);
await page.evaluate(() => navigate('launcher')); await W(300);
await setRes([9, 8, 8, 7, 5, 5]);
const ranks = await page.evaluate(() => resultsSorted().map(g => g.rank));
chk('resultsSorted: 1,2,2,4,5,5', ranks.join() === '1,2,2,4,5,5', ranks.join());
// gösterilen yuvarlanmış değere göre: 7.9999999 ile 8 aynı sıra
await setRes([9, 8, 7.9999999, 7]);
chk('ekranda aynı görünen puan aynı sıra', (await page.evaluate(() => resultsSorted().map(g => g.rank))).join() === '1,2,2,4');
// arka uçtan gelen rank korunur
await page.evaluate(() => { LAST_RESULTS.games.forEach((g, i) => g.rank = [1, 1, 3, 4][i]); });
chk('arka ucun verdiği rank kullanılır', (await page.evaluate(() => resultsSorted().map(g => g.rank))).join() === '1,1,3,4');
await setRes([9, 8, 8, 7, 5, 5]);
await page.evaluate(() => { RES_VARIANT = 'all'; navigate('results'); }); await W(300);
await page.click('#rgAll'); await W(250);
const shown = await page.evaluate(() => [...document.querySelectorAll('#resStage .rs-rk, #resStage .rk')].map(e => e.textContent.trim()));
chk('sonuç ekranı numaraları 1,2,2,4,5,5', shown.join() === '1,2,2,4,5,5', shown.join());
const tie = await page.evaluate(() => { const n = document.querySelector('#resTie'); return { hidden: n.hidden, txt: n.textContent }; });
chk('eşitlik notu: aynı sırayı paylaşıyor (2 ve 5)', !tie.hidden && /\b2\b/.test(tie.txt) && /\b5\b/.test(tie.txt) && !/2–3/.test(tie.txt)
  && tie.txt.includes(await page.evaluate(() => t('res_tie_note').split('{r}')[0].trim().slice(0, 12))), JSON.stringify(tie));
chk('res_tie_note 7 dilde "paylaşır" anlamında güncel', await page.evaluate(L => L.every(l => { const s = window.JAMDECK_I18N[l].app.res_tie_note; return s && s.includes('{r}') && !/automatic|otomatik|kendiliğinden|automatiquement|automatisch|automáticamente|automaticamente|自動/i.test(s); }), LANGS));
// İlk 3: sırası ≤3 olanlar
await page.evaluate(() => { RES_VARIANT = 'top3'; renderResults(); });
let top3 = await page.evaluate(() => [...document.querySelectorAll('#resStage .rs-rk, #resStage .rk')].map(e => e.textContent.trim()));
chk('İlk 3 = sırası ≤3 olan tüm oyunlar (1,2,2)', top3.join() === '1,2,2', top3.join());
await page.evaluate(() => { RES_VARIANT = 'all'; renderResults(); });
// sahne
await page.evaluate(() => navigate('resultstage')); await W(300);
const st = await page.evaluate(() => ({ nums: [...document.querySelectorAll('#resStageFull .rs-rk, #resStageFull .rk')].map(e => e.textContent.trim()),
  txt: document.querySelector('#screen-resultstage').innerText }));
chk('sahne numaraları 1,2,2,4,5,5', st.nums.join() === '1,2,2,4,5,5', st.nums.join());
chk('sahnede puan yok', !/\b(9|8|7|5)[.,]\d/.test(st.txt) && !/\/\s*100/.test(st.txt));
await page.evaluate(() => { cerForceAll = true; navigate('results'); }); await W(200);
// birincilik eşit: iki vurgu paneli
await setRes([9, 9, 8, 6]);
await page.evaluate(() => renderResults()); await W(100);
const wins = await page.evaluate(() => [...document.querySelectorAll('#resStage .rs-win')].map(w => w.querySelector('.rs-rk').textContent.trim()));
chk('eşit birinciler: ikisi de vurgu panelinde "1"', wins.join() === '1,1', wins.join());
// PNG yedek posteri
const poster = await page.evaluate(() => { const s = buildResultsPoster(LAST_RESULTS); return [...s.matchAll(/font-family="'Alfa[^"]*"[^>]*>(\d+)</g)].map(m => m[1]); });
chk('PNG yedek posteri: 1,1,3,4', poster.join() === '1,1,3,4', poster.join());

// tören: 1,2,2,4,5,5 derinlik 5 → adımlar 5,4,2,1; eşitler birlikte açılır
await setRes([9, 8, 8, 7, 5, 5]);
await page.evaluate(() => { CEREMONY.depth = 5; navigate('ceremony'); }); await W(300);
chk('tören adımları 5,4,2,1', (await page.evaluate(() => CEREMONY.order)).join() === '5,4,2,1');
const reveal = async () => { await page.evaluate(() => cerNext()); await page.waitForFunction(() => !CEREMONY.lock, null, { timeout: 8000 });   // kilit = bekleyiş + 420 ms
  return page.evaluate(() => ({ rk: document.querySelector('#cerStage .cer-digit')?.textContent.trim(), names: [...document.querySelectorAll('#cerStage .cer-name')].map(e => e.textContent.trim()),
    cnt: document.querySelector('#cerCount').textContent.trim(), cls: document.querySelector('#cerStage .cer-reveal')?.className || '', txt: document.querySelector('#cerStage').innerText })); };
let r1 = await reveal();
chk('1. açılış: 5. sıra, iki oyun birlikte', r1.rk === '5' && r1.names.length === 2 && r1.cnt === '1 / 4', JSON.stringify(r1));
let r2 = await reveal();
chk('2. açılış: 4. sıra tek oyun', r2.rk === '4' && r2.names.length === 1 && r2.cnt === '2 / 4', JSON.stringify(r2));
let r3 = await reveal();
chk('3. açılış: 2. sıra iki oyun, gümüş', r3.rk === '2' && r3.names.length === 2 && /r-silver/.test(r3.cls), JSON.stringify(r3));
const snap = await page.evaluate(() => admSnap().cer);
chk('telefon tören durumu: sıra 2, iki ad, adım sayısı', snap.rank === 2 && Array.isArray(snap.items) && snap.items.length === 2 && snap.depth === 4 && snap.pos === 3, JSON.stringify(snap));
const mini = await page.evaluate(() => [...document.querySelectorAll('#cerStage .cm-rk')].map(e => e.textContent.trim()));
chk('alt şerit: açıklanan eşitler aynı numarayla', mini.join() === '4,5,5', mini.join());
let r4 = await reveal();
chk('4. açılış: 1. sıra altın', r4.rk === '1' && /r-gold/.test(r4.cls) && r4.cnt === '4 / 4', JSON.stringify(r4));
chk('törende puan yok', !/\d[.,]\d/.test(r1.txt + r2.txt + r3.txt + r4.txt));
chk('son adımdan sonra Tümünü göster', await page.evaluate(() => !document.querySelector('#cerShowAll').hidden && document.querySelector('#cerNextBtn').hidden));
// geri
await page.evaluate(() => cerBack()); await W(100);
chk('geri: 2. sıraya döner', await page.evaluate(() => document.querySelector('#cerStage .cer-digit').textContent.trim() === '2'));
// eşit birinciler törende
await setRes([9, 9, 8]);
await page.evaluate(() => { CEREMONY.depth = 3; navigate('results'); navigate('ceremony'); }); await W(300);
chk('eşit birinciler: adımlar 3,1', (await page.evaluate(() => CEREMONY.order)).join() === '3,1');
await reveal(); const g1 = await reveal();
chk('eşit birinciler birlikte altın', g1.rk === '1' && g1.names.length === 2 && /r-gold/.test(g1.cls), JSON.stringify(g1));
await page.evaluate(() => exitCeremony()); await W(200);

chk('sayfa hatası yok', !errors.length, errors.join(' | '));
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F ? 1 : 0);
