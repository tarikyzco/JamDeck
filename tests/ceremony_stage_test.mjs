// Ödül töreni sahnesi (Pusula): her adım BEKLEYİŞ → AÇILIŞ; birinci için "Ve birinci…" + çetele, darbe,
// kutlama katmanı; son adımdan sonra kürsü tablosu. Kilit bekleyişi kapsar (bekleyişte basış yok sayılır).
// Puan yok; metinler 7 dilde; hareket azaltmada bekleyiş/hareket yok; açık ve koyu sahnede ad okunur.
// Çalıştır: node tests/ceremony_stage_test.mjs
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'url';
import path from 'path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const url = pathToFileURL(path.resolve(__dirname, '../frontend/index.html')).href;
let P = 0, F = 0;
const chk = (n, ok, x = '') => { ok ? P++ : F++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${x ? ' — ' + x : ''}`); };
const browser = await chromium.launch();
const errors = [];
const SCORE = /\d[.,]\d|\/\s*100\b/;

async function openCer({ rm = false, mode = 'dark', accent = '#ff5a1f', depth = 5, ranks = null } = {}) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, reducedMotion: rm ? 'reduce' : 'no-preference' });
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  await page.goto(url);
  await page.waitForFunction(() => document.querySelector('#screen-setup.active'));
  await page.evaluate(([m, a]) => { CONFIG.theme.colors = { ...CONFIG.theme.colors, accent: a }; CONFIG.theme.uiMode = m; applyConfig(CONFIG); navigate('launcher'); }, [mode, accent]);
  await page.waitForFunction(() => GAMES.length > 3);
  await page.evaluate(([depth, ranks]) => {
    // sabit sonuç (sahte köprü her çağrıda puanları karıştırır): ranks verilirse eşitlikler dahil
    const gs = GAMES.slice(0, ranks ? ranks.length : 6).map((g, i) => ({ id: g.id, name: g.game, weighted: 9 - i * 0.7, rank: ranks ? ranks[i] : i + 1 }));
    LAST_RESULTS = { scale: 10, games: gs };
    CEREMONY.depth = depth; navigate('ceremony');
  }, [depth, ranks]);
  await page.waitForFunction(() => document.querySelector('#cerStage .cer-intro'));
  return page;
}
const state = p => p.evaluate(() => ({ pos: CEREMONY.pos, phase: CEREMONY.phase, lock: CEREMONY.lock, settled: CEREMONY.settled,
  cls: document.querySelector('#cerStage .cer-reveal')?.className || '', hush: document.querySelector('#screen-ceremony').classList.contains('hush') }));
const letterOpacity = p => p.evaluate(() => { const l = document.querySelector('#cerStage .cer-name .l'); return l ? +getComputedStyle(l).opacity : -1; });
const unlock = p => p.waitForFunction(() => !CEREMONY.lock, null, { timeout: 8000 });

// ---- 0. metinler 7 dilde + sıra ekleri
{
  const page = await openCer();
  const miss = await page.evaluate(() => ['cer_place', 'cer_drumroll', 'cer_congrats'].flatMap(k => ['tr', 'en', 'fr', 'de', 'es', 'pt', 'ja'].filter(l => !(STRINGS[l] && String(STRINGS[l][k] || '').trim())).map(l => k + ':' + l)));
  chk('ceremony strings exist in all 7 languages', miss.length === 0, miss.join(' '));
  const ord = await page.evaluate(() => { const o = {}; for (const l of ['en', 'fr', 'tr', 'ja']) { setLanguage(l); o[l] = [1, 2, 3, 4, 11, 22].map(cerPlace); } setLanguage('tr'); return o; });
  chk('place label: English ordinals', ord.en.join('|') === '1st place|2nd place|3rd place|4th place|11th place|22nd place', ord.en.join('|'));
  chk('place label: French / Turkish / Japanese', ord.fr[0] === '1re place' && ord.fr[1] === '2e place' && ord.tr[0] === '1. sıra' && ord.ja[2] === '第3位', [ord.fr[0], ord.fr[1], ord.tr[0], ord.ja[2]].join(' | '));

  // ---- 1. giriş: program şeridi (5 bilet, hiçbiri dolu değil)
  const prog = await page.evaluate(() => [...document.querySelectorAll('#cerProg .cp-pip')].map(e => e.textContent.trim() + (e.classList.contains('on') ? '+' : '')).join(','));
  chk('intro: numbered programme 5,4,3,2,1 with none stamped', prog === '5,4,3,2,1', prog);

  // ---- 2. 5. sıra: bekleyiş → açılış
  const texts = [];
  await page.keyboard.press('Space');
  let s = await state(page);
  chk('step 1 starts in build-up (pre) with the lock held', s.pos === 1 && s.phase === 'pre' && /\bpre\b/.test(s.cls) && s.lock, JSON.stringify(s));
  chk('build-up: rank digit shown, name hidden', (await letterOpacity(page)) === 0 && await page.evaluate(() => document.querySelector('#cerStage .cer-digit').textContent.trim() === '5'));
  chk('build-up: face-down ballot slip with tally', await page.evaluate(() => { const b = document.querySelector('#cerStage .sl-back'); return !!b && !!b.querySelector('.cer-tally') && /matrix3d\(-1/.test(getComputedStyle(document.querySelector('#cerStage .cer-slip')).transform); }));
  texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText));
  await page.keyboard.press('a');   // bekleyişte basış: yok sayılır (kilit)
  chk('a press during the build-up does not skip a step', (await state(page)).pos === 1);
  await unlock(page); await page.waitForTimeout(600);   // harf dizisi kilitten biraz uzun sürer
  s = await state(page);
  chk('reveal: phase open, name letters visible', s.phase === 'open' && /\bopen\b/.test(s.cls) && (await letterOpacity(page)) === 1, JSON.stringify(s));
  const nm = await page.evaluate(() => ({ dom: document.querySelector('#cerStage .cer-name').textContent, want: cerGroup(5)[0].name }));
  chk('letter-split name keeps the exact text', nm.dom === nm.want, JSON.stringify(nm));
  chk('reveal fires the celebration layer', await page.evaluate(() => cerBurst && cerBurst.parts.length > 0 && CerParty.running));
  chk('programme: rank 5 stamped', await page.evaluate(() => document.querySelector('#cerProg .cp-pip').classList.contains('on')));
  texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText));

  // ---- 3. 4, 3, 2 — yeni ladder satırı, 2–3 mühür
  for (const rk of [4, 3, 2]) {
    await page.keyboard.press('Space'); await page.waitForTimeout(150);
    texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText));
    await unlock(page);
    if (rk === 3) chk('rank 3: ring seal stamped on the cover', await page.evaluate(() => !!document.querySelector('#cerStage .cer-seal.s3')));
    if (rk === 2) chk('rank 2: previous ranks in the ladder, newest row marked', await page.evaluate(() => [...document.querySelectorAll('#cerStage .cm-row')].map(r => r.querySelector('.cm-rk').textContent + (r.classList.contains('new') ? '*' : '')).join(',') === '3*,4,5'));
    texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText));
  }

  // ---- 4. birinci: "Ve birinci…" + çetele, efekt kısılır; darbe; büyük finale
  await page.keyboard.press('Space'); await page.waitForTimeout(500);
  s = await state(page);
  const drum = await page.evaluate(() => { const d = document.querySelector('#cerStage .cer-drum'); return d ? { txt: d.textContent.trim(), tally: !!d.querySelector('.cer-tally'), vis: getComputedStyle(d).display } : null; });
  chk('winner build-up: drum-roll line + tally, stage effect hushed', s.phase === 'pre' && /r-gold/.test(s.cls) && s.hush && drum && drum.txt === (await page.evaluate(() => t('cer_drumroll'))) && drum.tally && drum.vis !== 'none', JSON.stringify({ s, drum }));
  chk('winner build-up: name not visible yet', await page.evaluate(() => getComputedStyle(document.querySelector('#cerStage .cer-txt')).opacity === '0'));
  texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText.replace(t('cer_drumroll'), '')));
  await page.keyboard.press('Enter');
  chk('winner build-up holds against presses', (await state(page)).pos === 5);
  await page.evaluate(() => CerParty.resetCost());
  await unlock(page);
  s = await state(page);
  chk('winner reveal: gold panel open, hush lifted, 1 seal', s.phase === 'open' && /r-gold/.test(s.cls) && !s.hush && await page.evaluate(() => !!document.querySelector('#cerStage .cer-seal.s1')), JSON.stringify(s));
  await page.waitForTimeout(1500);
  const cost = await page.evaluate(() => CerParty.cost);
  chk('celebration layer frame cost under 4 ms at 1080p', cost.frames > 20 && cost.avg < 4, `avg ${cost.avg.toFixed(2)} ms, max ${cost.max.toFixed(2)} ms, peak ${cost.peak} pieces, ${cost.frames} frames`);
  console.log(`      (party layer: avg ${cost.avg.toFixed(2)} ms/frame, max ${cost.max.toFixed(2)} ms, ${cost.peak} pieces)`);
  texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText));
  chk('final step: Show-all visible, Next hidden', await page.evaluate(() => !document.querySelector('#cerShowAll').hidden && document.querySelector('#cerNextBtn').hidden));

  // ---- 5. kürsü tablosu
  await page.waitForFunction(() => CEREMONY.settled, null, { timeout: 9000 });
  const pod = await page.evaluate(() => ({ cols: [...document.querySelectorAll('#cerStage .cpd-col')].map(c => c.className.replace('cpd-col ', '')), pos: CEREMONY.pos,
    mini: [...document.querySelectorAll('#cerStage .cm-rk')].map(e => e.textContent).join(','), head: document.querySelector('#cerStage .cpd-head')?.textContent }));
  chk('closing podium 2 · 1 · 3 with ranks 4–5 below, step count unchanged', pod.cols.join(',') === 'p2,p1,p3' && pod.mini === '4,5' && pod.pos === 5 && pod.head === await page.evaluate(() => t('cer_congrats')), JSON.stringify(pod));
  await page.waitForTimeout(1600);
  texts.push(await page.evaluate(() => document.querySelector('#screen-ceremony').innerText));
  chk('no score anywhere in the ceremony (every beat)', texts.every(x => !SCORE.test(x)), texts.find(x => SCORE.test(x))?.slice(0, 120));
  await page.keyboard.press('ArrowLeft');
  chk('back from podium → rank 2', await page.evaluate(() => CEREMONY.pos === 4 && !CEREMONY.settled && document.querySelector('#cerStage .cer-digit').textContent.trim() === '2'));
  await page.keyboard.press('Space'); await unlock(page);
  await page.keyboard.press('Space'); await page.waitForTimeout(300);
  chk('press after the winner → full results', await page.evaluate(() => currentScreen === 'results' && !!document.querySelector('#resStage .podium')));
  chk('leaving clears the celebration layer', await page.evaluate(() => !CerParty.running && CerParty.parts.length === 0));
  await page.close();
}

// ---- 6. eşit birinciler kürsüde aynı blokta
{
  const page = await openCer({ depth: 3, ranks: [1, 1, 3, 4] });
  for (let i = 0; i < 2; i++) { await page.keyboard.press('Space'); await unlock(page); }
  await page.evaluate(() => cerSettle());
  const tie = await page.evaluate(() => ({ cols: [...document.querySelectorAll('#cerStage .cpd-col')].map(c => c.className.replace('cpd-col ', '')), p1: document.querySelectorAll('#cerStage .cpd-col.p1 .cpd-nm').length }));
  chk('tied winners share the top block; missing rank 2 omitted', tie.cols.join(',') === 'p1,p3' && tie.p1 === 2, JSON.stringify(tie));
  await page.close();
}

// ---- 7. hareket azaltma: bekleyiş yok, animasyon yok, konfeti durağan
{
  const page = await openCer({ rm: true });
  await page.keyboard.press('Space');
  let s = await state(page);
  chk('reduced motion: no build-up, revealed at once', s.pos === 1 && s.phase === 'open' && (await letterOpacity(page)) === 1, JSON.stringify(s));
  chk('reduced motion: no running animations on stage', await page.evaluate(() => document.querySelector('#screen-ceremony').getAnimations({ subtree: true }).length === 0));
  chk('reduced motion: celebration is a still frame (no loop)', await page.evaluate(() => cerBurst && cerBurst.parts.length > 0 && !CerParty.running));
  await unlock(page);
  for (let i = 0; i < 4; i++) { await page.keyboard.press('Space'); await unlock(page); }
  s = await state(page);
  chk('reduced motion: winner without hush, gold panel', s.pos === 5 && /r-gold/.test(s.cls) && !s.hush && !(await page.evaluate(() => CerParty.running)), JSON.stringify(s));
  await page.close();
}

// ---- 8. ad her vurguda okunur (açık + koyu; açık sarı, lacivert, turuncu)
for (const [mode, accent] of [['light', '#ffd400'], ['light', '#1b2a6b'], ['dark', '#ff5a1f'], ['light', '#ff5a1f']]) {
  const page = await openCer({ mode, accent, depth: 2 });
  const out = [];
  for (let i = 0; i < 2; i++) {
    await page.keyboard.press('Space'); await unlock(page); await page.waitForTimeout(1300);
    out.push(await page.evaluate(() => {
      const el = document.querySelector('#cerStage .cer-reveal'), nm = el.querySelector('.cer-name');
      const rgb = c => { const m = c.match(/[\d.]+/g).map(Number); return '#' + m.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, '0')).join(''); };
      const sc = getComputedStyle(document.querySelector('#screen-ceremony'));
      const bg = el.classList.contains('r-gold') ? getComputedStyle(el, '::before').backgroundColor : sc.backgroundColor;
      return +contrastRatio(rgb(getComputedStyle(nm).color), rgb(bg)).toFixed(2);
    }));
  }
  chk(`${mode} ${accent}: name contrast on its panel ≥ 4.5 (rank 2, winner)`, out.every(v => v >= 4.5), out.join(', '));
  await page.close();
}

console.log(`\n=== CONSOLE ERRORS (${errors.length}) ===\n${errors.join('\n') || '(none)'}`);
await browser.close();
console.log(`\n${P}/${P + F} passed`);
process.exit(F || errors.length ? 1 : 0);
