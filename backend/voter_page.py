# Voter-facing page (/v/<token>) and code board (/k/<token>) templates, served by
# voting_server.render_page.  Plain strings with __LABEL__ / __SCALE__ / __JAM__ /
# __POLL_MS__ / /*__THEME__*/ / /*__I18N__*/ placeholders (NOT f-strings) so the
# embedded JS keeps normal { } braces.
#
# "Tabela" design (2026-12): airport wayfinding signs.  The organizer's accent color
# owns one flat band (the game on stage); everything else is a neutral ground with
# 2px rules, square 3px corners, Barlow + Barlow Condensed numerals, no shadow /
# gradient / glass / glow.  Only --accent comes from the organizer theme; the text
# colour on the band (--accent-ink) is picked in the browser by WCAG contrast.
# Voting: one category per screen (step bar + summary list), the send button sits in
# the sticky bottom bar.  Visibility is driven by body[data-state]:
#   gate-pin / gate-code / gate-name / vote / waiting / closed / full
# and body.is-done (vote sent, waiting for the next game).
# The JS is validated by tests (node --check + real-browser Playwright test).

try:
    from backend.fonts import FONT_FACE_CSS
except ImportError:  # backend/ on sys.path (tests, frozen build)
    from fonts import FONT_FACE_CSS

_FAVICON = "data:image/png;base64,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"

# Shared by both pages: palette, type, band, buttons, top bar, toast.
_BASE_CSS = r"""
:root{
  --accent:#ff5a1f; --accent-ink:#111312;
  /*__THEME__*/
  --ground:#0d0e0d; --panel:#181a19; --ink:#f2f4f1; --ink-2:#a8ada9; --hair:#353936;
  --ok:#5fd08a; --crit:#ff8478;
  --sans:"Barlow",system-ui,-apple-system,"Segoe UI",Roboto,"Hiragino Sans","Noto Sans JP",sans-serif;
  --num:"Barlow Condensed","Barlow",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --r:3px; --rule:2px solid var(--ink);
  --ease:cubic-bezier(.16,1,.3,1);
  color-scheme:dark;
}
:root.light{--ground:#eef0ee; --panel:#ffffff; --ink:#111312; --ink-2:#474c49; --hair:#c5c9c5;
  --ok:#17703a; --crit:#b3241b; color-scheme:light}
*,*::before,*::after{box-sizing:border-box}
html,body,h1,h2,p,ul{margin:0; padding:0}
html{-webkit-text-size-adjust:100%; background:var(--ground)}
body{min-height:100vh; min-height:100dvh; background:var(--ground); color:var(--ink);
  font:400 16px/1.35 var(--sans); -webkit-font-smoothing:antialiased; display:flex; flex-direction:column}
::selection{background:var(--ink); color:var(--ground)}
button,select,input{font:inherit; color:inherit}
button{cursor:pointer; -webkit-tap-highlight-color:transparent; touch-action:manipulation}
:focus-visible{outline:3px solid var(--ink); outline-offset:2px}
.band :focus-visible{outline-color:var(--accent-ink)}
.ic{width:20px; height:20px; flex:none; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:square; stroke-linejoin:miter}
.sr{position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap}
.wrap{width:100%; max-width:480px; margin:0 auto; flex:1; display:flex; flex-direction:column}
h1,h2{text-wrap:balance; overflow-wrap:anywhere; hyphens:auto}
:lang(ja) h1,:lang(ja) h2{word-break:auto-phrase; hyphens:none}

/* tabela bandı: düzenleyicinin rengi; yazı rengi kontrasta göre (jdInk) */
.band{background:var(--accent); color:var(--accent-ink)}
:root.lowband .band{border-block:2px solid var(--ink)}
.pict{display:inline-grid; place-items:center; width:56px; height:56px; border-radius:2px; flex:none;
  background:var(--ink); color:var(--ground)}
.pict .ic{width:34px; height:34px}
.band .pict{background:var(--accent-ink); color:var(--accent)}

/* üst satır: jam · grup, dil, mod */
.top{display:flex; align-items:center; gap:2px; min-height:52px;
  padding:env(safe-area-inset-top) max(6px, env(safe-area-inset-right)) 0 max(16px, env(safe-area-inset-left))}
.who{flex:1; min-width:0; font-size:14px; font-weight:400; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.who b{font-weight:600}
.lang{position:relative; flex:none; display:flex; align-items:center}
.lang-sel{-webkit-appearance:none; appearance:none; border:0; background:transparent; height:48px; max-width:118px;
  padding:0 26px 0 10px; font-size:14px; font-weight:600; text-overflow:ellipsis; cursor:pointer; border-radius:var(--r);
  text-align:right; text-align-last:right}
.lang-sel option{background:var(--panel); color:var(--ink)}
.lang .ic{position:absolute; right:6px; width:16px; height:16px; pointer-events:none}
.iconbtn{-webkit-appearance:none; appearance:none; border:0; background:transparent; width:48px; height:48px;
  display:grid; place-items:center; border-radius:var(--r); flex:none; padding:0}

/* düğmeler */
.btn{-webkit-appearance:none; appearance:none; display:flex; align-items:center; justify-content:center; gap:8px;
  min-height:60px; padding:0 16px; border:2px solid var(--ink); border-radius:var(--r); background:transparent;
  color:var(--ink); font-size:18px; font-weight:600; line-height:1.1; text-decoration:none; min-width:0}
.btn:active{transform:translateY(1px)}
.btn[hidden]{display:none}
.btn.primary{background:var(--ink); color:var(--ground)}
.btn:disabled{cursor:not-allowed; transform:none}
.btn.go{justify-content:space-between; padding:0 7px 0 18px; text-align:left}
.b-t{min-width:0; display:flex; flex-direction:column; gap:2px}
.b-t small{font-size:13px; font-weight:400}
.b-t > span{white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.pict-s{display:grid; place-items:center; width:44px; height:44px; flex:none; border-radius:2px;
  background:var(--ground); color:var(--ink)}
.pict-s .ic{width:26px; height:26px}

/* bildirim: düz şerit, gölgesiz */
.toast{position:fixed; left:12px; right:12px; top:calc(8px + env(safe-area-inset-top)); z-index:50; max-width:456px;
  margin:0 auto; padding:14px 16px; border-radius:var(--r); background:var(--ink); color:var(--ground);
  font-size:15px; font-weight:600; line-height:1.3;
  transform:translateY(-140%); opacity:0; visibility:hidden; transition:transform .28s var(--ease), opacity .2s, visibility .2s}
.toast.show{transform:none; opacity:1; visibility:visible}
.toast.warn{background:var(--accent); color:var(--accent-ink)}
:root.lowband .toast.warn{outline:2px solid var(--ink)}
.jd-sig{padding:24px 16px calc(20px + env(safe-area-inset-bottom)); font-size:13px; color:var(--ink-2); text-align:center}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important; transition:none!important}}
"""

# Runs in <head> before first paint: stored light/dark choice + band ink by contrast.
# Ink = white or #111312, whichever contrasts more with the accent; for mid-tones where
# neither reaches 4.5:1, white or pure black (one of them always clears 4.58:1).  "lowband": band too close to the ground -> 2px rules.
_HEAD_JS = r"""<script>
(function(){
var R=document.documentElement;
try{ if(localStorage.getItem('jamdeck_voter_mode')==='light') R.classList.add('light'); }catch(e){}
function rgb(c){ var m=/^#([0-9a-f]{3,8})$/i.exec((c||'').trim()); if(!m) return null; var h=m[1];
  if(h.length<6) h=h.replace(/./g,'$&$&'); return [0,2,4].map(function(i){ return parseInt(h.substr(i,2),16)/255; }); }
function lum(c){ var v=c.map(function(x){ return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4); });
  return .2126*v[0]+.7152*v[1]+.0722*v[2]; }
function cr(a,b){ return (Math.max(a,b)+.05)/(Math.min(a,b)+.05); }
window.jdInk=function(){
  var cs=getComputedStyle(R), a=rgb(cs.getPropertyValue('--accent')), g=rgb(cs.getPropertyValue('--ground'));
  if(!a) return; var la=lum(a), dk=lum([17/255,19/255,18/255]);
  var cw=cr(la,1), cd=cr(la,dk), cb=cr(la,0);
  R.style.setProperty('--accent-ink', (cw>=4.5&&cw>=cd) ? '#ffffff' : (cd>=4.5 ? '#111312' : (cw>=cb ? '#ffffff' : '#000000')));
  if(g) R.classList.toggle('lowband', cr(la,lum(g))<1.6);
};
jdInk();
})();
</script>"""

_ICONS = r"""<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/></symbol>
  <symbol id="i-moon" viewBox="0 0 24 24"><path d="M19 14.5A7.5 7.5 0 0 1 9.5 5 7.5 7.5 0 1 0 19 14.5z"/></symbol>
  <symbol id="i-lock" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></symbol>
  <symbol id="i-ticket" viewBox="0 0 24 24"><path d="M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4z"/><path d="M14.5 8v1.5M14.5 11.25v1.5M14.5 14.5V16"/></symbol>
  <symbol id="i-ban" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M6.5 6.5l11 11"/></symbol>
  <symbol id="i-users" viewBox="0 0 24 24"><circle cx="9" cy="9" r="3"/><path d="M3.5 19c.8-3 3-4.5 5.5-4.5s4.7 1.5 5.5 4.5"/><path d="M15.5 6.2a3 3 0 0 1 0 5.6M17 14.8c1.7.5 2.9 1.9 3.5 4.2"/></symbol>
  <symbol id="i-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/></symbol>
  <symbol id="i-check" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></symbol>
  <symbol id="i-edit" viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/></symbol>
  <symbol id="i-left" viewBox="0 0 24 24"><path d="M20.5 12h-16M11 5.5L4.5 12l6.5 6.5"/></symbol>
  <symbol id="i-right" viewBox="0 0 24 24"><path d="M3.5 12h16M13 5.5l6.5 6.5-6.5 6.5"/></symbol>
  <symbol id="i-chev" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></symbol>
</svg>"""

_HEAD = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
         '<meta name="theme-color" id="metaTheme" content="#0d0e0d"><title>__LABEL__</title>'
         '<link rel="icon" type="image/png" href="' + _FAVICON + '">'
         '<link rel="preload" href="/fonts/barlowc-700.woff2" as="font" type="font/woff2" crossorigin>'
         '<style>' + FONT_FACE_CSS + _BASE_CSS)

VOTER_PAGE = _HEAD + r"""
/* ─── oyun bandı: sahnedeki oyunun numarası + adı sayfanın en büyük öğesi ─── */
.hero{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:start; gap:0 14px; padding:16px 16px 18px 14px}
.g-no{font:700 clamp(72px,24vw,104px)/.76 var(--num); font-variant-numeric:tabular-nums; letter-spacing:-.02em; margin-top:1px}
.g-name{font:600 clamp(26px,8vw,36px)/1.04 var(--sans); letter-spacing:-.015em; hyphens:manual}
.g-meta{display:flex; flex-wrap:wrap; align-items:center; gap:4px 14px; margin-top:10px; font-size:15px}
.live-badge{display:inline-flex; align-items:center; gap:7px; font-weight:600}
.live-badge i{width:10px; height:10px; background:currentColor}
.live-badge[hidden]{display:none}
.progress b{font-weight:600}
.hero.flash .g-no,.hero.flash .g-name{animation:nameIn .45s var(--ease) both}
.hero.flash .g-name{animation-delay:.05s}
@keyframes nameIn{from{opacity:0; transform:translateY(10px)}}

/* ─── oyun seçici (birden çok oyun sunulduysa): özetin altında; sahnedekine dönüş bandın altında ─── */
.nav{flex-direction:column; gap:8px; padding:12px 16px 20px}
.nav[hidden]{display:none!important}
.nav-row{display:grid; grid-template-columns:48px minmax(0,1fr) 48px; gap:6px}
.nav-step{-webkit-appearance:none; appearance:none; height:48px; padding:0; display:grid; place-items:center;
  border:2px solid var(--ink); border-radius:var(--r); background:transparent}
.nav-step:disabled{border-color:var(--hair); color:var(--hair); cursor:not-allowed}
.nav-picker{position:relative; min-width:0}
.nav-select{width:100%; height:48px; -webkit-appearance:none; appearance:none; padding:0 38px 0 12px;
  border:2px solid var(--ink); border-radius:var(--r); background:var(--panel); font-size:15px; font-weight:600;
  text-overflow:ellipsis; cursor:pointer}
.nav-select option{background:var(--panel); color:var(--ink)}
.nav-picker .ic{position:absolute; right:10px; top:14px; pointer-events:none}
.nav-live{-webkit-appearance:none; appearance:none; display:none; margin:12px 16px 0; align-items:center; justify-content:space-between; gap:10px;
  min-height:52px; padding:0 14px 0 16px; border:0; border-radius:var(--r); background:var(--accent); color:var(--accent-ink);
  font-size:17px; font-weight:600; text-align:left}
body[data-state="vote"] .nav-live:not([hidden]){display:flex}
.nav-live .ic{width:24px; height:24px}
:root.lowband .nav-live{outline:2px solid var(--ink); outline-offset:-2px}

/* ─── oylama: ekranda tek kategori ─── */
#ratingArea{padding:16px 16px 8px}
.steps{display:grid; grid-auto-flow:column; grid-auto-columns:1fr; gap:4px; margin:2px 2px 16px}
.steps[hidden]{display:none}
.steps i{height:8px; background:color-mix(in srgb, var(--ink) 22%, transparent)}
.steps i.ok{background:var(--ink)}
.steps i.cur{outline:2px solid var(--ink); outline-offset:2px}
.cat-block{display:none}
.cat-block.cur{display:block}
.cat-block.cur.in{animation:catIn .24s var(--ease) both}
@keyframes catIn{from{opacity:0; transform:translateX(var(--dir,14px))}}
.cat-label{display:flex; align-items:baseline; justify-content:space-between; gap:12px}
.cat-name{font:600 clamp(30px,9.4vw,40px)/1.02 var(--sans); letter-spacing:-.02em; min-width:0}
.cat-pos{font:700 26px/1 var(--num); font-variant-numeric:tabular-nums; white-space:nowrap}
.cat-pos[hidden]{display:none}
.cat-hint{font-size:15px; color:var(--ink-2); margin:6px 0 14px}
.rating{display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px}
.rating button{-webkit-appearance:none; appearance:none; position:relative; height:clamp(64px,20vw,84px); padding:0;
  display:grid; place-items:center; border:2px solid var(--ink); border-radius:var(--r); background:transparent;
  font:700 clamp(32px,10vw,42px)/1 var(--num); font-variant-numeric:tabular-nums}
.rating.s5 button{height:clamp(76px,24vw,100px)}
.rating button:active{transform:translateY(1px)}
.rating button.peak{background:var(--ink); color:var(--ground)}
.rating button.peak::after{content:""; position:absolute; left:8px; right:8px; bottom:7px; height:4px; background:var(--ground)}

/* gönderildi: sonuç + bekleyiş */
.done{display:none; padding:4px 0 6px}
.d-head{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:14px}
.done h2{font:600 clamp(26px,8vw,34px)/1.04 var(--sans); letter-spacing:-.02em}
.done .row{display:flex; align-items:center; gap:14px; margin-top:12px}
.done p{font-size:16px; color:var(--ink-2); max-width:34ch}
body.is-done .stepper{display:none}
body.is-done .done{display:block}
.waiting-dots{display:flex; gap:5px; flex:none}
.waiting-dots i{width:14px; height:14px; background:var(--ink); animation:bek 1.4s var(--ease) infinite}
.waiting-dots i:nth-child(2){animation-delay:.18s} .waiting-dots i:nth-child(3){animation-delay:.36s}
@keyframes bek{0%,60%,100%{opacity:.2} 30%{opacity:1}}

/* verdiğin puanlar: dokununca o kategoriye gider */
.ozet{list-style:none; border-top:var(--rule); margin-top:20px}
.ozet button{-webkit-appearance:none; appearance:none; width:100%; min-height:48px; display:flex; align-items:center;
  justify-content:space-between; gap:12px; padding:6px 0; border:0; border-bottom:1px solid var(--hair);
  background:transparent; font-size:16px; text-align:left}
.ozet button:focus-visible{outline-offset:-3px}
.ozet .s-name{min-width:0; overflow-wrap:anywhere}
.ozet .picked{font:700 26px/1 var(--num); font-variant-numeric:tabular-nums}
.ozet .picked small{font:400 14px var(--sans); color:var(--ink-2); margin-left:2px}
.ozet .pend{font-size:15px; color:var(--ink-2); white-space:nowrap}
.ozet .picked:not(:empty) + .pend{display:none}
.ozet li.cur .s-name{font-weight:600}
.ozet li.bos .s-name{color:var(--ink-2)}

/* alt eylem çubuğu: başparmağın altında */
.actionbar{position:sticky; bottom:0; z-index:5; margin-top:auto; background:var(--ground); border-top:var(--rule);
  padding:12px max(16px, env(safe-area-inset-right)) calc(12px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left))}
.ab-row{display:flex; gap:10px}
.ab-row > .btn{flex:1 1 0}
.ab-row > #prevCatBtn{flex:0 0 auto; padding:0 14px}
#submitBtn:disabled:not(.voted){background:transparent; color:var(--ink-2); border-color:var(--ink-2)}
#submitBtn:disabled:not(.voted) .pict-s{background:transparent; color:var(--ink-2)}
#submitBtn.voted{background:transparent; color:var(--ok); border-color:var(--ok); cursor:default}
#submitBtn.voted .pict-s{background:var(--ok); color:var(--ground)}
.status{font-size:14px; font-weight:600; margin:-2px 0 10px; color:var(--ink-2)}
.status:empty{display:none}
.status.ok{color:var(--ok)}

/* kaydırınca: üstte ince bant (numara + ad + ilerleme) */
.mini{position:fixed; left:0; right:0; top:0; z-index:20; display:flex; align-items:center; gap:10px;
  padding:calc(8px + env(safe-area-inset-top)) 16px 8px; transform:translateY(-105%); transition:transform .24s var(--ease)}
.mini .m-no{font:700 26px/.8 var(--num); font-variant-numeric:tabular-nums}
.mini .m-name{flex:1; min-width:0; font-size:16px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.mini .m-prog{font:700 20px/1 var(--num); font-variant-numeric:tabular-nums}
body.scrolled[data-state="vote"] .mini{transform:none}

/* ─── kapı + durum ekranları: bant başlık, zeminde açıklama ─── */
.s-band{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:14px; padding:16px}
.s-band h1{font:600 clamp(26px,8vw,32px)/1.06 var(--sans); letter-spacing:-.015em}
.s-band.off{background:var(--ink); color:var(--ground); border-block:0}
.s-band.off .pict{background:var(--ground); color:var(--ink)}
.panel{display:flex; flex-direction:column; gap:14px; padding:18px 16px 20px}
.panel p.sub{font-size:17px; color:var(--ink-2); max-width:34ch}
.gate-input{width:100%; height:68px; padding:0 12px; border:2px solid var(--ink); border-radius:var(--r);
  background:var(--panel); font:700 40px/1 var(--num); letter-spacing:.12em; text-align:center; text-transform:uppercase;
  caret-color:var(--ink)}
.gate-input.is-name{height:60px; font:400 20px/1.2 var(--sans); letter-spacing:normal; text-transform:none; text-align:left; padding:0 14px}
.gate-input::placeholder{color:var(--ink-2); opacity:1}
.gate-input:focus{outline:3px solid var(--ink); outline-offset:2px}
.gate-err{display:flex; align-items:flex-start; gap:8px; color:var(--crit); font-size:16px; font-weight:600}
.gate-err:empty{display:none}
.gate-err::before{content:""; flex:none; width:20px; height:20px; margin-top:1px; background:currentColor;
  -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2'%3E%3Cpath d='M12 4l9 16H3z'/%3E%3Cpath d='M12 10v4M12 17v.5'/%3E%3C/svg%3E") center/contain no-repeat;
  mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2'%3E%3Cpath d='M12 4l9 16H3z'/%3E%3Cpath d='M12 10v4M12 17v.5'/%3E%3C/svg%3E") center/contain no-repeat}
#gateBtn{margin-top:4px}
#gateBtn:disabled{opacity:.6}
.state .row{display:flex; align-items:center; gap:14px}

.dbg{text-align:center; font-size:11px; color:var(--ink-2); padding:8px 16px; word-break:break-all; display:none}
body.debug .dbg{display:block}

/* ─── durum görünürlüğü: body[data-state] ─── */
#hero,.nav,#ratingArea,.actionbar,#gate,#disabledMsg,#waitMsg{display:none}
body[data-state="vote"] #hero{display:grid}
body[data-state="vote"] .nav{display:flex}
body[data-state="vote"] #ratingArea{display:block}
body[data-state="vote"] .actionbar{display:block}
body[data-state="vote"] .jd-sig{display:none}
body[data-state^="gate"] #gate,
body[data-state="closed"] #disabledMsg,
body[data-state="full"] #disabledMsg,
body[data-state="waiting"] #waitMsg{display:block}
@media (max-width:350px){.rating{gap:6px} .hero{gap:0 10px; padding-left:12px} .btn{font-size:17px}}
/* Japonca: geniş glifler → başlıklar bir kademe küçük, harf aralığı sıfır */
:lang(ja) .done h2,:lang(ja) .s-band h1{font-size:clamp(24px,7.2vw,30px); letter-spacing:0}
:lang(ja) .cat-name{font-size:clamp(28px,8.4vw,34px); letter-spacing:0}
</style>""" + _HEAD_JS + r"""</head><body data-state="waiting">
""" + _ICONS + r"""
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<div class="mini band" id="mini" aria-hidden="true"><span class="m-no" id="miniNo"></span><span class="m-name" id="miniName"></span><span class="m-prog" id="miniProg"></span></div>

<div class="wrap">
  <header class="top">
    <span class="who"><b>__JAM__</b> · <span id="grpLabel">__LABEL__</span> <span id="vWord"></span></span>
    <label class="lang"><span class="sr" id="langLbl">Language</span><select class="lang-sel" id="voterLang" aria-labelledby="langLbl"></select><svg class="ic"><use href="#i-chev"/></svg></label>
    <button class="iconbtn" id="modeBtn" type="button"><svg class="ic"><use id="modeIc" href="#i-sun"/></svg></button>
  </header>

  <section id="gate">
    <div class="s-band band"><span class="pict"><svg class="ic"><use id="gateIc" href="#i-lock"/></svg></span><h1 id="gateTitle"></h1></div>
    <div class="panel">
      <p class="sub" id="gateSub"></p>
      <input class="gate-input" id="gateInput" type="text" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" enterkeyhint="go" aria-describedby="gateSub gateErr">
      <p class="gate-err" id="gateErr" role="alert"></p>
      <button class="btn primary go" id="gateBtn" type="button"><span class="b-t"><span id="gateBtnTxt"></span></span><span class="pict-s"><svg class="ic"><use href="#i-right"/></svg></span></button>
    </div>
  </section>

  <section class="state" id="disabledMsg">
    <div class="s-band band off"><span class="pict"><svg class="ic"><use id="disabledIc" href="#i-ban"/></svg></span><h1 id="disabledTitle"></h1></div>
    <div class="panel"><p class="sub" id="disabledSub"></p></div>
  </section>

  <section class="state" id="waitMsg">
    <div class="s-band band"><span class="pict"><svg class="ic"><use href="#i-clock"/></svg></span><h1 id="waitTitle"></h1></div>
    <div class="panel"><div class="row"><span class="waiting-dots" aria-hidden="true"><i></i><i></i><i></i></span><p class="sub" id="waitSub"></p></div></div>
  </section>

  <section class="hero band" id="hero">
    <span class="g-no" id="gNo" aria-hidden="true"></span>
    <div>
      <h1 class="g-name" id="gName"></h1>
      <p class="g-meta"><span class="live-badge" id="liveBadge" hidden><i></i><span id="liveTxt"></span></span><span class="progress" id="heroProg"></span></p>
    </div>
  </section>

  <button class="nav-live" id="nextBtn" type="button" hidden></button>

  <main id="ratingArea">
    <div class="stepper">
      <div class="steps" id="steps" aria-hidden="true"></div>
      <div id="cats"></div>
    </div>
    <div class="done" id="doneView">
      <div class="d-head"><span class="pict"><svg class="ic"><use href="#i-check"/></svg></span><h2 id="doneTitle"></h2></div>
      <div class="row"><span class="waiting-dots" aria-hidden="true"><i></i><i></i><i></i></span><p id="doneSub"></p></div>
    </div>
    <ul class="ozet" id="sumList"></ul>
  </main>

  <nav class="nav" id="nav" hidden>
    <div class="nav-row">
      <button class="nav-step" id="prevBtn" type="button" aria-label="Previous"><svg class="ic"><use href="#i-left"/></svg></button>
      <div class="nav-picker"><select class="nav-select" id="gameSelect" aria-label="Select game"></select><svg class="ic"><use href="#i-chev"/></svg></div>
      <button class="nav-step" id="nextStepBtn" type="button" aria-label="Next"><svg class="ic"><use href="#i-right"/></svg></button>
    </div>
  </nav>

  <div class="dbg" id="dbg"></div>
  <footer class="jd-sig">JamDeck</footer>

  <div class="actionbar"><div class="status" id="status" role="status" aria-live="polite"></div>
    <div class="ab-row">
      <button class="btn" id="prevCatBtn" type="button"><svg class="ic"><use href="#i-left"/></svg><span id="prevCatTxt"></span></button>
      <button class="btn primary go" id="nextCatBtn" type="button"><span class="b-t"><small id="nextCatSmall"></small><span id="nextCatName"></span></span><span class="pict-s"><svg class="ic"><use href="#i-right"/></svg></span></button>
      <button class="btn primary go" id="submitBtn" type="button" disabled></button>
      <button class="btn" id="editBtn" type="button" hidden></button>
    </div>
  </div>
</div>

<script>
/*__I18N__*/
if(location.search.indexOf('debug')>=0) document.body.classList.add('debug');
/* tarayıcı çubuğu rengi = zemin */
function syncMetaTheme(){
  var m=document.getElementById('metaTheme');if(!m)return;
  var bg=getComputedStyle(document.documentElement).getPropertyValue('--ground').trim();
  if(bg)m.content=bg;
}
/* glifleri (✓ ✗ →) metinden ayıkla: ikonlar çizili SVG */
function clean(s){return String(s||'').replace(/[←-⇿✓✔✗✘]/g,'').replace(/\s+/g,' ').trim();}
/* Açık/koyu mod: oy veren kendi seçer (cihazda hatırlanır); ilk sınıf <head>'de uygulanır */
(function(){
  var btn=document.getElementById('modeBtn'),ic=document.getElementById('modeIc');
  function apply(light){
    document.documentElement.classList.toggle('light',light);
    if(ic)ic.setAttribute('href',light?'#i-moon':'#i-sun');
    if(window.jdInk)jdInk();
    syncMetaTheme();
  }
  apply(document.documentElement.classList.contains('light'));
  if(btn)btn.addEventListener('click',function(){
    var light=!document.documentElement.classList.contains('light');
    try{localStorage.setItem('jamdeck_voter_mode',light?'light':'dark');}catch(e){}
    apply(light);
  });
})();
const TOKEN=location.pathname.split('/').pop();
const SCALE=__SCALE__;
let voterId=localStorage.getItem('jamdeck_voter');
if(!voterId){voterId='v_'+Math.random().toString(36).substr(2,9);localStorage.setItem('jamdeck_voter',voterId);}
let games=[],idx=-1,cats=[],selected={},enabled=true,groupLabel='',groupId='',submitted=false,currentId=null;
let curCat=0,editing=false;   // ekrandaki kategori; gönderildikten sonra "puanlarımı değiştir" modu
function ratedText(){
  const n=cats.filter(c=>selected[c.id]!=null).length;
  return (S.rated_of||'{n}/{t}').replace('{n}',n).replace('{t}',cats.length);
}
function updateProgress(){
  const txt=ratedText(), n=cats.filter(c=>selected[c.id]!=null).length;
  const hp=document.getElementById('heroProg');
  if(hp){ hp.innerHTML=''; const b=document.createElement('b'); b.textContent=n+'/'+cats.length;
    hp.appendChild(b); hp.appendChild(document.createTextNode(' '+txt.split(' ').slice(1).join(' '))); }
  const mp=document.getElementById('miniProg'); if(mp) mp.textContent=n+'/'+cats.length;
}
function pad2(n){return n<10?'0'+n:String(n);}
function catName(c){return localCatLabel(c.id,c.label);}
function applyStaticI18n(){
  document.getElementById('vWord').textContent=S.voting_word;
  document.title=document.getElementById('grpLabel').textContent+' '+S.voting_word;
  document.getElementById('modeBtn').title=S.mode_toggle;
  document.getElementById('modeBtn').setAttribute('aria-label',S.mode_toggle);
  document.getElementById('gateBtnTxt').textContent=S.confirm;
  document.getElementById('waitTitle').textContent=S.no_game_title;
  document.getElementById('waitSub').textContent=S.no_game_sub;
  document.getElementById('liveTxt').textContent=S.live_now;
  document.getElementById('prevCatTxt').textContent=S.back;
  document.getElementById('doneTitle').textContent=S.thanks;
  document.getElementById('doneSub').textContent=S.wait_next;
  document.getElementById('sumList').setAttribute('aria-label',S.your_scores);
  const hint=(S.scale_hint||'').replace('{max}',SCALE);
  document.querySelectorAll('#cats .cat-hint').forEach(function(p){p.textContent=hint;});
  document.querySelectorAll('#sumList .pend').forEach(function(p){p.textContent=S.pending;});
  updateSubmit(); updateProgress();
}
function relabelCats(){
  cats.forEach(function(c){ const nm=catName(c);
    var n=document.querySelector('.cat-block[data-cid="'+c.id+'"] .cat-name'); if(n) n.textContent=nm;
    var r=document.querySelector('.cat-block[data-cid="'+c.id+'"] .rating'); if(r) r.setAttribute('aria-label',nm);
    var s=document.querySelector('#sumList li[data-cid="'+c.id+'"] .s-name'); if(s) s.textContent=nm; });
}
function setVoterLang(code){
  if(!I18N[code]) return; LANG=code; S=I18N[code];
  try{ localStorage.setItem('jamdeck_voter_lang',code); }catch(e){}
  document.documentElement.setAttribute('lang',code);
  applyStaticI18n(); relabelCats(); renderGame();
}
let access='open',authed=true,full=false;
let toastTimer=null;
function setState(st){document.body.dataset.state=st;}
function accessErr(code){return ({bad_name:S.err_bad_name,name_used:S.err_name_used,bad_code:S.err_bad_code,code_used:S.err_code_used,bad_pin:S.err_bad_pin,full:S.err_full,rate:S.err_rate,'group disabled':S.err_group_disabled})[code]||S.err_generic;}
async function submitAccess(){
  const inp=document.getElementById('gateInput'),err=document.getElementById('gateErr'),btn=document.getElementById('gateBtn');
  const val=(inp.value||'').trim();if(!val)return;
  btn.disabled=true;err.textContent='';
  try{
    const body={t:TOKEN,voter:voterId};
    if(access==='pin')body.pin=val;else if(access==='names')body.name=val;else body.code=val;
    const resp=await fetch('/api/access',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const data=await resp.json();
    if(data.ok){authed=true;document.getElementById('gate').dataset.mode='';renderGame();fetchCurrent();}
    else{err.textContent=accessErr(data.error);}
  }catch(e){err.textContent=S.err_conn;}
  btn.disabled=false;
}
function catsKey(list){return list.map(c=>c.id).join(',');}
function allSelected(){return cats.length>0&&cats.every(c=>selected[c.id]!=null);}
function showToast(msg,kind){
  const t=document.getElementById('toast');
  t.textContent=clean(msg);t.className='toast'+(kind?(' '+kind):'');
  void t.offsetWidth;t.classList.add('show');
  if(toastTimer)clearTimeout(toastTimer);
  toastTimer=setTimeout(function(){t.classList.remove('show');},3400);
}
function flashCard(){const h=document.getElementById('hero');h.classList.remove('flash');void h.offsetWidth;h.classList.add('flash');}
function fillBtn(b,small,main,icon){
  b.innerHTML='<span class="b-t">'+(small?'<small></small>':'')+'<span></span></span><span class="pict-s"><svg class="ic"><use href="#i-'+icon+'"/></svg></span>';
  if(small) b.querySelector('small').textContent=small;
  b.querySelector('.b-t > span').textContent=main;
}
function updateSubmit(){
  const b=document.getElementById('submitBtn');
  if(submitted){b.disabled=true;b.classList.add('voted');fillBtn(b,'',clean(S.submitted),'check');}
  else{b.classList.remove('voted');b.disabled=!allSelected();
    const g=displayed(), again=!!(g&&votedScores[g.id]);
    fillBtn(b,allSelected()?S.all_rated:ratedText(),again?S.update:S.submit,'check');}
  layoutVote();
}
/* tek kategori ekranı: adım çubuğu, özet, alt düğmeler */
function layoutVote(){
  const n=cats.length, done=submitted&&!editing;
  document.body.classList.toggle('is-done',done);
  if(curCat>=n) curCat=Math.max(0,n-1);
  document.querySelectorAll('#cats .cat-block').forEach(function(b,i){b.classList.toggle('cur',i===curCat);});
  const st=document.getElementById('steps'); if(!st) return;
  st.hidden=(n<=1);
  st.innerHTML=cats.map(function(c,i){return '<i class="'+(selected[c.id]!=null?'ok':'')+(i===curCat?' cur':'')+'"></i>';}).join('');
  document.querySelectorAll('#sumList li').forEach(function(li,i){ const c=cats[i]; if(!c) return;
    li.classList.toggle('cur',!done&&i===curCat); li.classList.toggle('bos',selected[c.id]==null); });
  const pv=document.getElementById('prevCatBtn'),nx=document.getElementById('nextCatBtn');
  const sb=document.getElementById('submitBtn'),ed=document.getElementById('editBtn');
  const missing=cats.findIndex(function(c){return selected[c.id]==null;});
  pv.hidden=done||n<=1; pv.disabled=(curCat<=0);
  ed.hidden=!submitted;
  if(submitted){ ed.className='btn'+(done?'':' primary');
    ed.innerHTML='<svg class="ic"><use href="#i-'+(done?'edit':'check')+'"/></svg><span></span>';
    ed.querySelector('span').textContent=done?S.edit_scores:S.confirm; }
  // gönder: hepsi puanlandıysa ya da son kategorideysen; aksi halde "Sıradaki" / eksik kategoriye git
  const last=(curCat>=n-1);
  sb.hidden=submitted||!(allSelected()||(last&&(missing<0||missing===curCat)));
  nx.hidden=submitted||!sb.hidden;
  if(!nx.hidden&&n){
    const target=last?missing:curCat+1;
    nx.dataset.to=String(target);
    document.getElementById('nextCatSmall').textContent=last?ratedText():S.next_label;
    document.getElementById('nextCatName').textContent=cats[target]?catName(cats[target]):'';
  }
}
function goCat(i){
  if(i<0||i>=cats.length) return;
  const dir=i>curCat?'14px':'-14px'; curCat=i; layoutVote();
  const blk=document.querySelectorAll('#cats .cat-block')[i];
  if(blk){ blk.style.setProperty('--dir',dir); blk.classList.remove('in'); void blk.offsetWidth; blk.classList.add('in'); }
  const area=document.getElementById('ratingArea'), top=area.getBoundingClientRect().top;
  if(top<0) window.scrollTo({top:window.scrollY+top-56});
}
function resetSelection(){
  submitted=false;selected={};curCat=0;editing=false;
  document.querySelectorAll('#cats .rating button').forEach(function(b){b.classList.remove('selected','peak');b.setAttribute('aria-pressed','false');});
  document.querySelectorAll('#sumList .picked').forEach(p=>p.textContent='');
  updateSubmit();updateProgress();
}
function displayed(){return (idx>=0&&idx<games.length)?games[idx]:null;}
function showPicked(cid,v){
  const p=document.querySelector('#sumList li[data-cid="'+cid+'"] .picked'); if(!p) return;
  p.innerHTML=''; p.appendChild(document.createTextNode(v));
  const sm=document.createElement('small'); sm.textContent='/'+SCALE; p.appendChild(sm);
}
function markRow(row,v){
  if(!row) return;
  row.querySelectorAll('button').forEach(function(b){
    const bv=parseInt(b.dataset.score);
    b.classList.toggle('selected', bv<v);
    b.classList.toggle('peak', bv===v);
    b.setAttribute('aria-pressed', bv===v?'true':'false');
  });
}
function renderCats(list){
  submitted=false;selected={};curCat=0;editing=false;
  const host=document.getElementById('cats');host.innerHTML='';
  const sum=document.getElementById('sumList');sum.innerHTML='';
  const hint=(S.scale_hint||'').replace('{max}',SCALE);
  list.forEach(function(c,ci){
    const nm=catName(c);
    const block=document.createElement('div');block.className='cat-block';block.dataset.cid=c.id;
    const lbl=document.createElement('div');lbl.className='cat-label';
    const name=document.createElement('h2');name.className='cat-name';name.textContent=nm;
    const pos=document.createElement('span');pos.className='cat-pos';pos.textContent=(ci+1)+' / '+list.length;
    pos.hidden=(list.length<=1);
    lbl.appendChild(name);lbl.appendChild(pos);
    const hp=document.createElement('p');hp.className='cat-hint';hp.textContent=hint;
    const row=document.createElement('div');row.className='rating'+(SCALE<=5?' s5':'');row.setAttribute('role','group');row.setAttribute('aria-label',nm);
    for(let i=1;i<=SCALE;i++){
      const btn=document.createElement('button');btn.type='button';btn.textContent=i;btn.dataset.score=i;
      btn.setAttribute('aria-pressed','false');
      btn.addEventListener('click',function(){
        const v=parseInt(this.dataset.score);
        markRow(row,v);
        selected[c.id]=v;
        showPicked(c.id,v);
        if(submitted)submitted=false;updateSubmit();updateProgress();
      });
      row.appendChild(btn);
    }
    block.appendChild(lbl);block.appendChild(hp);block.appendChild(row);host.appendChild(block);
    const li=document.createElement('li');li.dataset.cid=c.id;li.className='bos';
    const sb=document.createElement('button');sb.type='button';
    const sn=document.createElement('span');sn.className='s-name';sn.textContent=nm;
    const pk=document.createElement('b');pk.className='picked';
    const pe=document.createElement('span');pe.className='pend';pe.textContent=S.pending;
    sb.appendChild(sn);sb.appendChild(pk);sb.appendChild(pe);
    sb.addEventListener('click',function(){ if(submitted&&!editing){editing=true;} goCat(ci); });
    li.appendChild(sb);sum.appendChild(li);
  });
  updateSubmit();updateProgress();
}
const VOTED_KEY='jamdeck_voted_'+TOKEN;
let votedScores={};
try{ votedScores=JSON.parse(localStorage.getItem(VOTED_KEY)||'{}')||{}; }catch(e){ votedScores={}; }
function saveVoted(gid,scores){
  votedScores[gid]=Object.assign({},scores);
  try{ localStorage.setItem(VOTED_KEY,JSON.stringify(votedScores)); }catch(e){}
}
function applySelectionFor(g){
  resetSelection();
  if(!g||!votedScores[g.id]) return;
  const saved=votedScores[g.id];
  cats.forEach(function(c){
    const v=saved[c.id];
    if(v==null) return;
    selected[c.id]=v;
    const block=document.querySelector('.cat-block[data-cid="'+c.id+'"]');
    if(!block) return;
    markRow(block.querySelector('.rating'),v);
    showPicked(c.id,v);
  });
  if(allSelected()){ submitted=true; }
  else{ const m=cats.findIndex(function(c){return selected[c.id]==null;}); curCat=m<0?0:m; }
  updateSubmit(); updateProgress();
}
function selectGameIndex(newIdx,doFlash){
  if(newIdx<0||newIdx>=games.length||newIdx===idx) return;
  idx=newIdx;
  applySelectionFor(displayed());
  renderGame();
  if(doFlash) flashCard();
}
function updateNav(){
  const nav=document.getElementById('nav');
  const pv=document.getElementById('prevBtn'),nxStep=document.getElementById('nextStepBtn');
  const sel=document.getElementById('gameSelect'),nx=document.getElementById('nextBtn');
  if(!nav) return;
  nav.hidden=(games.length<=1);
  if(pv) pv.disabled=(idx<=0);
  if(nxStep) nxStep.disabled=(idx<0||idx>=games.length-1);
  if(sel){
    sel.innerHTML='';
    games.forEach(function(g,i){
      const opt=document.createElement('option');
      opt.value=String(i);
      const liveTag=(g.id===currentId)?(' · '+(S.live_tag||'LIVE')):'';
      const mark=(votedScores[g.id]?' ✓':'')+liveTag;
      opt.textContent=pad2(i+1)+' · '+g.name+mark;
      if(i===idx) opt.selected=true;
      sel.appendChild(opt);
    });
  }
  const showNext=(idx>=0&&idx<games.length-1);
  if(nx){nx.hidden=!showNext;
    if(showNext){nx.innerHTML='<span></span><svg class="ic"><use href="#i-right"/></svg>';nx.firstChild.textContent=clean(S.next_game);}}
}
function setDisabledMsg(title,sub,icon){
  document.getElementById('disabledTitle').textContent=title;
  document.getElementById('disabledSub').textContent=sub;
  document.getElementById('disabledIc').setAttribute('href',icon||'#i-ban');
}
function renderGame(){
  const gate=document.getElementById('gate');
  if(groupId){ const gl=localGrpLabel(groupId,groupLabel); if(gl) document.getElementById('grpLabel').textContent=gl; }
  if(!enabled){setState('closed');setDisabledMsg(S.closed_title,S.closed_sub,'#i-ban');return;}
  if(full){setState('full');setDisabledMsg(S.full_title,S.full_sub,'#i-users');return;}
  if(access!=='open'&&!authed){
    setState(access==='pin'?'gate-pin':(access==='names'?'gate-name':'gate-code'));
    if(gate.dataset.mode!==access||gate.dataset.lang!==LANG){
      const fresh=(gate.dataset.mode!==access);
      gate.dataset.mode=access; gate.dataset.lang=LANG;
      const isName=(access==='names');
      document.getElementById('gateIc').setAttribute('href',(access==='pin')?'#i-lock':(isName?'#i-users':'#i-ticket'));
      document.getElementById('gateTitle').textContent=(access==='pin')?S.gate_pin_title:(isName?S.gate_name_title:S.gate_code_title);
      document.getElementById('gateSub').textContent=(access==='pin')?S.gate_pin_sub:(isName?S.gate_name_sub:S.gate_code_sub);
      const inp=document.getElementById('gateInput');
      inp.placeholder=(access==='pin')?'····':(isName?S.gate_name_ph:'······');
      inp.setAttribute('aria-label',(access==='pin')?S.gate_pin_title:(isName?S.gate_name_title:S.gate_code_title));
      if(fresh){
        document.getElementById('gateErr').textContent='';
        inp.maxLength=(access==='pin')?8:(isName?80:6);
        inp.inputMode=(access==='pin')?'numeric':'text';
        // isim: kelime başı büyük harf + ad otomatik tamamlama; kod: hep büyük harf
        inp.setAttribute('autocapitalize',isName?'words':'characters');
        inp.setAttribute('autocomplete',isName?'name':'one-time-code');
        inp.classList.toggle('is-name',isName);
        inp.value='';
      }
    }
    return;
  }
  gate.dataset.mode='';
  const g=displayed();
  if(g){
    setState('vote');
    const no=pad2(idx+1);
    document.getElementById('gNo').textContent=no;
    document.getElementById('gName').textContent=g.name;
    document.getElementById('hero').setAttribute('aria-label',(S.game_word||'')+' '+(idx+1));
    document.getElementById('miniNo').textContent=no;
    document.getElementById('miniName').textContent=g.name;
    document.getElementById('liveBadge').hidden=(g.id!==currentId);
    updateProgress(); updateSubmit();
  }else{
    setState('waiting');
  }
  updateNav();
}
(function(){
  var sel=document.getElementById('voterLang');
  if(sel){ sel.innerHTML=LANGS.map(function(l){return '<option value="'+l.code+'"'+(l.code===LANG?' selected':'')+'>'+l.name+'</option>';}).join('');
    sel.addEventListener('change',function(){ setVoterLang(this.value); }); }
  document.documentElement.setAttribute('lang',LANG);
  applyStaticI18n();
  document.getElementById('dbg').textContent=S.status_label+': '+S.connecting;
})();
/* oyun bandı ekrandan çıkınca üstte ince bant (numara + ad + ilerleme) belirir */
(function(){
  const hero=document.getElementById('hero');
  if(!('IntersectionObserver' in window)||!hero) return;
  new IntersectionObserver(function(es){
    es.forEach(function(e){ document.body.classList.toggle('scrolled', e.intersectionRatio<.4 && e.boundingClientRect.top<0); });
  },{threshold:[0,.4]}).observe(hero);
})();
// ===== GÜVENİLİR OY TESLİMİ (outbox / giden kutusu) =====
// Oy İDEMPOTENT: sunucu (grup,oyun,voter) ile UPSERT eder → aynı oyu kaç kez
// göndersen çift oy olmaz, sadece güncellenir. Bu yüzden başarılı olana dek
// SONSUZ retry GÜVENLİDİR: 502/ağ hatası/rate olsa bile oy ASLA kaybolmaz
// (cihaz bağlı kaldıkça). Bekleyen oylar localStorage'da → sayfa yenilense veya
// bağlantı kopsa bile korunur ve eninde sonunda teslim edilir.
const OUTBOX_KEY='jamdeck_outbox_'+TOKEN;
let outbox={};
try{ outbox=JSON.parse(localStorage.getItem(OUTBOX_KEY)||'{}')||{}; }catch(e){ outbox={}; }
function saveOutbox(){ try{ localStorage.setItem(OUTBOX_KEY,JSON.stringify(outbox)); }catch(e){} }
function pendingCount(){ return Object.keys(outbox).length; }
function setStatus(msg,cls){ const st=document.getElementById('status'); if(st){ st.textContent=clean(msg); st.className='status'+(cls?(' '+cls):''); } }
function reflectDelivery(){
  if(pendingCount()>0){ setStatus(S.vote_sending||'gönderiliyor…',''); }
  else { setStatus(S.vote_saved,'ok'); setTimeout(function(){ if(pendingCount()===0) setStatus('',''); },3000); }
}
function enqueueVote(game_id,scores){
  saveVoted(game_id,scores);
  outbox[game_id]={scores:scores,ts:Date.now()};
  saveOutbox();
  updateNav();
  setStatus(S.vote_sending||'gönderiliyor…','');
  flushOutbox();   // hemen dene
}
let _flushing=false;
async function flushOutbox(){
  if(_flushing||pendingCount()===0) return; _flushing=true;
  try{
    for(const gid of Object.keys(outbox)){
      const item=outbox[gid];
      try{
        const resp=await fetch('/api/vote',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({t:TOKEN,game_id:gid,scores:item.scores,voter:voterId})});
        if(resp.status===200){ delete outbox[gid]; saveOutbox(); continue; }
        // KALICI ret (full/need_access/unknown_game…) → kuyruktan düş; sonsuz denenmesin
        let err=''; try{ err=(await resp.json()).error||''; }catch(e){}
        if(['full','need_access','unknown_game','group disabled','invalid token','missing token','invalid score','no valid scores','missing fields','invalid json','bad_voter'].indexOf(err)>=0){
          delete outbox[gid]; saveOutbox();
        }
        // 429/5xx/diğer GEÇİCİ → bırak, sonraki turda yeniden denenir
      }catch(e){ /* ağ hatası / 502 → bırak, yeniden denenir */ }
    }
  } finally { _flushing=false; reflectDelivery(); }
}
// arka plan: bekleyen oy varsa başarılı olana dek her 3 sn'de bir yeniden dene
setInterval(function(){ flushOutbox(); },3000);
window.addEventListener('online',flushOutbox);   // ağ geri gelince hemen dene
let _curEtag=null, _pollMs=__POLL_MS__;
async function fetchCurrent(){
  const dbg=document.getElementById('dbg');
  try{
    const resp=await fetch('/api/current?t='+TOKEN+'&voter='+encodeURIComponent(voterId),
      {cache:'no-store', headers:_curEtag?{'If-None-Match':_curEtag}:{}});
    _pollMs=+resp.headers.get('X-Poll-Ms')||_pollMs;   // sunucu kişi sayısına göre aralığı söyler (dinamik)
    if(resp.status===304) return;   // durum değişmedi → eldeki ekran aynen kalır (sunucu yükü ~sıfır)
    _curEtag=resp.headers.get('ETag')||_curEtag;
    const data=await resp.json();
    if(!data.ok){
      setState('closed');
      setDisabledMsg(S.token_invalid_title,S.token_invalid_sub,'#i-ban');
      if(dbg)dbg.textContent=S.status_label+': ok=false ('+resp.status+')';
      return;
    }
    enabled=data.enabled;groupLabel=data.label||'';groupId=data.group||'';currentId=data.current!=null?data.current:null;
    access=data.access||'open';authed=(data.authed!==undefined)?data.authed:(access==='open');full=!!data.full;
    const newCats=data.categories||[];
    if(catsKey(newCats)!==catsKey(cats)){cats=newCats;renderCats(cats);}
    const prevLen=games.length;
    games=data.games||[];
    const wasLatest=(idx<0)||(idx===prevLen-1);
    const newGameArrived=games.length>prevLen;
    let flashOnRender=false;
    if(!authed){idx=games.length-1;}  // kapıda: sessizce en yeniyi izle
    else if(idx<0){idx=games.length-1;applySelectionFor(displayed());}  // ilk yükleme: kayıtlı puanlar geri gelir
    else if(newGameArrived&&wasLatest){
      if(allSelected()){const prev=displayed(); if(prev)enqueueVote(prev.id,Object.assign({},selected)); idx=games.length-1;resetSelection();flashOnRender=true;}
      else{showToast(S.next_started_warn,'warn');}
    }
    else if(newGameArrived){showToast(S.new_game,'warn');}
    if(idx>=games.length)idx=games.length-1;
    if(dbg)dbg.textContent=S.status_label+': '+localGrpLabel(groupId,groupLabel)+' · '+(displayed()?displayed().name:S.none)+' · '+games.length;
    renderGame();
    if(flashOnRender){flashCard();window.scrollTo({top:0,behavior:'smooth'});showToast(S.vote_saved_new+(displayed()?displayed().name:''));}
  }catch(e){if(dbg)dbg.textContent=S.status_label+': '+S.err_conn+' — '+e;}
}
// DİNAMİK poll: sabit aralık yerine her seferinde sunucunun önerdiği (X-Poll-Ms) süre
// kadar bekleyip tekrar sor. Az kişi → hızlı, çok kişi → seyrek (funnel yükü sabit kalır).
// ±%20 rastgele: yüzlerce telefon aynı anda sunucuya yığılmasın (dalgalar dağılır)
(function loopPoll(){ fetchCurrent().finally(function(){ setTimeout(loopPoll, _pollMs*(0.8+Math.random()*0.4)); }); })();
document.getElementById('prevBtn').addEventListener('click',function(){selectGameIndex(idx-1,false);window.scrollTo({top:0});});
document.getElementById('nextStepBtn').addEventListener('click',function(){selectGameIndex(idx+1,false);});
document.getElementById('gameSelect').addEventListener('change',function(){const n=parseInt(this.value,10);if(!isNaN(n))selectGameIndex(n,false);});
document.getElementById('nextBtn').addEventListener('click',function(){selectGameIndex(games.length-1,true);window.scrollTo({top:0,behavior:'smooth'});});
document.getElementById('submitBtn').addEventListener('click',function(){if(this.disabled)return;const g=displayed();if(!g)return;enqueueVote(g.id,Object.assign({},selected));submitted=true;editing=false;updateSubmit();window.scrollTo({top:0,behavior:'smooth'});});
document.getElementById('prevCatBtn').addEventListener('click',function(){goCat(curCat-1);});
document.getElementById('nextCatBtn').addEventListener('click',function(){const t=parseInt(this.dataset.to,10);if(!isNaN(t))goCat(t);});
document.getElementById('editBtn').addEventListener('click',function(){
  if(submitted&&!editing){editing=true;goCat(0);} else {editing=false;layoutVote();window.scrollTo({top:0,behavior:'smooth'});}
});
document.getElementById('gateBtn').addEventListener('click',submitAccess);
document.getElementById('gateInput').addEventListener('keydown',function(e){if(e.key==='Enter')submitAccess();});
document.getElementById('gateInput').addEventListener('focus',function(){var el=this;setTimeout(function(){try{el.scrollIntoView({block:'center'});}catch(e){}},300);});
document.getElementById('hero').addEventListener('animationend',function(e){if(e.target.id==='gName')this.classList.remove('flash');});
</script></body></html>
"""


# ─────────────────────────────────────────────────────────────────────────────
# KOD PANOSU (/k/<token>): gruba tek link paylaşılır; herkes panodan boş bir
# kod seçer. Kullanılan kod poll ile HERKESTE anında "kullanıldı"ya düşer →
# "hangi kod boş?" karmaşası biter. Oy sayfasıyla aynı Tabela dili.
# Placeholder'lar: __LABEL__ / __JAM__ / __POLL_MS__ / /*__THEME__*/ (f-string DEĞİL).
# ─────────────────────────────────────────────────────────────────────────────

CODES_PAGE = _HEAD + r"""
.c-band{display:flex; align-items:flex-end; justify-content:space-between; gap:16px; padding:16px}
.c-band h1{font:600 clamp(28px,8.6vw,36px)/1.04 var(--sans); letter-spacing:-.015em; min-width:0}
.free{text-align:right; white-space:nowrap; font-size:15px; font-weight:600}
.free b{display:block; font:700 clamp(64px,20vw,88px)/.8 var(--num); font-variant-numeric:tabular-nums}
.c-body{padding:16px 16px 8px; display:flex; flex-direction:column; gap:14px}
.hint{font-size:16px; color:var(--ink-2); max-width:40ch}
.hint b{color:var(--ink); font-weight:600}
.meter{font-size:15px; padding-bottom:10px; border-bottom:var(--rule)}
.meter b{font:700 24px/1 var(--num); font-variant-numeric:tabular-nums}
.grid{display:grid; grid-template-columns:repeat(auto-fill,minmax(130px,1fr)); gap:8px}
.code{-webkit-appearance:none; appearance:none; min-height:84px; padding:10px 8px; display:flex; flex-direction:column;
  align-items:center; justify-content:center; gap:6px; border:2px solid var(--ink); border-radius:var(--r);
  background:transparent; text-align:center; user-select:none; -webkit-user-select:none}
.code:active{transform:translateY(1px)}
.code .cv{font:700 36px/.9 var(--num); letter-spacing:.08em; font-variant-numeric:tabular-nums}
.code .st{font-size:13px; font-weight:600}
.code.used{border:1px solid var(--hair); color:var(--ink-2); cursor:default}
.code.used .cv{text-decoration:line-through; text-decoration-thickness:3px}
.empty{grid-column:1 / -1; padding:18px 0; color:var(--ink-2); font-size:16px}
.c-foot{position:sticky; bottom:0; margin-top:auto; background:var(--ground); border-top:var(--rule);
  padding:12px max(16px, env(safe-area-inset-right)) calc(12px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left))}
.c-foot .btn{width:100%}
</style>""" + _HEAD_JS + r"""</head><body>
""" + _ICONS + r"""
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<div class="wrap">
  <header class="top">
    <span class="who" id="grpName"><b>__JAM__</b> · <span id="grpLabel">__LABEL__</span> · <span id="codesWord"></span></span>
    <label class="lang"><span class="sr" id="langLbl">Language</span><select class="lang-sel" id="voterLang" aria-labelledby="langLbl"></select><svg class="ic"><use href="#i-chev"/></svg></label>
  </header>
  <section class="c-band band">
    <h1 id="codesH1"></h1>
    <span class="free" id="freeChip"></span>
  </section>
  <div class="c-body">
    <p class="hint" id="codesHint"></p>
    <p class="meter" id="meter">— / —</p>
    <div class="grid" id="grid"></div>
  </div>
  <div class="c-foot"><a class="btn primary go" id="goVote" href="#"><span class="b-t"><span id="goVoteTxt"></span></span><span class="pict-s"><svg class="ic"><use href="#i-right"/></svg></span></a></div>
</div>
<script>
/*__I18N__*/
(function(){var m=document.getElementById('metaTheme'),bg=getComputedStyle(document.documentElement).getPropertyValue('--ground').trim();if(m&&bg)m.content=bg;})();
var TOKEN=location.pathname.split('/k/')[1]||'';
document.getElementById('goVote').href='/v/'+TOKEN;
var lastSig='', lastData=null;
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function freeHtml(n){return '<b>'+n+'</b>'+esc(S.free);}
function applyStaticI18n(){
  document.getElementById('codesWord').textContent=S.codes_word;
  document.title=document.getElementById('grpLabel').textContent+' '+S.codes_page_title;
  document.getElementById('codesH1').textContent=S.codes_h1;
  document.getElementById('codesHint').innerHTML=esc(S.codes_hint_a)+'<b>'+esc(S.codes_hint_b)+'</b>'+esc(S.codes_hint_c);
  document.getElementById('goVoteTxt').textContent=S.go_vote;
}
function setVoterLang(code){
  if(!I18N[code]) return; LANG=code; S=I18N[code];
  try{ localStorage.setItem('jamdeck_voter_lang',code); }catch(e){}
  document.documentElement.setAttribute('lang',code);
  applyStaticI18n();
  if(lastData) render(lastData);
  else{ document.getElementById('freeChip').innerHTML=freeHtml('—');
        document.getElementById('grid').innerHTML='<div class="empty">'+esc(S.loading)+'</div>'; }
}
(function(){
  var sel=document.getElementById('voterLang');
  if(sel){ sel.innerHTML=LANGS.map(function(l){return '<option value="'+l.code+'"'+(l.code===LANG?' selected':'')+'>'+l.name+'</option>';}).join('');
    sel.addEventListener('change',function(){ setVoterLang(this.value); }); }
  document.documentElement.setAttribute('lang',LANG);
  applyStaticI18n();
  document.getElementById('freeChip').innerHTML=freeHtml('—');
  document.getElementById('grid').innerHTML='<div class="empty">'+esc(S.loading)+'</div>';
})();
function toastMsg(m){
  var el=document.getElementById('toast'); el.textContent=m; el.classList.add('show');
  clearTimeout(el._t); el._t=setTimeout(function(){el.classList.remove('show');},1800);
}
function copyCode(code){
  // LAN http bağlamında navigator.clipboard çoğu mobil tarayıcıda YOK → execCommand fallback
  function done(){ toastMsg(S.copied+code); }
  if(navigator.clipboard && window.isSecureContext){
    navigator.clipboard.writeText(code).then(done).catch(function(){fallback();});
  } else fallback();
  function fallback(){
    var ta=document.createElement('textarea'); ta.value=code;
    ta.style.position='fixed'; ta.style.opacity='0';
    document.body.appendChild(ta); ta.focus(); ta.select();
    try{ document.execCommand('copy'); done(); }catch(e){ toastMsg(S.code_label+code); }
    document.body.removeChild(ta);
  }
}
function render(data){
  var grid=document.getElementById('grid');
  if(data.access!=='codes'){
    grid.innerHTML='<div class="empty">'+esc(S.not_codes)+'</div>';
    document.getElementById('meter').textContent='—';
    document.getElementById('freeChip').innerHTML='';
    return;
  }
  var codes=data.codes||[], used=0;
  var h='';
  for(var i=0;i<codes.length;i++){
    var c=codes[i], cv=esc(c.code);
    if(c.claimed) used++;
    h+= c.claimed
      ? '<div class="code used"><span class="cv">'+cv+'</span><span class="st">'+esc(S.used_state)+'</span></div>'
      : '<button type="button" class="code" data-code="'+cv+'"><span class="cv">'+cv+'</span><span class="st">'+esc(S.tap_copy)+'</span></button>';
  }
  grid.innerHTML=h||'<div class="empty">'+esc(S.no_codes)+'</div>';
  document.getElementById('meter').innerHTML='<b>'+used+'</b> / '+codes.length+' '+esc(S.used_count);
  document.getElementById('freeChip').innerHTML=freeHtml(codes.length-used);
  var free=grid.querySelectorAll('.code[data-code]');
  for(var j=0;j<free.length;j++){
    (function(el){ el.addEventListener('click',function(){copyCode(el.getAttribute('data-code'));}); })(free[j]);
  }
}
function poll(){
  fetch('/api/codes?t='+encodeURIComponent(TOKEN),{cache:'no-store'})
    .then(function(r){return r.json();})
    .then(function(d){
      if(!d.ok) return;
      var sig=JSON.stringify([d.access,d.codes]);
      lastData=d; if(sig!==lastSig){ lastSig=sig; render(d); }
    }).catch(function(){});
}
poll(); setInterval(poll,__POLL_MS__);
</script></body></html>"""



# Geçersiz / eski bağlantı (/v/ ya da /k/ altında bilinmeyen token): düz metin yerine
# aynı Tabela dilinde kısa bir sayfa (HTTP 404). Placeholder'lar: __JAM__ / /*__THEME__*/ / /*__I18N__*/.
INVALID_PAGE = _HEAD + r"""
.s-band{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:14px; padding:16px;
  background:var(--ink); color:var(--ground)}
.s-band .pict{background:var(--ground); color:var(--ink)}
.s-band h1{font:600 clamp(26px,8vw,32px)/1.06 var(--sans); letter-spacing:-.015em}
.panel{padding:18px 16px 20px}
.panel p{font-size:17px; color:var(--ink-2); max-width:34ch}
</style>""" + _HEAD_JS + r"""</head><body>
""" + _ICONS + r"""
<div class="wrap">
  <header class="top"><span class="who"><b>__JAM__</b></span></header>
  <section class="s-band"><span class="pict"><svg class="ic"><use href="#i-ban"/></svg></span><h1 id="t"></h1></section>
  <div class="panel"><p id="s"></p></div>
  <footer class="jd-sig">JamDeck</footer>
</div>
<script>
/*__I18N__*/
document.documentElement.setAttribute('lang',LANG);
document.title=S.token_invalid_title;
document.getElementById('t').textContent=S.token_invalid_title;
document.getElementById('s').textContent=S.token_invalid_sub;
</script></body></html>"""
