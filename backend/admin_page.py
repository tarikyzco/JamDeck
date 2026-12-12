# Organizatörün telefondan yönetim paneli (/admin) — voting_server.render_admin_page üretir.
#
# "Pusula" telefon dili (voter_page ile aynı görsel sistem): soğuk kâğıt / karbon zemin,
# Sora arayüz, Alfa Slab One yalnız rakamlar; organizatörün vurgusu yalnız mühür, "şimdi"
# ve ana düğmede. Ekranda tek ana iş: altta 4 sekme (Sunum · Oylama · Sonuç · Sayaç), her
# sekmede başparmağın altında TEK ana düğme (duruma göre değişir).
#
# Güvenlik notları (sunucu tarafı voting_server._admin_route):
#  - Sayfa dış kaynak YÜKLEMEZ (fontlar aynı kökenden /fonts/); tüm betikler CSP nonce'lu;
#    satır içi olay öznitelikleri (onclick=) YOK, her şey addEventListener.
#  - Token adresi açılır açılmaz history.replaceState ile /admin/ yapılır; oturum HttpOnly
#    çerezde. Her API isteği X-JamDeck-Admin: <oturumun CSRF değeri> başlığı taşır. Değer yalnız
#    üst düzey gezinmeyle (Sec-Fetch-Mode: navigate) açılan sayfaya gömülür: aynı kökendeki
#    başka bir sayfadaki (oy sayfası) olası bir XSS fetch('/admin/') ile onu OKUYAMAZ.
#    Origin denetimi sunucuda.
#  - Sunucudan gelen her metin (oyun adı, takım, jam adı) textContent / esc() ile basılır.
import json

try:
    from backend.fonts import FONT_FACE_CSS
    from backend.voter_page import _BASE_CSS, _HEAD_JS, _FAVICON
except ImportError:  # backend/ sys.path'te (testler, frozen build)
    from fonts import FONT_FACE_CSS
    from voter_page import _BASE_CSS, _HEAD_JS, _FAVICON

_CSS = r"""
html,body{overscroll-behavior-y:none}
.wrap{padding-bottom:calc(150px + env(safe-area-inset-bottom))}
.top .who small{font-weight:500; color:var(--muted)}
.conn{width:10px; height:10px; border-radius:50%; flex:none; background:var(--ok); margin:0 4px}
.conn.off{background:var(--bad)}
.band-off{display:none; align-items:center; gap:10px; padding:10px 16px; background:var(--ink); color:var(--sheet);
  font-size:14px; font-weight:600}
body.offline .band-off{display:flex}
.band-off .pulse{width:8px; height:8px; border-radius:50%; background:var(--bad); animation:nab 1.4s ease-in-out infinite}
@keyframes nab{50%{opacity:.25}}
.band-warn{display:none; padding:10px 16px; background:var(--tint); border-bottom:1px solid var(--rule); font-size:14px}
.band-warn.on{display:block}

/* ekranlar */
.scr{display:none}
body[data-scr="gate"] #scrGate, body[data-scr="ended"] #scrEnded, body[data-scr="boot"] #scrBoot{display:block}
body[data-scr="main"] .tabpanel.on{display:block}
body:not([data-scr="main"]) .dock, body:not([data-scr="main"]) .tabs{display:none}
.note{padding:36px 20px 24px; display:flex; flex-direction:column; gap:12px}
.note h1{font-size:26px; line-height:1.15}
.note p{color:var(--muted); font-size:15px; max-width:38ch}
/* eşleştirme: kod YALNIZ telefonda; masaüstünde onay */
.pair-code{margin:6px 0 2px; font:88px/.9 var(--f-num); letter-spacing:.08em; color:var(--stamp);
  font-variant-numeric:tabular-nums}
.pair-code.dim{color:var(--muted); opacity:.45}
.pair-wait{display:flex; align-items:center; gap:10px; font-size:15px; font-weight:600; color:var(--ink)}
.pair-wait .spin{width:14px; height:14px; border-radius:50%; border:2px solid var(--rule); border-top-color:var(--stamp);
  animation:spin 1s linear infinite; flex:none}
.pair-wait small{font-weight:500; color:var(--muted)}
#scrGate [hidden]{display:none!important}
.msg{min-height:22px; font-size:14px; font-weight:600; color:var(--bad)}
.msg.ok{color:var(--ok)}

/* "şimdi" kartı */
.now{display:grid; grid-template-columns:auto minmax(0,1fr); gap:2px 14px; align-items:center;
  padding:16px 16px 14px; border-bottom:2px solid var(--ink)}
.now-no{font:54px/.9 var(--f-num); color:var(--stamp)}
.now-no.dim{color:var(--muted)}
.now-st{display:flex; align-items:center; gap:8px; font-size:13px; color:var(--muted); font-weight:600; min-width:0}
.now-st i{width:9px; height:9px; border-radius:50%; background:var(--stamp); flex:none}
.now-st i.idle{background:transparent; box-shadow:inset 0 0 0 1.5px var(--rule)}
.now-name{grid-column:1 / -1; margin-top:6px; font:700 clamp(24px,7vw,30px)/1.12 var(--f-ui); letter-spacing:-.02em; overflow-wrap:anywhere}
.now-team{grid-column:1 / -1; font-size:14.5px; color:var(--muted); overflow-wrap:anywhere}
.now-team:empty{display:none}
.clock{grid-column:1 / -1; display:flex; align-items:baseline; justify-content:space-between; gap:12px; margin-top:10px;
  padding-top:10px; border-top:1px dashed var(--rule)}
.clock small{font-size:13px; color:var(--muted); font-weight:600}
.clock b{font:56px/1 var(--f-num); font-weight:400; letter-spacing:.01em}
.clock.over b{color:var(--bad)}
.clock.wait b{color:var(--muted)}

/* bölümler */
.sec{padding:14px 16px 4px}
.sec-h{display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:8px}
.sec-h h2{font-size:13px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; color:var(--muted)}
:lang(ja) .sec-h h2,:lang(tr) .sec-h h2{text-transform:none; letter-spacing:0}
.ghost{-webkit-appearance:none; appearance:none; min-height:44px; padding:6px 12px; display:inline-flex; align-items:center; gap:8px;
  border:1px solid var(--rule); border-radius:var(--r); background:var(--sheet); color:var(--ink); font-size:14.5px; font-weight:600}
.ghost:disabled{opacity:.45; cursor:not-allowed}
.ghost.danger{color:var(--bad)}
.ghost .ic{width:18px; height:18px}
.row-acts{display:flex; flex-wrap:wrap; gap:8px; padding:12px 16px 0}
.stepper{display:inline-flex; align-items:center; border:1px solid var(--rule); border-radius:var(--r); overflow:hidden}
.stepper button{-webkit-appearance:none; appearance:none; width:44px; height:44px; border:0; background:var(--sheet); display:grid; place-items:center}
.stepper b{min-width:64px; text-align:center; font:22px/1 var(--f-num); font-weight:400}
.stepper small{font:600 12px/1 var(--f-ui); color:var(--muted); margin-left:2px}
.kv{display:flex; align-items:center; justify-content:space-between; gap:12px; min-height:44px; border-top:1px solid var(--rule-soft); font-size:15px}
.kv:first-child{border-top:0}
.kv b{font:22px/1 var(--f-num); font-weight:400}
.seg{display:flex; border:1px solid var(--rule); border-radius:var(--r); overflow:hidden}
.seg button{-webkit-appearance:none; appearance:none; flex:1 1 0; min-width:0; min-height:44px; padding:4px 6px; border:0;
  border-left:1px solid var(--rule); background:var(--sheet); color:var(--ink); font-size:14px; font-weight:600}
.seg button:first-child{border-left:0}
.seg button[aria-pressed="true"]{background:var(--ink); color:var(--sheet)}
.seg button:disabled{opacity:.45}

/* sıra listesi */
.order{list-style:none}
.order li{border-top:1px solid var(--rule-soft); background:var(--sheet)}
.order li:last-child{border-bottom:1px solid var(--rule-soft)}
.o-row{-webkit-appearance:none; appearance:none; width:100%; min-height:56px; display:grid; grid-template-columns:42px minmax(0,1fr) 34px;
  align-items:center; gap:10px; padding:6px 12px 6px 14px; border:0; background:transparent; text-align:left}
.o-row.sel{background:var(--tint); box-shadow:inset 3px 0 0 var(--stamp)}
.o-no{font:20px/1 var(--f-num); color:var(--muted)}
.o-row.live .o-no,.o-row.sel .o-no{color:var(--stamp)}
.o-t{min-width:0; display:flex; flex-direction:column}
.o-name{font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.o-sub{font-size:12.5px; color:var(--muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.o-row.done .o-name{color:var(--muted); text-decoration:line-through; text-decoration-color:var(--rule)}
.stamp{width:26px; height:26px; border-radius:50%; display:grid; place-items:center; justify-self:end}
.stamp .ic{width:15px; height:15px}
.stamp.live{background:var(--accent); color:var(--accent-ink); box-shadow:inset 0 0 0 1px var(--accent-edge)}
.stamp.done{color:var(--muted); box-shadow:inset 0 0 0 1.5px var(--rule)}
.stamp.deferred{box-shadow:inset 0 0 0 1.5px var(--stamp); border:1.5px dashed transparent; color:var(--stamp)}
.stamp.broken{color:var(--bad)}
.stamp.next{color:var(--stamp)}
.order.editing .o-row{grid-template-columns:44px 36px minmax(0,1fr) 92px; padding-left:4px}
.grip{width:44px; height:48px; display:grid; place-items:center; color:var(--muted); touch-action:none; cursor:grab}
.mv{display:flex; gap:4px; justify-self:end}
.mv button{-webkit-appearance:none; appearance:none; width:44px; height:44px; border:1px solid var(--rule); border-radius:var(--r);
  background:var(--sheet); display:grid; place-items:center}
.mv button:disabled{opacity:.35}
.order li.dragging{position:relative; z-index:3; box-shadow:0 0 0 2px var(--stamp)}
.empty{padding:20px 16px; color:var(--muted); font-size:14.5px}

/* büyük sayılar */
.big{display:flex; align-items:baseline; gap:10px; padding:16px 16px 6px}
.big b{font:64px/.95 var(--f-num); font-weight:400; color:var(--stamp)}
.big span{font-size:15px; color:var(--muted); font-weight:600}
.state{display:inline-flex; align-items:center; gap:8px; margin:14px 16px 0; padding:6px 12px; border-radius:999px; font-size:14px; font-weight:700;
  box-shadow:inset 0 0 0 1.5px var(--rule)}
.state.on{box-shadow:inset 0 0 0 1.5px var(--stamp); color:var(--stamp)}
.state .ic{width:16px; height:16px}
.reveal{margin:12px 16px 0; padding:14px; border:1px solid var(--rule); border-radius:var(--r); display:grid; grid-template-columns:auto minmax(0,1fr); gap:4px 14px; align-items:center}
.reveal .rk{font:48px/.9 var(--f-num); color:var(--stamp); grid-row:span 2}
.reveal b{font-size:19px; overflow-wrap:anywhere}
.reveal small{color:var(--muted); font-size:13.5px}

/* alt: ana düğme + sekmeler */
.dock{position:fixed; left:0; right:0; bottom:calc(60px + env(safe-area-inset-bottom)); z-index:10; max-width:480px; margin:0 auto;
  padding:10px max(16px, env(safe-area-inset-right)) 10px max(16px, env(safe-area-inset-left)); background:var(--sheet); border-top:1px solid var(--rule)}
.dock .btn{width:100%; justify-content:space-between; text-align:left; padding-left:18px; padding-right:18px}
.dock .btn .b-t{display:flex; flex-direction:column; align-items:flex-start; min-width:0}
.dock .btn .b-t small{font-weight:500; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:100%}
.dock .btn.loading{opacity:.7}
.dock .btn.loading .ic{animation:spin 1s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.dock .btn:disabled:not(.loading){background:var(--rule-soft); color:var(--muted); border:1px dashed var(--rule); font-weight:600}
.tabs{position:fixed; left:0; right:0; bottom:0; z-index:11; max-width:480px; margin:0 auto; display:grid; grid-template-columns:repeat(4,1fr);
  background:var(--sheet); border-top:1px solid var(--rule); padding-bottom:env(safe-area-inset-bottom)}
.tabs button{-webkit-appearance:none; appearance:none; height:60px; border:0; background:transparent; color:var(--muted);
  display:flex; flex-direction:column; align-items:center; justify-content:center; gap:3px; font-size:12px; font-weight:600; position:relative}
.tabs button .ic{width:22px; height:22px}
.tabs button[aria-selected="true"]{color:var(--ink)}
.tabs button[aria-selected="true"]::before{content:""; position:absolute; top:0; left:22%; right:22%; height:3px; background:var(--stamp); border-radius:0 0 2px 2px}
.tabs .dotb{position:absolute; top:10px; left:calc(50% + 8px); width:8px; height:8px; border-radius:50%; background:var(--stamp)}
.tabs .dotb[hidden]{display:none}

/* onay sayfası */
.sheet-bd{position:fixed; inset:0; z-index:40; background:rgba(0,0,0,.45); display:flex; align-items:flex-end; justify-content:center}
.sheet-bd[hidden]{display:none}
.sheet{width:100%; max-width:480px; background:var(--sheet); border-top:3px solid var(--bad); padding:20px 16px calc(16px + env(safe-area-inset-bottom));
  display:flex; flex-direction:column; gap:10px}
.sheet h2{font-size:21px}
.sheet p{color:var(--muted); font-size:15px}
.sheet .acts{display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:6px}
.btn.danger{background:var(--bad); border-color:var(--bad); color:#fff; font-weight:700}
"""

_ICONS = r"""<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/></symbol>
  <symbol id="i-moon" viewBox="0 0 24 24"><path d="M19 14.5A7.5 7.5 0 0 1 9.5 5 7.5 7.5 0 1 0 19 14.5z"/></symbol>
  <symbol id="i-play" viewBox="0 0 24 24"><path d="M7 5l12 7-12 7z"/></symbol>
  <symbol id="i-stop" viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="1"/></symbol>
  <symbol id="i-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/></symbol>
  <symbol id="i-right" viewBox="0 0 24 24"><path d="M4.5 12h15M13.5 5.5L20 12l-6.5 6.5"/></symbol>
  <symbol id="i-left" viewBox="0 0 24 24"><path d="M19.5 12h-15M10.5 5.5L4 12l6.5 6.5"/></symbol>
  <symbol id="i-skip" viewBox="0 0 24 24"><path d="M5 6l8 6-8 6zM17 6v12"/></symbol>
  <symbol id="i-check" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></symbol>
  <symbol id="i-alert" viewBox="0 0 24 24"><path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/></symbol>
  <symbol id="i-lock" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="1.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></symbol>
  <symbol id="i-unlock" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="1.5"/><path d="M8 11V8a4 4 0 0 1 7.6-1.7"/></symbol>
  <symbol id="i-trophy" viewBox="0 0 24 24"><path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8.5 20h7"/></symbol>
  <symbol id="i-users" viewBox="0 0 24 24"><circle cx="9" cy="9" r="3"/><path d="M3.5 19c.8-3 3-4.5 5.5-4.5s4.7 1.5 5.5 4.5"/><path d="M15.5 6.2a3 3 0 0 1 0 5.6M17 14.8c1.7.5 2.9 1.9 3.5 4.2"/></symbol>
  <symbol id="i-grip" viewBox="0 0 24 24"><path d="M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01" stroke-width="3"/></symbol>
  <symbol id="i-up" viewBox="0 0 24 24"><path d="M6 14l6-6 6 6"/></symbol>
  <symbol id="i-down" viewBox="0 0 24 24"><path d="M6 10l6 6 6-6"/></symbol>
  <symbol id="i-minus" viewBox="0 0 24 24"><path d="M6 12h12"/></symbol>
  <symbol id="i-plus" viewBox="0 0 24 24"><path d="M12 6v12M6 12h12"/></symbol>
  <symbol id="i-x" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></symbol>
  <symbol id="i-list" viewBox="0 0 24 24"><path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/></symbol>
  <symbol id="i-qr" viewBox="0 0 24 24"><rect x="4" y="4" width="6" height="6"/><rect x="14" y="4" width="6" height="6"/><rect x="4" y="14" width="6" height="6"/><path d="M14 14h2v2h-2zM18 18h2v2h-2zM14 18h2M18 14h2"/></symbol>
  <symbol id="i-rotate" viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.3-5.7"/><path d="M4 4v4h4"/></symbol>
  <symbol id="i-hourglass" viewBox="0 0 24 24"><path d="M7 4h10M7 20h10M8 4c0 5 8 5 8 8s-8 3-8 8M16 4c0 5-8 5-8 8s8 3 8 8"/></symbol>
  <symbol id="i-ballot" viewBox="0 0 24 24"><rect x="4" y="10" width="16" height="10" rx="1"/><path d="M8 10V4h8v6M10 7h4"/></symbol>
  <symbol id="i-chev" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></symbol>
</svg>"""

_BODY = r"""</style></head>
<body data-scr="boot">
""" + _ICONS + r"""
<div class="wrap">
  <header class="top">
    <span class="jam-mark" id="jamMark" aria-hidden="true"></span>
    <span class="who"><b id="jamName">__JAM__</b><span class="dot" aria-hidden="true">·</span><span id="whoAdm"></span></span>
    <span class="conn" id="conn" role="img"></span>
    <label class="lang"><span class="lang-code" id="langCode" aria-hidden="true"></span><select class="lang-sel" id="langSel" aria-label="Language"></select></label>
    <button class="iconbtn" id="modeBtn" type="button"><svg class="ic"><use id="modeIc" href="#i-sun"/></svg></button>
  </header>
  <div class="band-off" id="bandOff" role="status" aria-live="polite"><span class="pulse" aria-hidden="true"></span><span id="offTxt"></span></div>
  <div class="band-warn" id="bandWarn" role="status"></div>

  <section class="scr" id="scrBoot"><div class="note"><p id="bootTxt">…</p></div></section>

  <section class="scr" id="scrGate">
    <div class="note" id="pairBox">
      <span class="pict-s" aria-hidden="true"><svg class="ic"><use href="#i-lock"/></svg></span>
      <h1 id="pairTitle"></h1>
      <p id="pairHint"></p>
      <div class="pair-code" id="pairCode" aria-live="polite"></div>
      <p class="pair-wait" id="pairWait" role="status"><span class="spin" aria-hidden="true"></span><span id="pairWaitT"></span><small id="pairLeft"></small></p>
      <p class="msg" id="pairMsg" role="alert"></p>
      <button class="btn primary" id="pairRetry" type="button" hidden><svg class="ic" aria-hidden="true"><use href="#i-rotate"/></svg><span id="pairRetryT"></span></button>
    </div>
  </section>

  <section class="scr" id="scrEnded">
    <div class="note"><span class="pict-s" aria-hidden="true"><svg class="ic"><use href="#i-lock"/></svg></span>
      <h1 id="endTitle"></h1><p id="endHint"></p></div>
  </section>

  <section class="tabpanel scr" id="tp-present" role="tabpanel" aria-labelledby="tab-present"></section>
  <section class="tabpanel scr" id="tp-vote" role="tabpanel" aria-labelledby="tab-vote"></section>
  <section class="tabpanel scr" id="tp-results" role="tabpanel" aria-labelledby="tab-results"></section>
  <section class="tabpanel scr" id="tp-timer" role="tabpanel" aria-labelledby="tab-timer"></section>
</div>

<div class="dock" id="dock"><button class="btn primary go" id="mainBtn" type="button"></button></div>
<nav class="tabs" role="tablist" id="tabs">
  <button type="button" role="tab" id="tab-present" data-tab="present" aria-controls="tp-present"><svg class="ic"><use href="#i-play"/></svg><span data-k="tab_present"></span><i class="dotb" id="dot-present" hidden></i></button>
  <button type="button" role="tab" id="tab-vote" data-tab="vote" aria-controls="tp-vote"><svg class="ic"><use href="#i-ballot"/></svg><span data-k="tab_vote"></span></button>
  <button type="button" role="tab" id="tab-results" data-tab="results" aria-controls="tp-results"><svg class="ic"><use href="#i-trophy"/></svg><span data-k="tab_results"></span><i class="dotb" id="dot-results" hidden></i></button>
  <button type="button" role="tab" id="tab-timer" data-tab="timer" aria-controls="tp-timer"><svg class="ic"><use href="#i-hourglass"/></svg><span data-k="tab_timer"></span></button>
</nav>

<div class="sheet-bd" id="sheet" hidden><div class="sheet" role="alertdialog" aria-modal="true" aria-labelledby="shT" aria-describedby="shB">
  <h2 id="shT"></h2><p id="shB"></p>
  <div class="acts"><button class="btn" id="shNo" type="button"></button><button class="btn danger" id="shYes" type="button"></button></div>
</div></div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script nonce="__NONCE__">
"use strict";
var A=__STRINGS__, LANGS=__LANGS__, LANG_DEFAULT=__LANG__, CSRF=__CSRF__;
var LANG=(function(){try{var s=localStorage.getItem('jamdeck_admin_lang');return (s&&A[s])?s:(A[LANG_DEFAULT]?LANG_DEFAULT:'en');}catch(e){return A[LANG_DEFAULT]?LANG_DEFAULT:'en';}})();
var ST=null, TAB='present', BUSY=false, DRAG=false, EDIT=null, MIN=null, HRS=null, DEPTH=null, RECV=0, OFFSET=0, FAILS=0, TIMER=null, STOPPED=false;
try{ var t0=sessionStorage.getItem('jamdeck_admin_tab'); if(t0) TAB=t0; }catch(e){}
function $(id){ return document.getElementById(id); }
function T(k){ var d=A[LANG]||{}; return d[k]||(A.en||{})[k]||k; }
function F(k,o){ return T(k).replace(/\{(\w+)\}/g,function(m,x){ return o&&o[x]!=null?o[x]:m; }); }
function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
function ic(n){ return '<svg class="ic" aria-hidden="true"><use href="#i-'+n+'"/></svg>'; }
function pad2(n){ n=String(n==null?'':n); return n.length<2?('0'+n):n; }
function mmss(s){ s=Math.max(0,Math.round(s||0)); return pad2(Math.floor(s/60))+':'+pad2(s%60); }
function hms(ms){ var s=Math.max(0,Math.ceil(ms/1000)), h=Math.floor(s/3600), m=Math.floor(s/60)%60; return pad2(h)+':'+pad2(m)+':'+pad2(s%60); }

/* ---------- görünüm / dil ---------- */
var R=document.documentElement;
function syncMode(){ var light=R.classList.contains('light');
  $('modeIc').setAttribute('href', light?'#i-moon':'#i-sun');
  var mt=document.querySelector('meta[name=theme-color]'); if(mt) mt.setAttribute('content', light?'#ffffff':'#1b1d24'); }
$('modeBtn').addEventListener('click',function(){ R.classList.toggle('light'); var light=R.classList.contains('light');
  try{ localStorage.setItem('jamdeck_admin_mode',light?'light':'dark'); }catch(e){} if(window.jdInk) jdInk(); syncMode(); });
(function(){ var s=$('langSel'); LANGS.forEach(function(l){ var o=document.createElement('option'); o.value=l.code; o.textContent=l.name; s.appendChild(o); });
  s.addEventListener('change',function(){ LANG=s.value; try{ localStorage.setItem('jamdeck_admin_lang',LANG); }catch(e){} applyLang(); render(); }); })();
function applyLang(){
  R.setAttribute('lang',LANG); $('langSel').value=LANG; $('langCode').textContent=LANG.toUpperCase();
  $('langSel').setAttribute('aria-label',T('language')); $('modeBtn').setAttribute('aria-label',T('mode')); $('modeBtn').title=T('mode');
  $('whoAdm').textContent=T('title'); document.title=T('title')+' · '+$('jamName').textContent;
  Array.prototype.forEach.call(document.querySelectorAll('[data-k]'),function(n){ n.textContent=T(n.getAttribute('data-k')); });
  $('pairTitle').textContent=T('pair_title'); $('pairHint').textContent=T('pair_hint'); $('pairRetryT').textContent=T('pair_retry');
  if(document.body.getAttribute('data-scr')==='gate') gateRender();
  $('endTitle').textContent=T('ended_title'); $('endHint').textContent=T('ended_hint'); $('offTxt').textContent=T('offline');
  $('shNo').textContent=T('cancel');
  $('conn').setAttribute('aria-label',document.body.classList.contains('offline')?T('offline'):T('online'));
}
(function(){ var n=$('jamName').textContent.trim(), w=n.split(/\s+/).filter(Boolean);
  $('jamMark').textContent=(w.length>1?w[0][0]+w[1][0]:(w[0]||'').slice(0,2)).toUpperCase(); })();

/* ---------- ağ ---------- */
function req(path,body){
  var o={method:body?'POST':'GET', headers:{'X-JamDeck-Admin':CSRF}, credentials:'same-origin', cache:'no-store'};
  if(body){ o.headers['Content-Type']='application/json'; o.body=JSON.stringify(body); }
  return fetch(path,o).then(function(r){ return r.json().catch(function(){ return {}; }).then(function(j){ j=j||{}; j._s=r.status; return j; }); });
}
function setScr(s){ document.body.setAttribute('data-scr',s); }
function online(on){ document.body.classList.toggle('offline',!on); $('conn').classList.toggle('off',!on);
  $('conn').setAttribute('aria-label',on?T('online'):T('offline')); }
function schedule(ms){ clearTimeout(TIMER); if(!STOPPED) TIMER=setTimeout(poll,ms); }
function poll(){
  req('/admin/api/state').then(function(j){
    if(j._s===200&&j.ok){ FAILS=0; online(true); apply(j); schedule(document.hidden?4000:1000); return; }
    online(true);
    if(j._s===401&&j.error==='pair'){ gateFromServer(j); return; }   /* eşleştirme döngüsü kendi yoklar */
    if(j._s===401||j._s===404){ STOPPED=true; setScr('ended'); return; }
    if(j._s===429){ schedule(5000); return; }
    schedule(3000);
  }).catch(function(){ FAILS++; online(false); schedule(Math.min(8000,1000*Math.pow(2,Math.min(3,FAILS-1)))); });
}
document.addEventListener('visibilitychange',function(){ if(!document.hidden&&!STOPPED) poll(); });
window.addEventListener('online',function(){ if(!STOPPED) poll(); });

/* ---------- eşleştirme: kod telefonda, onay masaüstünde ----------
   İstek anahtarı (key) YALNIZ bu sayfanın belleğinde: yenilenince yeni istek açılır.
   Onaylanan isteği yalnız anahtarı bilen sayfa sahiplenir (claim) → yeni oturum çerezi. */
var PAIR={key:null, code:null, until:0, st:'', wait:0}, PT=null, PTick=null;
function gateRender(){
  var P=PAIR, st=P.st, pend=(st==='pending');
  $('pairCode').textContent=P.code||'····'; $('pairCode').classList.toggle('dim',!pend);
  $('pairWait').hidden=!pend; $('pairWaitT').textContent=T('pair_wait');
  var left=Math.max(0,Math.ceil((P.until-Date.now())/1000)); $('pairLeft').textContent=pend&&P.until?F('pair_left',{n:left}):'';
  var m={rejected:'pair_rejected',expired:'pair_expired',busy:'pair_busy',too_many:'too_many',cooldown:'pair_cooldown'}[st];
  $('pairMsg').textContent=m?F(m,{n:P.wait||''}):'';
  $('pairRetry').hidden=pend||st==='';
}
function gate(st,extra){ clearTimeout(TIMER); PAIR.st=st; if(extra) for(var k in extra) PAIR[k]=extra[k];
  if(st!=='pending'){ PAIR.key=null; clearTimeout(PT); }
  if(document.body.getAttribute('data-scr')!=='gate') setScr('gate');
  clearInterval(PTick); if(st==='pending') PTick=setInterval(gateRender,1000);
  gateRender(); }
function ended(){ STOPPED=true; clearTimeout(PT); clearInterval(PTick); setScr('ended'); }
/* sunucunun bildirdiği durum (sayfa yeni açıldı / yenilendi) */
function gateFromServer(j){
  if(PAIR.key&&PAIR.st==='pending') return pairPoll();
  var s=j.status||'none';
  if(s==='rejected'||s==='expired'){ PAIR.code=j.code||null; gate(s); return; }
  pairNew();   /* yeni oturum ya da anahtarı kaybedilmiş (yenilenmiş) bekleyen istek */
}
function pairNew(){
  clearTimeout(PT); $('pairRetry').disabled=true;
  req('/admin/api/pair',{}).then(function(j){ $('pairRetry').disabled=false; online(true);
    if(j.ok){ PAIR.key=j.key; PAIR.code=j.code; PAIR.until=Date.now()+(j.ttl||120)*1000; gate('pending'); PT=setTimeout(pairPoll,1500); return; }
    if(j._s===404||j.error==='auth'){ ended(); return; }
    if(j.error==='authed'){ setScr('boot'); poll(); return; }
    PAIR.code=null; gate(j.error==='cooldown'?'cooldown':j.error==='busy'?'busy':'expired',{wait:j.wait||0});
  }).catch(function(){ $('pairRetry').disabled=false; online(false); PT=setTimeout(pairNew,3000); });
}
function pairPoll(){
  clearTimeout(PT); if(!PAIR.key) return;
  req('/admin/api/claim',{key:PAIR.key}).then(function(j){ online(true);
    if(j.ok){ PAIR={key:null,code:null,until:0,st:'',wait:0}; clearInterval(PTick); setScr('boot'); poll(); return; }
    if(j._s===404||j.error==='auth'){ ended(); return; }
    if(j.error==='pending'||j.error==='approved'){ if(j.ttl!=null) PAIR.until=Date.now()+j.ttl*1000;
      PT=setTimeout(pairPoll,document.hidden?4000:1500); return; }
    gate(j.error==='too_many'?'too_many':j.error==='rejected'?'rejected':'expired');
  }).catch(function(){ online(false); PT=setTimeout(pairPoll,3000); });
}
$('pairRetry').addEventListener('click',function(){ if(!this.disabled) pairNew(); });

/* ---------- durum ---------- */
function apply(j){
  ST=j; RECV=Date.now(); OFFSET=(j.now||0)*1000-RECV;
  var d=j.desk||{};
  if(MIN==null&&d.minutes) MIN=d.minutes;
  if(HRS==null) HRS=(d.cd&&d.cd.hours)||48;
  if(document.body.getAttribute('data-scr')!=='main') setScr('main');
  var w=$('bandWarn'), msg='';
  if(j.deskAge==null||j.deskAge>15) msg=T('desk_off');
  w.textContent=msg; w.classList.toggle('on',!!msg);
  if(!DRAG) render();   /* sürüklerken satırları yeniden çizme */
}
function games(){ return ((ST&&ST.desk&&ST.desk.games)||[]); }
function byId(id){ var g=games(); for(var i=0;i<g.length;i++) if(g[i].id===id) return g[i]; return null; }
function gl(g){ return g?pad2(g.no)+' '+g.name:''; }

/* sahnedeki süre (masaüstü raporu + o andan beri geçen süre) */
function liveRemaining(){ var d=ST.desk||{}, tm=d.timer; if(!tm) return null;
  var r=tm.remaining||0; if(tm.state==='running') r-= (ST.deskAge||0)+(Date.now()-RECV)/1000; return Math.max(0,r); }

/* ---------- sekme: Sunum ---------- */
function renderPresent(){
  var d=ST.desk||{}, live=byId(d.liveId), sel=byId(d.selectedId), cur=live||sel, nx=byId(d.nextId), tm=d.timer||null;
  var h='', st=cur?(cur.st||'queue'):'';
  if(!games().length){ $('tp-present').innerHTML='<p class="empty">'+esc(T('no_games'))+'</p>'; return {disabled:true, label:T('start'), icon:'play'}; }
  var lab=live?T('on_stage'):(st==='done'?T('done'):st==='deferred'?T('deferred'):st==='broken'?T('problem'):T('selected'));
  h+='<div class="now"><span class="now-no'+(live?'':' dim')+'">'+esc(cur?pad2(cur.no):'--')+'</span>'
    +'<span class="now-st"><i class="'+(live?'':'idle')+'"></i>'+esc(lab)+(d.liveManual&&live?' · '+esc(T('manual')):'')+'</span>'
    +'<h1 class="now-name">'+esc(cur?cur.name:'—')+'</h1><p class="now-team">'+esc(cur?cur.team:'')+'</p>';
  if(live){ var tst=tm?tm.state:'', k=tst==='loading'?'game_loading':tst==='waiting'?'gate_wait':tst==='over'?'time_over':'time_left';
    var rem=tst==='over'?0:(tm&&tst!=='loading'?liveRemaining():null);
    h+='<div class="clock'+(tst==='over'?' over':(tst==='waiting'||tst==='loading')?' wait':'')+'"><small>'+esc(T(k))+'</small><b id="liveClock">'+(rem==null?'--:--':mmss(rem))+'</b></div>'; }
  h+='</div>';
  // ikincil eylemler
  var acts='';
  if(!live&&cur&&st!=='done') acts+='<span class="stepper" role="group" aria-label="'+esc(T('minutes'))+'"><button type="button" data-min="-0.5" aria-label="−">'+ic('minus')+'</button><b>'+esc(String(MIN||5))+'<small>'+esc(T('min'))+'</small></b><button type="button" data-min="0.5" aria-label="+">'+ic('plus')+'</button></span>';
  if(live) acts+='<button class="ghost danger" type="button" data-act="present.close" data-confirm="close_game">'+ic('x')+esc(T('close_game'))+'</button>';
  if(!live&&cur&&(st==='queue'||st==='next'||st==='broken')) acts+='<button class="ghost" type="button" data-act="present.skip" data-gid="'+esc(cur.id)+'">'+ic('skip')+esc(T('skip'))+'</button>';
  if(!live&&cur&&st==='deferred') acts+='<button class="ghost" type="button" data-act="present.undefer" data-gid="'+esc(cur.id)+'">'+ic('rotate')+esc(T('undefer'))+'</button>';
  if(acts) h+='<div class="row-acts">'+acts+'</div>';
  // sahne
  var view=d.screen==='qr'?'qr':d.screen==='countdownstage'?'countdown':(d.screen==='launcher'&&d.staged)?'present':'off';
  var sb=function(v,k){ return '<button type="button" data-act="stage.show" data-view="'+v+'" aria-pressed="'+(view===v)+'">'+esc(T(k))+'</button>'; };
  h+='<div class="sec"><div class="sec-h"><h2>'+esc(T('stage'))+'</h2></div><div class="seg" role="group" aria-label="'+esc(T('stage'))+'">'
    +sb('present',live?'stage_present':'stage_inter')+sb('qr','stage_qr')+sb('off','stage_off')+'</div></div>';
  // sıra
  var list=EDIT?EDIT.map(byId).filter(Boolean):games();
  h+='<div class="sec"><div class="sec-h"><h2>'+esc(T('order'))+'</h2>'
    +(EDIT?'<span><button class="ghost" type="button" id="ordCancel">'+esc(T('cancel'))+'</button> <button class="ghost" type="button" data-act="present.order">'+ic('check')+esc(T('save_order'))+'</button></span>'
          :'<button class="ghost" type="button" id="ordEdit">'+ic('list')+esc(T('edit_order'))+'</button>')+'</div></div>';
  var STI={live:'play',done:'check',deferred:'skip',broken:'alert',next:'right'};
  h+='<ol class="order'+(EDIT?' editing':'')+'" id="orderList">'+list.map(function(g,i){
    var s=String(g.st||'queue').replace(/[^a-z_]/g,''), isSel=g.id===(d.liveId||d.selectedId);
    if(EDIT) return '<li data-id="'+esc(g.id)+'"><div class="o-row"><span class="grip" aria-hidden="true">'+ic('grip')+'</span><span class="o-no">'+pad2(i+1)+'</span>'
      +'<span class="o-t"><span class="o-name">'+esc(g.name)+'</span><span class="o-sub">'+esc(g.team||'')+'</span></span>'
      +'<span class="mv"><button type="button" data-mv="-1" aria-label="'+esc(T('move_up')+': '+g.name)+'"'+(i?'':' disabled')+'>'+ic('up')+'</button>'
      +'<button type="button" data-mv="1" aria-label="'+esc(T('move_down')+': '+g.name)+'"'+(i<list.length-1?'':' disabled')+'>'+ic('down')+'</button></span></div></li>';
    return '<li><button type="button" class="o-row '+esc(s)+(isSel?' sel':'')+'" data-act="present.select" data-gid="'+esc(g.id)+'"'+(isSel?' aria-current="true"':'')+'>'
      +'<span class="o-no">'+esc(pad2(g.no))+'</span><span class="o-t"><span class="o-name">'+esc(g.name)+'</span><span class="o-sub">'+esc([g.team, T(s==='queue'?'queue':s==='broken'?'problem':s==='next'?'up_next':s==='live'?'on_stage':s)].filter(Boolean).join(' · '))+'</span></span>'
      +'<span class="stamp '+esc(s)+'">'+(STI[s]?ic(STI[s]):'')+'</span></button></li>';
  }).join('')+'</ol>';
  $('tp-present').innerHTML=h;
  if(EDIT) wireDrag();
  // ana düğme
  if(live){
    /* oyun penceresi henüz gelmedi: süre başlatılamaz (masaüstü no_gate döner) */
    if(tm&&tm.state==='loading') return {disabled:true, label:T('timer_start'), sub:T('game_loading'), icon:'clock'};
    if(tm&&tm.state==='waiting') return {act:'timer.start', label:T('timer_start'), icon:'clock'};
    return {act:'present.finish', label:T('finish'), sub:nx?F('next_is',{g:gl(nx)}):'', icon:'stop'};
  }
  if(!cur) return {disabled:true,label:T('start'),icon:'play'};
  if(st==='done') return nx?{act:'present.select', args:{gameId:nx.id}, label:T('go_next'), sub:gl(nx), icon:'right'}:{disabled:true,label:T('all_done'),icon:'check'};
  if(cur.problem&&!cur.manualOk) return {disabled:true,label:T('unplayable'),icon:'alert'};
  return {act:'present.start', args:{gameId:cur.id, minutes:MIN||5}, label:cur.problem?T('start_manual'):T('start'), sub:gl(cur), icon:'play'};
}

/* sürükle-bırak (tutamaç) + oklar: yalnız yerel EDIT dizisi; "Sırayı kaydet" gönderir */
function wireDrag(){
  var ol=$('orderList'); if(!ol) return;
  Array.prototype.forEach.call(ol.querySelectorAll('.grip'),function(gr){
    gr.addEventListener('pointerdown',function(e){
      var li=gr.closest('li'); if(!li) return; e.preventDefault();
      try{ gr.setPointerCapture(e.pointerId); }catch(x){}
      li.classList.add('dragging'); DRAG=true; var lastY=e.clientY;
      /* sürüklenen satır yerinde kalır, komşusu taşınır (taşınan düğüm işaretçi yakalamasını kaybeder);
         dinleyiciler pencerede: yakalama düşse de bırakma kaçmaz */
      var mv=function(ev){ if(ev.pointerId!==e.pointerId) return; var dy=ev.clientY-lastY, h=li.offsetHeight||56;
        if(dy>h*0.6&&li.nextElementSibling){ ol.insertBefore(li.nextElementSibling,li); lastY+=h; }
        else if(dy<-h*0.6&&li.previousElementSibling){ ol.insertBefore(li.previousElementSibling,li.nextElementSibling); lastY-=h; } };
      var up=function(ev){ if(ev.pointerId!==e.pointerId) return;
        window.removeEventListener('pointermove',mv); window.removeEventListener('pointerup',up); window.removeEventListener('pointercancel',up);
        li.classList.remove('dragging'); DRAG=false;
        EDIT=Array.prototype.map.call(ol.children,function(x){ return x.getAttribute('data-id'); }); render(); };
      window.addEventListener('pointermove',mv); window.addEventListener('pointerup',up); window.addEventListener('pointercancel',up);
    });
  });
}

/* ---------- sekme: Oylama ---------- */
function renderVote(){
  var v=ST.voting||{}, d=ST.desk||{}, live=byId(d.liveId), closed=!!v.closed;
  var h='<span class="state'+(closed?'':' on')+'">'+ic(closed?'lock':'unlock')+esc(T(closed?'vote_closed':'vote_open'))+'</span>';
  h+='<div class="big"><b>'+esc(String(v.people||0))+'</b><span>'+esc(T('people'))+'</span></div>';
  h+='<div class="sec">';
  h+='<div class="kv"><span>'+esc(T('active'))+'</span><b>'+esc(String(v.active||0))+'</b></div>';
  h+='<div class="kv"><span>'+esc(T('votes'))+'</span><b>'+esc(String(v.votes||0))+'</b></div>';
  if(live) h+='<div class="kv"><span>'+esc(T('this_game')+' · '+gl(live))+'</span><b>'+esc(String(v.liveVotes||0))+'</b></div>';
  var g=v.groups||{}; Object.keys(g).forEach(function(k){ h+='<div class="kv"><span>'+esc(g[k].label)+'</span><b>'+esc(String(g[k].n||0))+'</b></div>'; });
  h+='</div>';
  var onQr=d.screen==='qr';
  // hangi grubun QR'ı sahneye çıksın (jüri / seyirci / ekip…): birden çok grup varsa seçilir
  var qg=(d.qr&&d.qr.groups)||[];
  if(qg.length>1){ h+='<div class="sec"><div class="sec-h"><h2>'+esc(T('qr_stage'))+'</h2></div><div class="seg" role="group" aria-label="'+esc(T('qr_stage'))+'">';
    qg.forEach(function(x){ h+='<button type="button" data-act="stage.show" data-view="qr" data-group="'+esc(x.k)+'" aria-pressed="'+(onQr&&d.qr.cur===x.k)+'">'+esc(x.label)+'</button>'; });
    h+='</div></div>'; }
  if(onQr||qg.length<=1) h+='<div class="row-acts"><button class="ghost" type="button" data-act="stage.show" data-view="'+(onQr?'off':'qr')+'">'+ic(onQr?'x':'qr')+esc(T(onQr?'stage_leave':'qr_stage'))+'</button></div>';
  $('tp-vote').innerHTML=h;
  return closed?{act:'vote.open',label:T('vote_reopen'),icon:'unlock'}:{act:'vote.close',confirm:'vote_close',label:T('vote_close'),icon:'lock'};
}

/* ---------- sekme: Sonuç ---------- */
function renderResults(){
  var v=ST.voting||{}, d=ST.desk||{}, c=d.cer||{}, n=v.ranked||0, h='';
  if(c.on){
    h+='<div class="big"><b>'+esc(String(c.pos||0))+'</b><span>/ '+esc(String(c.depth||0))+' · '+esc(T('revealed'))+'</span></div>';
    /* eşit puan = aynı sıra: o adımda açılan her oyun aynı numarayla */
    if(c.pos>0&&c.rank){ var its=(c.items&&c.items.length)?c.items:[{name:c.name,team:c.team}];
      for(var ii=0;ii<its.length;ii++) h+='<div class="reveal"><span class="rk">'+esc(String(c.rank))+'</span><b>'+esc(its[ii].name||'')+'</b><small>'+esc(its[ii].team||'')+'</small></div>'; }
    else h+='<p class="empty">'+esc(T('cer_intro'))+'</p>';
    h+='<div class="row-acts"><button class="ghost" type="button" data-act="cer.prev"'+(c.pos>0?'':' disabled')+'>'+ic('left')+esc(T('cer_prev'))+'</button>'
      +'<button class="ghost" type="button" data-act="cer.all">'+ic('list')+esc(T('cer_all'))+'</button>'
      +'<button class="ghost" type="button" data-act="cer.exit">'+ic('x')+esc(T('cer_exit'))+'</button></div>';
    $('tp-results').innerHTML=h;
    if((c.pos||0)>=(c.depth||0)) return {act:'cer.all',label:T('cer_all'),icon:'list'};
    return {act:'cer.next',label:T('cer_next'),sub:F('cer_next_rank',{n:(c.depth||0)-(c.pos||0)}),icon:'right'};
  }
  if(!v.closed){
    h+='<span class="state on">'+ic('unlock')+esc(T('vote_open'))+'</span><p class="empty">'+esc(T('finalize_hint'))+'</p>';
    $('tp-results').innerHTML=h;
    return {act:'vote.close',chain:'results.open',confirm:'vote_close',label:T('finalize'),icon:'lock'};
  }
  if(DEPTH==null||DEPTH>n) DEPTH=Math.max(1,Math.min(5,n||1));
  h+='<span class="state">'+ic('lock')+esc(F('res_ready',{n:n}))+'</span>';
  if(n){
    var opts=[3,5,n].filter(function(x,i,a){ return x>=1&&x<=n&&a.indexOf(x)===i; });
    h+='<div class="sec"><div class="sec-h"><h2>'+esc(T('depth'))+'</h2></div><div class="seg" role="group" aria-label="'+esc(T('depth'))+'">'
      +opts.map(function(x){ return '<button type="button" data-depth="'+x+'" aria-pressed="'+(DEPTH===x)+'">'+(x===n&&x!==3&&x!==5?esc(F('depth_all',{n:x})):esc(String(x)))+'</button>'; }).join('')+'</div></div>';
  } else h+='<p class="empty">'+esc(T('no_votes'))+'</p>';
  var onRes=d.screen==='results';
  h+='<div class="row-acts">'+(onRes?'':'<button class="ghost" type="button" data-act="results.open">'+ic('trophy')+esc(T('results_gate'))+'</button>')
    +'<button class="ghost" type="button" data-act="vote.open">'+ic('unlock')+esc(T('vote_reopen'))+'</button></div>';
  $('tp-results').innerHTML=h;
  return n?{act:'cer.start',args:{depth:DEPTH},label:T('cer_start'),sub:F('depth_n',{n:DEPTH}),icon:'trophy'}:{disabled:true,label:T('cer_start'),icon:'trophy'};
}

/* ---------- sekme: Sayaç ---------- */
function cdNow(){ var c=(ST.desk||{}).cd||{}, now=Date.now()+OFFSET;
  if(!c.startMs) return {phase:'idle',ms:0};
  if(now<c.startMs) return {phase:'pre',ms:c.startMs-now};
  if(now<c.endMs) return {phase:'main',ms:c.endMs-now};
  return {phase:'done',ms:0}; }
function renderTimer(){
  var d=ST.desk||{}, s=cdNow(), h='';
  var k={idle:'cd_idle',pre:'cd_pre',main:'cd_main',done:'cd_done'}[s.phase];
  h+='<div class="now"><span class="now-st"><i class="'+(s.phase==='main'?'':'idle')+'"></i>'+esc(T(k))+'</span><span></span>'
    +'<div class="clock'+(s.phase==='done'?' over':s.phase==='idle'?' wait':'')+'"><small>'+esc(T('tab_timer'))+'</small><b id="cdClock">'+(s.phase==='idle'?'00:00:00':hms(s.ms))+'</b></div></div>';
  var running=s.phase==='pre'||s.phase==='main';
  h+='<div class="row-acts">';
  if(!running) h+='<span class="stepper" role="group" aria-label="'+esc(T('cd_hours'))+'"><button type="button" data-hrs="-1" aria-label="−">'+ic('minus')+'</button><b>'+esc(String(HRS))+'<small>'+esc(T('hour'))+'</small></b><button type="button" data-hrs="1" aria-label="+">'+ic('plus')+'</button></span>';
  var onCd=d.screen==='countdownstage';
  h+='<button class="ghost" type="button" data-act="stage.show" data-view="'+(onCd?'off':'countdown')+'">'+ic(onCd?'x':'hourglass')+esc(T(onCd?'stage_leave':'cd_show'))+'</button></div>';
  $('tp-timer').innerHTML=h;
  return running?{act:'cd.stop',confirm:'cd_stop',label:T('cd_stop'),icon:'stop'}:{act:'cd.start',args:{hours:HRS},label:T('cd_start'),sub:F('hours_n',{n:HRS}),icon:'play'};
}

/* ---------- çizim ---------- */
var MAIN=null;
function render(){
  if(!ST) return;
  ['present','vote','results','timer'].forEach(function(t){ var on=t===TAB;
    $('tab-'+t).setAttribute('aria-selected',String(on)); $('tab-'+t).tabIndex=on?0:-1; $('tp-'+t).classList.toggle('on',on); });
  var d=ST.desk||{};
  $('dot-present').hidden=!d.liveId; $('dot-results').hidden=!((d.cer||{}).on);
  MAIN=TAB==='present'?renderPresent():TAB==='vote'?renderVote():TAB==='results'?renderResults():renderTimer();
  var b=$('mainBtn');
  b.innerHTML='<span class="b-t"><span>'+esc(MAIN.label)+'</span>'+(MAIN.sub?'<small>'+esc(MAIN.sub)+'</small>':'')+'</span>'+ic(MAIN.icon||'right');
  b.disabled=!!MAIN.disabled||BUSY; b.classList.toggle('loading',BUSY);
  Array.prototype.forEach.call(document.querySelectorAll('[data-act]'),function(x){ if(BUSY) x.disabled=true; });
}
setInterval(function(){ if(!ST||document.hidden) return;
  var lc=$('liveClock'); if(lc&&TAB==='present'){ var tm=(ST.desk||{}).timer; if(tm&&tm.state==='running'){ var r=liveRemaining(); if(r!=null) lc.textContent=mmss(r); } }
  var cc=$('cdClock'); if(cc&&TAB==='timer'){ var s=cdNow(); if(s.phase!=='idle') cc.textContent=hms(s.ms); }
},250);

/* ---------- eylemler ---------- */
function toast(msg){ var t=$('toast'); t.textContent=msg; t.classList.add('show'); clearTimeout(toast._t); toast._t=setTimeout(function(){ t.classList.remove('show'); },2600); }
function ask(key){ return new Promise(function(res){
  var bd=$('sheet'); $('shT').textContent=T(key+'_q'); $('shB').textContent=T(key+'_body'); $('shYes').textContent=T(key+'_yes');
  bd.hidden=false; $('shNo').focus();
  var done=function(v){ bd.hidden=true; $('shNo').removeEventListener('click',no); $('shYes').removeEventListener('click',yes); bd.removeEventListener('click',out); res(v); };
  var no=function(){ done(false); }, yes=function(){ done(true); }, out=function(e){ if(e.target===bd) done(false); };
  $('shNo').addEventListener('click',no); $('shYes').addEventListener('click',yes); bd.addEventListener('click',out); }); }
function send(action,args){
  if(BUSY) return Promise.resolve(null);
  BUSY=true; render();
  return req('/admin/api/cmd',{action:action,args:args||{}}).then(function(j){
    BUSY=false;
    if(j.ok&&j.state){ apply(j.state); return j; }
    if(j._s===401||j._s===404){ ended(); return j; }
    toast(T('err_'+(j.error||'generic'))!=='err_'+(j.error||'generic')?T('err_'+j.error):T('err_generic'));
    render(); return j;
  }).catch(function(){ BUSY=false; online(false); toast(T('offline')); render(); return null; });
}
function runMain(spec){
  if(!spec||spec.disabled||!spec.act) return;
  var go=function(){ var a=spec.args||{}; if(spec.confirm) a.confirm=true;
    send(spec.act,a).then(function(j){ if(j&&j.ok&&spec.chain) send(spec.chain,{}); }); };
  if(spec.confirm) ask(spec.confirm).then(function(ok){ if(ok) go(); }); else go();
}
$('mainBtn').addEventListener('click',function(){ runMain(MAIN); });
document.addEventListener('click',function(e){
  var t=e.target.closest('button'); if(!t||t.disabled) return;
  if(t.closest('#tabs')){ TAB=t.getAttribute('data-tab'); EDIT=null; try{ sessionStorage.setItem('jamdeck_admin_tab',TAB); }catch(x){} render(); window.scrollTo(0,0); return; }
  if(t.hasAttribute('data-min')){ MIN=Math.max(0.5,Math.min(60,(MIN||5)+parseFloat(t.getAttribute('data-min')))); render(); return; }
  if(t.hasAttribute('data-hrs')){ var s=HRS>=24?6:1; HRS=Math.max(1,Math.min(168,HRS+s*parseInt(t.getAttribute('data-hrs'),10))); render(); return; }
  if(t.hasAttribute('data-depth')){ DEPTH=parseInt(t.getAttribute('data-depth'),10); render(); return; }
  if(t.id==='ordEdit'){ EDIT=games().map(function(g){ return g.id; }); render(); return; }
  if(t.id==='ordCancel'){ EDIT=null; render(); return; }
  if(t.hasAttribute('data-mv')&&EDIT){ var id=t.closest('li').getAttribute('data-id'), i=EDIT.indexOf(id), j=i+parseInt(t.getAttribute('data-mv'),10);
    if(i>=0&&j>=0&&j<EDIT.length){ EDIT.splice(i,1); EDIT.splice(j,0,id); render();
      var b=document.querySelector('#orderList li[data-id="'+(window.CSS&&CSS.escape?CSS.escape(id):id)+'"] [data-mv="'+t.getAttribute('data-mv')+'"]'); if(b&&!b.disabled) b.focus(); }
    return; }
  var act=t.getAttribute('data-act'); if(!act||t.id==='mainBtn') return;
  var args={};
  if(t.hasAttribute('data-gid')) args.gameId=t.getAttribute('data-gid');
  if(t.hasAttribute('data-view')) args.view=t.getAttribute('data-view');
  if(t.hasAttribute('data-group')) args.group=t.getAttribute('data-group');
  if(act==='present.order'){ args.order=EDIT||[]; send(act,args).then(function(j){ if(j&&j.ok){ EDIT=null; render(); } }); return; }
  runMain({act:act,args:args,confirm:t.getAttribute('data-confirm')||null});
});
$('tabs').addEventListener('keydown',function(e){ if(e.key!=='ArrowRight'&&e.key!=='ArrowLeft') return;
  var L=['present','vote','results','timer'], i=L.indexOf(TAB); TAB=L[(i+(e.key==='ArrowRight'?1:3))%4]; render(); $('tab-'+TAB).focus(); e.preventDefault(); });
document.addEventListener('keydown',function(e){ if(e.key==='Escape'&&!$('sheet').hidden) $('shNo').click(); });

/* token adres çubuğunda kalmasın (oturum artık HttpOnly çerezde) */
try{ if(location.pathname!=='/admin/') history.replaceState(null,'','/admin/'); }catch(e){}
syncMode(); applyLang(); online(true); poll();
</script>
</body></html>
"""


def _js(o):
    return json.dumps(o, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def render_admin_page(nonce, jam, theme, theme_light, lang, strings, langs, csrf=""):
    """Tam HTML. nonce: CSP betik nonce'u; jam: jam adı (HTML kaçışlı basılır);
    csrf: oturumun API başlık değeri (yalnız üst düzey gezinme yanıtına gömülür)."""
    import html as _html
    head = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="referrer" content="no-referrer">'
            '<meta name="robots" content="noindex,nofollow">'
            '<meta name="theme-color" content="#1b1d24"><title>JamDeck</title>'
            '<link rel="icon" type="image/png" href="' + _FAVICON + '">'
            '<link rel="preload" href="/fonts/sora-var.woff2" as="font" type="font/woff2" crossorigin>'
            '<link rel="preload" href="/fonts/alfaslab-400.woff2" as="font" type="font/woff2" crossorigin>'
            + _HEAD_JS.replace("<script>", '<script nonce="__NONCE__">').replace("jamdeck_voter_mode", "jamdeck_admin_mode")
            + '<style>' + FONT_FACE_CSS + _BASE_CSS.replace("/*__THEME__*/", theme or "") + _CSS)
    page = head + _BODY
    if lang not in strings:
        lang = "tr" if "tr" in strings else (next(iter(strings), "en"))
    # jam adı EN SON yerleşir: adın içindeki "__NONCE__" gibi dizgiler yer tutucu sayılmaz
    return (page.replace("__CSRF__", _js(str(csrf or "")))
                .replace("__STRINGS__", _js(strings))
                .replace("__LANGS__", _js(langs))
                .replace("__LANG__", _js(lang))
                .replace("__NONCE__", nonce)
                .replace("__JAM__", _html.escape(jam)))
