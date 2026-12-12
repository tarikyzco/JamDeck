// Telefon oy sayfası ("Pusula" düzeni): gerçek VotingServer + mobil tarayıcı.
// Kontroller: oyun numarası + adı sayfanın en büyük öğesi, pusula listesi (açık kategori tek,
// puanlanan satır mühürlü, kalanlar boş daire), mühür mürekkebi kontrastı,
// alt eylem çubuğu, kaydırınca üst şerit, oy gönderme + gönderildi ekranı, yeni oyun geçişi,
// yenileyince kayıtlı puanlar, bant yazısı kontrastı, kod kapısı, isim kapısı (uçtan uca), ölçek 5.
// Pusula v2: tek satır başlık + 44 px "TR" dil düğmesi, ikon "Geri" 44×44, "3 / 5" tekrarı yok,
// bekleme ekranında tek mesaj + "Senin pusulan" makbuzu, eski oyunda nötr "Sahnede artık 02" şeridi.
// CSP: her durum (kapı/oy/bekleme/kapalı/dolu, makbuz, 7 dil, açık/koyu), kod panosu ve geçersiz
// bağlantı sayfası gerçek tarayıcıda CSP ihlali (securitypolicyviolation / konsol) olmadan çalışır.
// Çalıştır: node tests/voter_page_test.mjs
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(__dirname, '..');

const P = []; const chk = (n, ok, x = '') => { P.push(ok); console.log((ok ? 'PASS  ' : 'FAIL  ') + n + (x ? ' — ' + x : '')); };

// küçük Python sürücüsü: sunucuyu başlatır, stdin'den komut alır (next = yeni oyun)
const driver = `
import json, os, sys, tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_vp_")
sys.path.insert(0, os.path.join(sys.argv[1], "backend"))
from voting_server import VotingServer
cats = [{"id": c, "label": c.title(), "weight": 10, "enabled": True} for c in ("overall", "fun", "art", "theme", "audio", "story", "polish")]
cfg = {"scale": 5, "categories": cats, "rateLimit": {"enabled": False},
       "groups": {"audience": {"enabled": True, "weight": 50, "label": "Seyirci", "access": "open", "limit": 0},
                  "jury": {"enabled": True, "weight": 50, "label": "Jüri", "access": "codes", "codeCount": 2},
                  "team": {"enabled": True, "weight": 10, "label": "Ekip", "access": "names", "names": ["Şule Öz", "Ahmet Yılmaz"]},
                  "crowd": {"enabled": True, "weight": 0, "label": "Kalabalık", "access": "open", "limit": 1}}}
vs = VotingServer(); r = vs.start(port=8961, config=cfg, brand={"jamName": "Test Jam", "language": "tr"})
vs.set_current({"id": "g1", "name": "Çok Uzun Bir Oyun Adı: Karanlık Ormanın Son Bekçisi"})
codes = [c["code"] for c in vs.access["codes"]["jury"]]
print(json.dumps({"port": r["port"], "tok": r["group_tokens"], "board": r["board_tokens"], "codes": codes}), flush=True)
for line in sys.stdin:
    cmd = line.strip()
    if cmd == "next": vs.set_current({"id": "g2", "name": "İkinci Oyun"}); print("ok", flush=True)
    elif cmd == "votes": print(json.dumps(vs.votes), flush=True)
    elif cmd == "fill": vs._admit_open("crowd", "seat-taken"); print("ok", flush=True)
    elif cmd == "close": vs.set_closed(True); print("ok", flush=True)
    elif cmd == "open": vs.set_closed(False); print("ok", flush=True)
    elif cmd == "none": vs.launched_order.clear(); vs.launched_games.clear(); vs.set_current(None); print("ok", flush=True)
    elif cmd.startswith("lang "): vs.brand["language"] = cmd[5:]; vs._page_cache = {}; print("ok", flush=True)
    elif cmd == "quit": vs.stop(); break
`;
const dfile = path.join(os.tmpdir(), 'jd_voter_driver.py'); fs.writeFileSync(dfile, driver);
const py = spawn('python', ['-I', dfile, repo], { stdio: ['pipe', 'pipe', 'inherit'] });
const lines = []; let waiter = null;
py.stdout.on('data', d => { String(d).split('\n').filter(Boolean).forEach(l => { lines.push(l); if (waiter) { const w = waiter; waiter = null; w(); } }); });
const nextLine = () => new Promise(r => { if (lines.length) return r(lines.shift()); waiter = () => r(lines.shift()); });
const cmd = async c => { py.stdin.write(c + '\n'); return nextLine(); };

const info = JSON.parse(await nextLine());
const base = `http://127.0.0.1:${info.port}`;
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
// CSP ihlalleri: sayfa içi olay + konsol ("Refused to …") — her sekmede
const cspv = [];
await ctx.addInitScript(() => document.addEventListener('securitypolicyviolation',
  e => console.error('CSPV ' + e.violatedDirective + ' ' + (e.blockedURI || 'inline') + ' @' + e.lineNumber)));
ctx.on('page', pg => pg.on('console', m => { const t = m.text(); if (/CSPV|Content Security Policy|Refused to/.test(t)) cspv.push(t); }));
const p = await ctx.newPage();
const errs = []; p.on('pageerror', e => errs.push(String(e)));
try {
  await p.goto(`${base}/v/${info.tok.audience}`);
  await p.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  const fs1 = await p.$eval('#gName', e => parseFloat(getComputedStyle(e).fontSize));
  chk('oyun adı büyük (≥30px)', fs1 >= 30, fs1 + 'px');
  const nameOk = await p.$eval('#gName', e => e.scrollWidth <= e.clientWidth + 1);
  chk('uzun oyun adı taşmıyor', nameOk);
  const noFs = await p.$eval('#gNo', e => parseFloat(getComputedStyle(e).fontSize));
  chk('oyun numarası bantta, addan büyük', (await p.textContent('#gNo')) === '01' && noFs > fs1, noFs + 'px');
  chk('ölçek 5 → kategori başına 5 buton', (await p.$$('#sumList li:first-child .rating button')).length === 5);
  chk('ekranda tek kategori', (await p.$$eval('.cat-block', bs => bs.filter(b => b.offsetParent !== null).length)) === 1);
  chk('hata ayıklama satırı gizli', !(await p.isVisible('#dbg')));
  chk('başta Gönder yok, birincil düğme sıradaki kategori', !(await p.isVisible('#submitBtn')) && await p.isVisible('#nextCatBtn') && (await p.$eval('#submitBtn', e => e.disabled)));
  const barBottom = await p.$eval('.actionbar', e => Math.round(e.getBoundingClientRect().bottom));
  chk('eylem çubuğu ekranın altında görünür', barBottom <= 844 && barBottom > 780, 'bottom=' + barBottom);
  const tgt = await p.$$eval('.rating button, .actionbar button, .top select, #modeBtn', es => es.filter(e => e.offsetParent !== null).map(e => Math.min(e.getBoundingClientRect().width, e.getBoundingClientRect().height)));
  chk('dokunma hedefleri ≥44px', tgt.length > 5 && tgt.every(v => v >= 43.5), 'min=' + Math.min(...tgt));
  const top = await p.evaluate(() => { const r = s => document.querySelector(s).getBoundingClientRect();
    const who = document.querySelector('.top .who');
    return { lang: r('.top .lang'), sel: r('#voterLang'), mode: r('#modeBtn'), code: document.getElementById('langCode').textContent,
      whoH: who.getBoundingClientRect().height, lh: parseFloat(getComputedStyle(who).lineHeight) }; });
  chk('dil düğmesi 44×44 "TR", seçici düğmeyi kaplıyor', Math.round(top.lang.width) === 44 && Math.round(top.lang.height) === 44 && top.code === 'TR'
    && Math.round(top.sel.width) === 44 && Math.round(top.mode.width) === 44, JSON.stringify(top));
  chk('üst başlık tek satır', top.whoH <= top.lh * 1.5, top.whoH + ' / ' + top.lh);
  chk('kategori başlığında "n / t" tekrarı yok', (await p.$$('.cat-pos')).length === 0 && !(await p.textContent('.cat-block.cur')).match(/\d+\s*\/\s*\d+/));
  // 3 verince 1-2-3 dolu görünür (yıldız puanlama gibi), 4-5 boş; 2'ye inince 3 boşalır
  await p.click('.cat-block.cur .rating button:nth-child(3)');
  const fill = () => p.$$eval('.cat-block.cur .rating button', bs => { const off = getComputedStyle(bs[bs.length - 1]).backgroundColor;
    return bs.map(b => getComputedStyle(b).backgroundColor !== off ? 1 : 0).join(''); });
  await p.waitForTimeout(250);
  chk('3 puan → ilk üç kutu dolu', (await fill()) === '11100', await fill());
  chk('aria-pressed yalnız verilen puanda', (await p.$$eval('.cat-block.cur .rating button', bs => bs.map(b => b.getAttribute('aria-pressed') === 'true' ? 1 : 0).join(''))) === '00100');
  await p.click('.cat-block.cur .rating button:nth-child(2)'); await p.waitForTimeout(250);
  chk('2 puana inince üçüncü boşalır', (await fill()) === '11000', await fill());
  for (let i = 0; i < 7; i++) {
    await p.click('.cat-block.cur .rating button:nth-child(' + (i % 5 + 1) + ')');
    if (i < 6) await p.click('#nextCatBtn');
    if (i === 0) {
      chk('puanlanan kategori mühürlü satıra indi', await p.isVisible('#sumList li:first-child .picked') && !(await p.isVisible('#sumList li:first-child .cat-block')));
      chk('kalan kategoriler boş daire', await p.isVisible('#sumList li:last-child .pend'));
      const back = await p.$eval('#prevCatBtn', e => ({ w: e.getBoundingClientRect().width, h: e.getBoundingClientRect().height, t: e.textContent.trim(), a: e.getAttribute('aria-label') }));
      chk('"Geri" yalnız ikon 44×44 (erişilebilir adlı)', Math.round(back.w) === 44 && Math.round(back.h) === 44 && back.t === '' && !!back.a, JSON.stringify(back));
    }
  }
  chk('ilerleme 7/7', (await p.textContent('#heroProg')).includes('7/7'), await p.textContent('#heroProg'));
  chk('özet listesinde puan görünür', (await p.textContent('#sumList li[data-cid="overall"] .picked')).startsWith('1'));
  chk('son kategoride Gönder etkin', await p.isVisible('#submitBtn') && !(await p.$eval('#submitBtn', e => e.disabled)));
  // tek kategori ekranı 390×844'e sığıyor; bandın kaydığı kısa ekranı taklit et
  await p.setViewportSize({ width: 390, height: 560 });
  await p.evaluate(() => window.scrollTo(0, 400)); await p.waitForTimeout(500);
  await p.evaluate(() => window.scrollTo(0, 2000)); await p.waitForTimeout(500);
  const miniTop = await p.$eval('#mini', e => e.getBoundingClientRect().top);
  chk('kaydırınca üst şerit belirir', await p.evaluate(() => document.body.classList.contains('scrolled')) && miniTop >= -1, 'top=' + miniTop);
  await p.setViewportSize({ width: 390, height: 844 }); await p.evaluate(() => window.scrollTo(0, 0));
  await p.click('#submitBtn');
  await p.waitForFunction(() => document.getElementById('submitBtn').classList.contains('voted'));
  chk('gönderildi ekranı açıldı', await p.isVisible('#doneView') && await p.isVisible('#editBtn'));
  const rc = await p.evaluate(() => ({ rows: [...document.querySelectorAll('#rcList li')].map(li => li.textContent), no: document.getElementById('rcNo').textContent,
    time: document.getElementById('rcTime').textContent, perf: getComputedStyle(document.querySelector('.receipt .perf')).backgroundImage }));
  chk('makbuz: 7 puan + oyun no + saat + delikli kenar', rc.rows.length === 7 && rc.rows[0].endsWith('1/5') && rc.rows[4].endsWith('5/5') && rc.no === '01'
    && /\d{1,2}[:.]\d{2}/.test(rc.time) && rc.perf.includes('radial-gradient'), JSON.stringify(rc));
  chk('makbuz görünür, puan listesi + ilerleme gizli', await p.isVisible('#receipt') && !(await p.isVisible('#sumList')) && !(await p.isVisible('.prog')));
  await p.waitForFunction(() => document.getElementById('status').textContent.length > 0 && document.getElementById('status').classList.contains('ok'), null, { timeout: 5000 }).catch(() => {});
  chk('tek mesaj: "Oy kaydedildi" durumu bekleme ekranında gizli', !(await p.isVisible('#status')));
  chk('"Puanlarımı değiştir" ikincil', !(await p.$eval('#editBtn', e => e.classList.contains('primary'))));
  await p.waitForTimeout(800);
  const votes = JSON.parse(await cmd('votes'));
  chk('oy sunucuya ulaştı (doğru puanlar)', votes.length === 1 && JSON.stringify(votes[0].scores) === JSON.stringify({ overall: 1, fun: 2, art: 3, theme: 4, audio: 5, story: 1, polish: 2 }), JSON.stringify(votes[0]?.scores));
  // oy verilmişken yeni oyun gelir → sayfa kendiliğinden yeni oyuna geçer
  await cmd('next');
  await p.waitForFunction(() => document.getElementById('gName').textContent === 'İkinci Oyun', null, { timeout: 15000 });
  chk('yeni oyuna kendiliğinden geçti', true);
  chk('önceki oyun butonu aktif + seçicide eski oyun', !(await p.$eval('#prevBtn',e=>e.disabled)) && (await p.textContent('#gameSelect option:first-child')).includes('Çok Uzun'));
  chk('yeni oyunda seçim sıfırlandı', (await p.textContent('#heroProg')).includes('0/7'));
  // yenile → önceki oyunda kayıtlı puanlar geri gelir
  await p.reload(); await p.waitForSelector('body[data-state="vote"]');
  await p.waitForFunction(() => document.getElementById('gName').textContent === 'İkinci Oyun');
  await p.click('#prevBtn');
  chk('yenileyince kayıtlı puanlar geri geldi', (await p.textContent('#sumList li[data-cid="overall"] .picked')).startsWith('1') && await p.evaluate(() => document.body.classList.contains('is-done')));
  chk('eski oyundayken sahnedekine dönüş düğmesi', await p.isVisible('#nextBtn'));
  const nl = await p.$eval('#nextBtn', e => { const cs = getComputedStyle(e), st = getComputedStyle(document.documentElement).getPropertyValue('--stamp').trim();
    const hex = c => '#' + c.match(/\d+/g).slice(0, 3).map(x => (+x).toString(16).padStart(2, '0')).join('');
    return { txt: e.textContent, border: hex(cs.borderTopColor), bg: hex(cs.backgroundColor), st: st.toLowerCase(), h: e.getBoundingClientRect().height }; });
  chk('önceki oyun şeridi nötr ("Sahnede artık 02", vurgu yok)', nl.txt.includes('Sahnede artık 02') && nl.border !== nl.st && nl.bg !== nl.st && nl.h >= 44, JSON.stringify(nl));
  // bant yazısı: her vurguda siyah/beyazdan kontrastı ≥4.5 olan
  const worst = await p.evaluate(() => {
    const R = document.documentElement, hex = ['#ff5a1f', '#5b34e6', '#ffe14a', '#14213d', '#ffffff', '#777777', '#00f2ff', '#e11d48', '#3fae48'];
    const lum = h => { const c = [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16) / 255).map(x => x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
    let w = 99; for (const h of hex) { R.style.setProperty('--accent', h); jdInk(); const ink = R.style.getPropertyValue('--accent-ink').trim();
      const a = lum(h), b = lum(ink), cr = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); w = Math.min(w, cr); }
    R.style.removeProperty('--accent'); jdInk(); return w; });
  chk('bant yazısı kontrastı her vurguda ≥4.5', worst >= 4.5, worst.toFixed(2));
  // mühür mürekkebi (--stamp: numara, mühür, ilerleme) açık ve koyu kâğıtta okunur
  const stampWorst = await p.evaluate(() => {
    const R = document.documentElement, hex = ['#ff5a1f', '#5b34e6', '#ffe14a', '#9ad1f0', '#14213d', '#ffffff', '#777777', '#00f2ff'];
    const lum = h => { const c = [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16) / 255).map(x => x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
    const was = R.classList.contains('light'); let w = 99;
    for (const light of [false, true]) { R.classList.toggle('light', light);
      for (const h of hex) { R.style.setProperty('--accent', h); jdInk();
        const st = R.style.getPropertyValue('--stamp').trim(), sh = getComputedStyle(R).getPropertyValue('--sheet').trim();
        const a = lum(st), b = lum(sh); w = Math.min(w, (Math.max(a, b) + .05) / (Math.min(a, b) + .05)); } }
    R.classList.toggle('light', was); R.style.removeProperty('--accent'); jdInk(); return w; });
  chk('mühür mürekkebi kâğıtta ≥4.5 (açık+koyu, her vurgu)', stampWorst >= 4.5, stampWorst.toFixed(2));

  // kod kapısı
  const p2 = await ctx.newPage();
  await p2.goto(`${base}/v/${info.tok.jury}`);
  await p2.waitForSelector('body[data-state="gate-code"]', { timeout: 15000 });
  chk('kod kapısı ortada kart (tam ekran değil)', (await p2.$eval('#gate .panel', e => e.getBoundingClientRect().height)) < 500);
  await p2.fill('#gateInput', 'ZZZZ'); await p2.click('#gateBtn'); await p2.waitForTimeout(600);
  chk('yanlış kod hata mesajı', (await p2.textContent('#gateErr')).length > 0);
  await p2.fill('#gateInput', info.codes[0]); await p2.click('#gateBtn');
  await p2.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  chk('doğru kodla oy ekranı açıldı', true);
  // isim kapısı uçtan uca: listedeki isimle giriş → oy → yenile
  const p3 = await ctx.newPage();
  await p3.goto(`${base}/v/${info.tok.team}`);
  await p3.waitForSelector('body[data-state="gate-name"]', { timeout: 15000 });
  await p3.fill('#gateInput', 'Mehmet Kaya'); await p3.click('#gateBtn'); await p3.waitForTimeout(600);
  chk('listede olmayan isim → hata', (await p3.textContent('#gateErr')).length > 0);
  await p3.fill('#gateInput', 'sule oz'); await p3.click('#gateBtn');
  await p3.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  for (let i = 0; i < 7; i++) { await p3.click('.cat-block.cur .rating button:nth-child(5)'); if (i < 6) await p3.click('#nextCatBtn'); }
  await p3.click('#submitBtn');
  await p3.waitForFunction(() => document.getElementById('submitBtn').classList.contains('voted'));
  await p3.waitForTimeout(800);
  await p3.reload(); await p3.waitForSelector('body[data-state="vote"]', { timeout: 15000 });
  chk('isimle giriş → oy → yenile: kapı yok, oy kayıtlı', await p3.evaluate(() => document.body.classList.contains('is-done')) && (await p3.textContent('#sumList li[data-cid="fun"] .picked')).startsWith('5'));
  const tv = JSON.parse(await cmd('votes')).filter(v => v.group === 'team');
  chk('isim grubunun oyu sunucuda', tv.length === 1, JSON.stringify(tv.map(v => v.scores)));
  // ---- CSP: başlıklar + kalan durumlar + 7 dil × açık/koyu + kod panosu + geçersiz bağlantı
  const hv = await ctx.request.get(`${base}/v/${info.tok.audience}`), hk = await ctx.request.get(`${base}/k/${info.board.jury}`),
    hx = await ctx.request.get(`${base}/v/yok-boyle-bir-token`);
  const cspOf = r => r.headers()['content-security-policy'] || '';
  chk('CSP başlığı: oy sayfası, kod panosu, geçersiz bağlantı',
    [hv, hk, hx].every(r => /default-src 'none'/.test(cspOf(r)) && /script-src [^;]*'sha256-/.test(cspOf(r)) && /frame-ancestors 'none'/.test(cspOf(r))
      && r.headers()['x-content-type-options'] === 'nosniff' && r.headers()['referrer-policy'] === 'no-referrer'), cspOf(hv).slice(0, 120));
  chk('CSP: unsafe-eval yok, dış kaynak yok', [hv, hk, hx].every(r => !/unsafe-eval|https?:/.test(cspOf(r))));
  const p4 = await ctx.newPage(); p4.on('pageerror', e => errs.push('p4: ' + e));
  await cmd('fill');
  await p4.goto(`${base}/v/${info.tok.crowd}`);
  await p4.waitForSelector('body[data-state="full"]', { timeout: 15000 });
  chk('dolu ekranı (CSP altında)', true);
  await cmd('none');
  await p4.goto(`${base}/v/${info.tok.audience}`);
  await p4.waitForSelector('body[data-state="waiting"]', { timeout: 15000 });
  chk('bekleme ekranı (CSP altında)', true);
  await cmd('close');
  await p4.waitForSelector('body[data-state="closed"]', { timeout: 20000 });
  chk('kapalı ekranı (CSP altında)', true);
  await cmd('open');
  await p4.goto(`${base}/k/${info.board.jury}`); await p4.waitForTimeout(1200);
  chk('kod panosu kodları gösterir (CSP altında)', (await p4.textContent('body')).includes(info.codes[1]));
  chk('panodan oy sayfasına düğme seçmen bağlantısına gider', (await p4.$eval('#goVote', e => e.getAttribute('href'))) === `/v/${info.tok.jury}`);
  await p4.goto(`${base}/v/yok-boyle-bir-token`); await p4.waitForTimeout(400);
  const langs = ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'], titles = new Set();
  for (const lg of langs) {
    await cmd('lang ' + lg);
    for (const mode of ['dark', 'light']) {
      await p4.evaluate(m => { localStorage.setItem('jamdeck_voter_mode', m); localStorage.removeItem('jamdeck_voter'); }, mode).catch(() => {});   // yeni cihaz → kapı
      await p4.goto(`${base}/v/${info.tok.jury}`);
      await p4.waitForSelector('body[data-state="gate-code"]', { timeout: 15000 });
      const st = await p4.evaluate(() => ({ light: document.documentElement.classList.contains('light'), t: document.getElementById('gateBtn').textContent.trim(),
        font: getComputedStyle(document.querySelector('#gate .panel')).fontFamily }));
      if (st.light !== (mode === 'light')) chk(`mod ${lg} ${mode}`, false, JSON.stringify(st));
      titles.add(st.t);
    }
    if (lg === 'tr' || lg === 'ja') await p4.screenshot({ path: path.join(os.tmpdir(), `jd_vp_csp_${lg}.png`) });
  }
  chk('7 dil × açık/koyu kapı ekranı çalışır (dil metni değişir)', titles.size >= 5, [...titles].join(' / '));
  await cmd('lang tr');
  chk('CSP ihlali yok (tüm sayfa ve durumlar)', cspv.length === 0, cspv.slice(0, 4).join(' | '));
  chk('sayfa hatası yok', errs.length === 0, errs.join(' | '));
} finally {
  await b.close();
  py.stdin.write('quit\n');
}
console.log(`\n${P.filter(Boolean).length}/${P.length} passed`);
process.exit(P.every(Boolean) ? 0 : 1);
