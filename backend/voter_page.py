# Voter-facing page template (served by voting_server for /v/<token>).
# Plain string with __LABEL__ / __SCALE__ / __JAM__ / __THEME__ placeholders
# (NOT an f-string) so the embedded JS keeps normal { } braces.
# v2.2 telefon düzeni: oyun adı sahnenin yıldızı (30–40px), kaydırınca üstte isim+ilerleme
# şeridi, Gönder alt çubukta hep erişilebilir, kategoriler tek yüzeyde. Organizatörün
# teması sunucu tarafında :root içindeki /*__THEME__*/ yuvasına enjekte edilir.
# Visibility is driven by body[data-state]:
#   gate-pin / gate-code / vote / waiting / closed / full
# The JS is validated by tests (node --check + real-browser Playwright test).

VOTER_PAGE = """<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"><meta name="theme-color" id="metaTheme" content="#050a14"><title>__LABEL__</title><link rel="icon" type="image/png" href="data:image/png;base64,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"><style>
/* ─── TEMA (organizatörün teması sunucu tarafından enjekte edilir) ─── */
:root{
  --bg:#050a14; --bg-2:#080e1c;
  --surface:#0f1629; --surface-2:#141d33; --border:#1e293b;
  --accent:#00f2ff; --accent-2:#0062ff; --accent-ink:#03121c;
  --text:#ffffff; --text-muted:#94a3b8;
  --success:#00e676; --warning:#ffab00; --error:#ff1744;
  --radius:18px; --radius-sm:10px;
  --glow-a:30%;
  --glow:0 6px 22px color-mix(in srgb, var(--accent) var(--glow-a), transparent);
  --font-display:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --font-body:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  /*__THEME__*/
  --line:color-mix(in srgb, var(--border) 85%, transparent);
  --muted-2:color-mix(in srgb, var(--text-muted) 72%, var(--bg));
  --ease:cubic-bezier(.2,.8,.2,1);
}
/* AÇIK MOD (kullanıcı seçimi): nötr zeminler açılır, jam'in accent renkleri korunur */
:root.light{
  --bg:#eef1f7; --bg-2:#e6eaf2;
  --surface:#ffffff; --surface-2:#f2f5fa; --border:#d7dde8;
  --text:#10141c; --text-muted:#566173;
}
*{box-sizing:border-box; margin:0; padding:0}
html{-webkit-text-size-adjust:100%; background:var(--bg); color-scheme:dark}
:root.light{color-scheme:light}
/* açık zeminde parlak accent (ör. camgöbeği) metin olarak okunmaz → metin vurgularında koyulaştır */
:root.light .picked,:root.light .mini .m-prog,:root.light .who .grp{color:color-mix(in srgb, var(--accent) 50%, #0b1020)}
:root.light .who .grp .gdot{background:color-mix(in srgb, var(--accent) 50%, #0b1020)}
::selection{background:color-mix(in srgb, var(--accent) 35%, transparent); color:var(--text)}
body{
  min-height:100vh; min-height:100dvh; background:var(--bg); color:var(--text);
  font:15px/1.45 var(--font-body); -webkit-font-smoothing:antialiased;
  font-variant-numeric:tabular-nums;
  display:flex; flex-direction:column; align-items:center;
  padding:calc(12px + env(safe-area-inset-top)) 14px 0;
}
.wrap{width:100%; max-width:460px; display:flex; flex-direction:column; flex:1}
button,select,input{font:inherit; color:inherit}
button{cursor:pointer; -webkit-tap-highlight-color:transparent; touch-action:manipulation}
:focus-visible{outline:2px solid var(--accent); outline-offset:2px}
.ic{width:20px; height:20px; flex:none; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round}
.mascot{background:url(data:image/png;base64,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) center/contain no-repeat; image-rendering:pixelated}

/* ─── üst şerit: grup + jam + dil + tema ─── */
.top{display:flex; align-items:center; justify-content:space-between; gap:10px; padding:2px 2px 14px}
.who{min-width:0; display:flex; flex-direction:column; gap:2px}
.who .grp{display:flex; align-items:center; gap:7px; font:750 14px var(--font-display); color:var(--accent); white-space:nowrap}
.who .grp .gdot{width:8px; height:8px; border-radius:50%; background:var(--accent); flex:none}
.who .jam{font:600 12px var(--font-body); color:var(--text-muted); letter-spacing:.06em; text-transform:uppercase;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.tools{display:flex; align-items:center; gap:8px; flex:none}
.lang-sel{
  height:36px; max-width:112px; border-radius:18px; border:1px solid var(--border);
  background:var(--surface); color:var(--text-muted); font-size:13px; font-weight:600;
  padding:0 12px; -webkit-appearance:none; appearance:none; text-align:center; cursor:pointer;
}
.lang-sel option{background:var(--surface); color:var(--text)}
.mode-btn{width:36px; height:36px; border-radius:50%; border:1px solid var(--border); background:var(--surface);
  color:var(--text-muted); display:grid; place-items:center}
.mode-btn .ic{width:18px; height:18px}
.mode-btn:active{transform:scale(.94)}

/* ─── oyun sahnesi: isim sayfanın yıldızı ─── */
.hero{padding:6px 2px 18px}
.g-name{
  display:block; font:820 clamp(30px, 8.6vw, 40px)/1.06 var(--font-display); letter-spacing:-.025em;
  text-wrap:balance; overflow-wrap:anywhere; color:var(--text);
}
.hero-meta{display:flex; align-items:center; flex-wrap:wrap; gap:8px 12px; margin-top:12px; font-size:13px; color:var(--text-muted)}
.live-badge{display:inline-flex; align-items:center; gap:7px; font-weight:700; color:var(--error)}
.live-badge .ldot{width:8px; height:8px; border-radius:50%; background:var(--error); animation:livePulse 1.4s ease-in-out infinite}
@keyframes livePulse{50%{opacity:.35}}
.progress{font-weight:600}
.progress b{color:var(--text)}
.hero.flash .g-name{animation:nameIn .6s var(--ease)}
@keyframes nameIn{from{opacity:0; transform:translateY(8px); filter:blur(4px)}}

.nav{display:flex; flex-wrap:wrap; gap:8px; margin:0 0 14px}
.nav[hidden]{display:none !important}
.nav-step{width:48px; min-height:48px; flex:0 0 48px; display:grid; place-items:center; border:1px solid var(--border); border-radius:var(--radius-sm); background:var(--surface); color:var(--text)}
.nav-step:disabled{opacity:.32}
.nav-step:active:not(:disabled){transform:scale(.95)}
.nav-picker{position:relative; flex:1; min-width:0}
.nav-select{width:100%; min-height:48px; padding:8px 38px 8px 12px; border:1px solid var(--border); border-radius:var(--radius-sm); background:var(--surface); color:var(--text); font-size:15px; font-weight:600; -webkit-appearance:none; appearance:none; text-overflow:ellipsis}
.nav-select option{background:var(--surface); color:var(--text)}
.nav-caret{position:absolute; right:11px; top:50%; transform:translateY(-50%); pointer-events:none; color:var(--accent); display:flex}
.nav-btn{
  flex:1; min-width:0; min-height:44px; padding:0 14px; border-radius:var(--radius-sm);
  background:transparent; border:1px solid var(--border); color:var(--text-muted);
  font-size:14px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
  display:flex; align-items:center; justify-content:center; gap:6px;
}
.nav-btn[hidden]{display:none}
.nav-btn:active{transform:scale(.98)}
.nav-btn#prevBtn{flex:0 1 auto; max-width:60%; justify-content:flex-start; padding:0 14px 0 8px; border-color:transparent; background:color-mix(in srgb, var(--surface) 70%, transparent)}
.nav-btn.highlight{flex:1 0 100%;color:var(--warning); border-color:color-mix(in srgb, var(--warning) 55%, var(--border));
  background:color-mix(in srgb, var(--warning) 9%, transparent)}

/* ─── kategoriler: tek yüzey, çizgiyle ayrılmış satırlar ─── */
#cats{background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); overflow:hidden}
.cat-block{padding:14px 14px 15px}
.cat-block + .cat-block{border-top:1px solid var(--line)}
.cat-label{display:flex; align-items:baseline; justify-content:space-between; gap:10px; margin-bottom:10px}
.cat-name{font-size:15px; font-weight:700; color:var(--text)}
.picked{font:800 20px/1 var(--font-display); color:var(--accent); min-width:3ch; text-align:right}
.picked small{font-size:12px; font-weight:600; color:var(--text-muted)}
.picked:empty::before{content:"–"; color:var(--muted-2); font-weight:600}
.rating{display:grid; grid-template-columns:repeat(5,1fr); gap:7px}
.rating button{
  min-height:46px; border-radius:var(--radius-sm); background:var(--surface-2);
  border:1px solid var(--border); color:var(--text); font-size:17px; font-weight:700;
  transition:background .14s var(--ease), border-color .14s var(--ease), color .14s var(--ease), transform .1s;
}
.rating button:active{transform:scale(.93)}
/* seçilen puana KADAR dolu (bar mantığı); tıklanan kutu (.peak) daha koyu kenarlı */
.rating button.selected{background:color-mix(in srgb, var(--accent) 16%, var(--surface-2)); border-color:color-mix(in srgb, var(--accent) 45%, var(--border))}
.rating button.peak{background:var(--accent); border-color:var(--accent); color:var(--accent-ink)}

/* ─── alt eylem çubuğu: gönder hep parmağın altında ─── */
.actionbar{
  position:sticky; bottom:0; z-index:5; align-self:stretch; margin:14px -14px 0; padding:12px 14px calc(12px + env(safe-area-inset-bottom));
  background:color-mix(in srgb, var(--bg) 94%, transparent);
  border-top:1px solid var(--line);
}
.actionbar-in{max-width:460px; margin:0 auto; display:flex; flex-direction:column; gap:8px}
.submit-btn{
  width:100%; min-height:52px; border:none; border-radius:var(--radius-sm);
  background:var(--accent); color:var(--accent-ink); font-size:16px; font-weight:800;
  box-shadow:var(--glow); transition:opacity .15s, transform .12s, background .2s, color .2s, box-shadow .2s;
  display:flex; align-items:center; justify-content:center; gap:8px;
}
.submit-btn:active{transform:scale(.985)}
.submit-btn:disabled{background:var(--surface-2); color:var(--text-muted); box-shadow:none; cursor:not-allowed; border:1px solid var(--border)}
.submit-btn.voted{background:color-mix(in srgb, var(--success) 14%, var(--surface)); border:1px solid color-mix(in srgb, var(--success) 45%, transparent);
  color:var(--success); box-shadow:none; cursor:default}
.status{text-align:center; font-size:13px; font-weight:600; min-height:18px; color:var(--text-muted)}
.status:empty{display:none}
.status.ok{color:var(--success)}
.status.err{color:var(--error)}

/* ─── kaydırınca üstte beliren ince şerit ─── */
.mini{
  position:fixed; left:0; right:0; top:0; z-index:20;
  padding:calc(8px + env(safe-area-inset-top)) 16px 9px;
  background:color-mix(in srgb, var(--bg) 92%, transparent);
  -webkit-backdrop-filter:blur(12px); backdrop-filter:blur(12px);
  border-bottom:1px solid var(--line);
  transform:translateY(-105%); transition:transform .28s var(--ease);
}
.mini-in{max-width:460px; margin:0 auto; display:flex; align-items:center; gap:12px}
.mini .m-name{flex:1; min-width:0; font:800 16px var(--font-display); white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.mini .m-prog{flex:none; font-size:13px; font-weight:700; color:var(--accent)}
body.scrolled[data-state="vote"] .mini{transform:none}

/* ─── kapı (PIN/kod), kapalı, dolu, bekleme: ortalanmış sakin kart ─── */
.center{flex:1; display:flex; align-items:center; justify-content:center; padding:8px 0 40px}
.panel{
  width:100%; max-width:360px; text-align:center; padding:28px 22px 24px;
  background:var(--surface); border:1px solid var(--border); border-radius:var(--radius);
  display:flex; flex-direction:column; align-items:center;
}
.panel-ic{width:52px; height:52px; border-radius:16px; display:grid; place-items:center; margin-bottom:14px;
  background:color-mix(in srgb, var(--accent) 12%, transparent); color:var(--accent)}
.panel-ic .ic{width:26px; height:26px}
.panel-ic.bad{background:color-mix(in srgb, var(--error) 12%, transparent); color:var(--error)}
.panel h1{font:800 20px/1.2 var(--font-display); letter-spacing:-.01em; text-wrap:balance}
.panel p{font-size:14px; color:var(--text-muted); margin-top:6px; max-width:30ch; text-wrap:pretty}
.gate-input{
  margin-top:20px; width:100%; padding:13px 12px; text-align:center;
  font:800 22px/1 var(--font-body); letter-spacing:.32em; text-transform:uppercase;
  color:var(--text); background:var(--bg-2); border:1px solid var(--border); border-radius:var(--radius-sm);
  caret-color:var(--accent); transition:border-color .16s, box-shadow .16s;
}
.gate-input::placeholder{color:var(--muted-2); letter-spacing:.24em}
.gate-input.is-name{letter-spacing:normal; text-transform:none; font-family:inherit; font-size:18px}
.gate-input.is-name::placeholder{letter-spacing:normal}
.gate-input:focus{outline:none; border-color:var(--accent); box-shadow:0 0 0 3px color-mix(in srgb, var(--accent) 20%, transparent)}
.gate-btn{
  margin-top:10px; width:100%; min-height:50px; border:none; border-radius:var(--radius-sm);
  background:var(--accent); color:var(--accent-ink); font-size:16px; font-weight:800; box-shadow:var(--glow);
}
.gate-btn:active{transform:scale(.98)}
.gate-btn:disabled{opacity:.5; cursor:not-allowed}
.gate-err{margin-top:10px; font-size:13px; font-weight:600; color:var(--error); min-height:18px}
.waiting .mascot{width:64px; height:64px; margin-bottom:12px}

/* ─── bildirim ─── */
.toast{
  position:fixed; left:50%; top:calc(12px + env(safe-area-inset-top)); z-index:50;
  width:calc(100% - 28px); max-width:440px; transform:translate(-50%,-140%); opacity:0; visibility:hidden;
  transition:transform .3s var(--ease), opacity .25s, visibility .25s;
  background:var(--surface); border:1px solid color-mix(in srgb, var(--accent) 40%, var(--border));
  border-radius:var(--radius-sm); padding:12px 14px; font-size:14px; font-weight:600;
  box-shadow:0 10px 30px color-mix(in srgb, #000 35%, transparent);
}
.toast.show{transform:translate(-50%,0); opacity:1; visibility:visible}
.toast.warn{border-color:color-mix(in srgb, var(--warning) 55%, var(--border)); color:var(--warning)}

.dbg{text-align:center; font-size:11px; color:var(--muted-2); padding-top:8px; word-break:break-all; display:none}
body.debug .dbg{display:block}
.jd-sig{display:flex; align-items:center; justify-content:center; gap:7px; padding:18px 0 22px; font-size:12px; font-weight:600; color:var(--muted-2)}
.jd-sig .mascot{width:20px; height:20px; opacity:.8}

/* ─── durum görünürlüğü: body[data-state] ─── */
#hero,.nav,#ratingArea,.actionbar,#gate,#disabledMsg,#waitMsg,.mini{display:none}
.mini{display:block}
body[data-state="vote"] #hero,
body[data-state="vote"] .nav,
body[data-state="vote"] #ratingArea{display:block}
body[data-state="vote"] .nav{display:flex}
body[data-state="vote"] .actionbar{display:block}
body[data-state="vote"] .jd-sig{display:none}
body[data-state^="gate"] #gate,
body[data-state="closed"] #disabledMsg,
body[data-state="full"] #disabledMsg,
body[data-state="waiting"] #waitMsg{display:flex}
@media (prefers-reduced-motion:reduce){*{animation:none!important; transition:none!important}}
@media (max-width:350px){.rating{gap:5px} .rating button{min-height:42px; font-size:15px} .lang-sel{max-width:88px}}
</style></head><body data-state="waiting">

<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></symbol>
  <symbol id="i-moon" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z"/></symbol>
  <symbol id="i-lock" viewBox="0 0 24 24"><rect x="4.5" y="10.5" width="15" height="10" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/></symbol>
  <symbol id="i-ticket" viewBox="0 0 24 24"><path d="M3 8.5V7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v1.5a2.5 2.5 0 0 0 0 5V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-3.5a2.5 2.5 0 0 0 0-5Z"/><path d="M14 5v14" stroke-dasharray="2 2.5"/></symbol>
  <symbol id="i-ban" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/></symbol>
  <symbol id="i-users" viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M21.5 20a6.5 6.5 0 0 0-4-6"/></symbol>
  <symbol id="i-check" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></symbol>
  <symbol id="i-left" viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></symbol>
  <symbol id="i-right" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></symbol>
</svg>

<div class="toast" id="toast" role="status" aria-live="polite"></div>
<div class="mini" id="mini" aria-hidden="true"><div class="mini-in"><span class="m-name" id="miniName"></span><span class="m-prog" id="miniProg"></span></div></div>

<div class="wrap">
  <header class="top">
    <div class="who">
      <span class="grp"><span class="gdot"></span><span><span id="grpLabel">__LABEL__</span> <span id="vWord"></span></span></span>
      <span class="jam">__JAM__</span>
    </div>
    <div class="tools">
      <select class="lang-sel" id="voterLang" aria-label="language"></select>
      <button class="mode-btn" id="modeBtn" type="button"><svg class="ic"><use id="modeIc" href="#i-sun"/></svg></button>
    </div>
  </header>

  <div class="center" id="gate"><div class="panel">
    <span class="panel-ic"><svg class="ic"><use id="gateIc" href="#i-lock"/></svg></span>
    <h1 id="gateTitle"></h1>
    <p id="gateSub"></p>
    <input class="gate-input" id="gateInput" type="text" autocomplete="one-time-code" autocapitalize="characters" enterkeyhint="go">
    <button class="gate-btn" id="gateBtn" type="button"></button>
    <div class="gate-err" id="gateErr" role="alert"></div>
  </div></div>

  <div class="center" id="disabledMsg"><div class="panel">
    <span class="panel-ic bad"><svg class="ic"><use id="disabledIc" href="#i-ban"/></svg></span>
    <h1 id="disabledTitle"></h1>
    <p id="disabledSub"></p>
  </div></div>

  <div class="center waiting" id="waitMsg"><div class="panel">
    <span class="mascot" role="img" aria-label=""></span>
    <h1 id="waitTitle"></h1>
    <p id="waitSub"></p>
  </div></div>

  <section class="hero" id="hero">
    <h1 class="g-name" id="gName"></h1>
    <div class="hero-meta"><span class="live-badge" id="liveBadge" hidden><span class="ldot"></span><span id="liveTxt"></span></span><span class="progress" id="heroProg"></span></div>
  </section>

  <nav class="nav" id="nav" hidden>
    <button class="nav-step" id="prevBtn" type="button" aria-label="Previous"><svg class="ic"><use href="#i-left"/></svg></button>
    <div class="nav-picker">
      <select class="nav-select" id="gameSelect" aria-label="Select game"></select>
      <span class="nav-caret" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></span>
    </div>
    <button class="nav-step" id="nextStepBtn" type="button" aria-label="Next"><svg class="ic"><use href="#i-right"/></svg></button>
    <button class="nav-btn highlight" id="nextBtn" type="button" hidden></button>
  </nav>

  <div id="ratingArea"><div id="cats"></div></div>

  <div class="dbg" id="dbg"></div>
  <div class="jd-sig"><span class="mascot"></span><span>powered by JamDeck</span></div>
</div>

<div class="actionbar"><div class="actionbar-in">
  <div class="status" id="status" role="status" aria-live="polite"></div>
  <button class="submit-btn" id="submitBtn" type="button" disabled></button>
</div></div>

<script>
/*__I18N__*/
if(location.search.indexOf('debug')>=0) document.body.classList.add('debug');
/* Safari üst/alt çubuk rengi = aktif temanın --bg değeri (enjekte tema + açık mod dahil) */
function syncMetaTheme(){
  var m=document.getElementById('metaTheme');if(!m)return;
  var bg=getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
  if(bg)m.content=bg;
}
/* Açık/koyu mod: oy veren kendi seçer (cihazda hatırlanır); koyu = jam'in teması */
(function(){
  var btn=document.getElementById('modeBtn'),ic=document.getElementById('modeIc');
  function apply(light){
    document.documentElement.classList.toggle('light',light);
    if(ic)ic.setAttribute('href',light?'#i-moon':'#i-sun');
    syncMetaTheme();
  }
  apply(localStorage.getItem('jamdeck_voter_mode')==='light');
  if(btn)btn.addEventListener('click',function(){
    var light=!document.documentElement.classList.contains('light');
    localStorage.setItem('jamdeck_voter_mode',light?'light':'dark');
    apply(light);
  });
})();
const TOKEN=location.pathname.split('/').pop();
const SCALE=__SCALE__;
let voterId=localStorage.getItem('jamdeck_voter');
if(!voterId){voterId='v_'+Math.random().toString(36).substr(2,9);localStorage.setItem('jamdeck_voter',voterId);}
let games=[],idx=-1,cats=[],selected={},enabled=true,groupLabel='',groupId='',submitted=false,currentId=null;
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
function applyStaticI18n(){
  document.getElementById('vWord').textContent=S.voting_word;
  document.title=document.getElementById('grpLabel').textContent+' '+S.voting_word;
  document.getElementById('modeBtn').title=S.mode_toggle;
  document.getElementById('modeBtn').setAttribute('aria-label',S.mode_toggle);
  document.getElementById('gateBtn').textContent=S.confirm;
  document.getElementById('waitTitle').textContent=S.no_game_title;
  document.getElementById('waitSub').textContent=S.no_game_sub;
  document.getElementById('liveTxt').textContent=S.live_now;
  updateSubmit(); updateProgress();
}
function relabelCats(){
  cats.forEach(function(c){ var n=document.querySelector('.cat-block[data-cid="'+c.id+'"] .cat-name');
    if(n) n.textContent=localCatLabel(c.id,c.label); });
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
  t.textContent=msg;t.className='toast'+(kind?(' '+kind):'');
  void t.offsetWidth;t.classList.add('show');
  if(toastTimer)clearTimeout(toastTimer);
  toastTimer=setTimeout(function(){t.classList.remove('show');},3400);
}
function flashCard(){const h=document.getElementById('hero');h.classList.remove('flash');void h.offsetWidth;h.classList.add('flash');}
function updateSubmit(){
  const b=document.getElementById('submitBtn');
  b.innerHTML='';
  if(submitted){b.disabled=true;b.classList.add('voted');
    b.insertAdjacentHTML('beforeend','<svg class="ic"><use href="#i-check"/></svg>');
    b.appendChild(document.createTextNode((S.submitted||'').replace('✓','').trim()));}
  else{b.classList.remove('voted');b.textContent=allSelected()?S.submit:(S.submit+' · '+ratedText());b.disabled=!allSelected();}
}
function resetSelection(){
  submitted=false;selected={};
  document.querySelectorAll('#cats .rating button').forEach(b=>b.classList.remove('selected','peak'));
  document.querySelectorAll('#cats .picked').forEach(p=>p.textContent='');
  updateSubmit();updateProgress();
}
function displayed(){return (idx>=0&&idx<games.length)?games[idx]:null;}
function renderCats(list){
  submitted=false;selected={};
  const host=document.getElementById('cats');host.innerHTML='';
  list.forEach(c=>{
    const block=document.createElement('div');block.className='cat-block';block.dataset.cid=c.id;
    const lbl=document.createElement('div');lbl.className='cat-label';
    const name=document.createElement('span');name.className='cat-name';name.textContent=localCatLabel(c.id,c.label);
    const picked=document.createElement('span');picked.className='picked';
    lbl.appendChild(name);lbl.appendChild(picked);
    const row=document.createElement('div');row.className='rating';row.setAttribute('role','group');row.setAttribute('aria-label',name.textContent);
    for(let i=1;i<=SCALE;i++){
      const btn=document.createElement('button');btn.type='button';btn.textContent=i;btn.dataset.score=i;
      btn.setAttribute('aria-pressed','false');
      btn.addEventListener('click',function(){
        const v=parseInt(this.dataset.score);
        row.querySelectorAll('button').forEach(b=>{
          const bv=parseInt(b.dataset.score);
          b.classList.toggle('selected', bv<v);
          b.classList.toggle('peak', bv===v);
          b.setAttribute('aria-pressed', bv===v?'true':'false');
        });
        selected[c.id]=v;
        picked.innerHTML=''; picked.appendChild(document.createTextNode(v));
        const sm=document.createElement('small'); sm.textContent='/'+SCALE; picked.appendChild(sm);
        if(submitted)submitted=false;updateSubmit();updateProgress();
      });
      row.appendChild(btn);
    }
    block.appendChild(lbl);block.appendChild(row);host.appendChild(block);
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
    block.querySelectorAll('.rating button').forEach(function(b){
      const bv=parseInt(b.dataset.score);
      b.classList.toggle('selected', bv<=v);
      b.classList.toggle('peak', bv===v);
    });
    const p=block.querySelector('.picked');
    if(p) p.textContent=v+'/'+SCALE;
  });
  if(allSelected()){ submitted=true; updateSubmit(); }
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
    const total=games.length;
    sel.innerHTML='';
    games.forEach(function(g,i){
      const opt=document.createElement('option');
      opt.value=String(i);
      const liveTag=(g.id===currentId)?(LANG==='tr'?' · CANLI':' · LIVE'):'';
      const mark=(votedScores[g.id]?' ✓':'')+liveTag;
      opt.textContent=(i+1)+'/'+total+' · '+g.name+mark;
      if(i===idx) opt.selected=true;
      sel.appendChild(opt);
    });
  }
  const showNext=(idx>=0&&idx<games.length-1);
  if(nx){nx.hidden=!showNext;
    if(showNext){nx.textContent=(S.next_game||'').replace('→','').trim();nx.insertAdjacentHTML('beforeend','<svg class="ic"><use href="#i-right"/></svg>');}}
}
function setDisabledMsg(title,sub,icon){
  document.getElementById('disabledTitle').textContent=title;
  document.getElementById('disabledSub').textContent=sub;
  document.getElementById('disabledIc').setAttribute('href',icon||'#i-ban');
}
function renderGame(){
  const gate=document.getElementById('gate');
  if(!enabled){setState('closed');setDisabledMsg(S.closed_title,S.closed_sub,'#i-ban');return;}
  if(full){setState('full');setDisabledMsg(S.full_title,S.full_sub,'#i-users');return;}
  if(access!=='open'&&!authed){
    setState(access==='pin'?'gate-pin':(access==='names'?'gate-name':'gate-code'));
    if(gate.dataset.mode!==access){
      gate.dataset.mode=access;
      const isName=(access==='names');
      document.getElementById('gateIc').setAttribute('href',(access==='pin')?'#i-lock':(isName?'#i-users':'#i-ticket'));
      document.getElementById('gateTitle').textContent=(access==='pin')?S.gate_pin_title:(isName?S.gate_name_title:S.gate_code_title);
      document.getElementById('gateSub').textContent=(access==='pin')?S.gate_pin_sub:(isName?S.gate_name_sub:S.gate_code_sub);
      document.getElementById('gateErr').textContent='';
      const inp=document.getElementById('gateInput');
      inp.placeholder=(access==='pin')?'····':(isName?S.gate_name_ph:'······');
      inp.maxLength=(access==='pin')?8:(isName?80:6);
      inp.inputMode=(access==='pin')?'numeric':'text';
      // isim: kelime başı büyük harf + ad otomatik tamamlama; kod: hep büyük harf
      inp.setAttribute('autocapitalize',isName?'words':'characters');
      inp.setAttribute('autocomplete',isName?'name':'one-time-code');
      inp.classList.toggle('is-name',isName);
      inp.setAttribute('aria-label',(access==='pin')?S.gate_pin_title:(isName?S.gate_name_title:S.gate_code_title));
      inp.value='';
    }
    return;
  }
  gate.dataset.mode='';
  const g=displayed();
  if(g){
    setState('vote');
    document.getElementById('gName').textContent=g.name;
    document.getElementById('miniName').textContent=g.name;
    document.getElementById('liveBadge').hidden=(g.id!==currentId);
    updateProgress();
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
/* oyun adı ekrandan çıkınca üstte ince şerit (isim + ilerleme) belirir */
(function(){
  const hero=document.getElementById('hero');
  if(!('IntersectionObserver' in window)||!hero) return;
  new IntersectionObserver(function(es){
    es.forEach(function(e){ document.body.classList.toggle('scrolled', !e.isIntersecting && e.boundingClientRect.top<0); });
  },{threshold:0}).observe(hero);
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
function setStatus(msg,cls){ const st=document.getElementById('status'); if(st){ st.textContent=msg; st.className='status'+(cls?(' '+cls):''); } }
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
    else if(idx<0){idx=games.length-1;}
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
document.getElementById('submitBtn').addEventListener('click',function(){if(this.disabled)return;const g=displayed();if(!g)return;enqueueVote(g.id,Object.assign({},selected));submitted=true;updateSubmit();});
document.getElementById('gateBtn').addEventListener('click',submitAccess);
document.getElementById('gateInput').addEventListener('keydown',function(e){if(e.key==='Enter')submitAccess();});
document.getElementById('hero').addEventListener('animationend',function(){this.classList.remove('flash');});
</script></body></html>
"""


# ─────────────────────────────────────────────────────────────────────────────
# KOD PANOSU (/k/<token>): gruba tek link paylaşılır; herkes panodan boş bir
# kod seçer. Kullanılan kod 2.5 sn'lik poll ile HERKESTE anında "kullanıldı"ya
# düşer → "hangi kod boş?" karmaşası biter. Voter sayfasıyla aynı tema dili.
# Placeholder'lar: __LABEL__ / __JAM__ / /*__THEME__*/  (f-string DEĞİL).
# ─────────────────────────────────────────────────────────────────────────────

CODES_PAGE = """<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"><meta name="theme-color" id="metaTheme" content="#050a14"><title>__LABEL__</title><style>
:root{
  --bg:#050a14; --bg-2:#080e1c;
  --surface:#0f1629; --surface-2:#141d33; --border:#1e293b;
  --accent:#00f2ff; --accent-2:#0062ff; --accent-ink:#03121c;
  --text:#ffffff; --text-muted:#94a3b8;
  --success:#00e676; --warning:#ffab00; --error:#ff1744;
  --radius:18px; --radius-sm:10px;
  --glow-a:30%;
  --glow:0 0 18px color-mix(in srgb, var(--accent) var(--glow-a), transparent);
  --font-display:system-ui,-apple-system,'Segoe UI',sans-serif;
  --font-body:system-ui,-apple-system,'Segoe UI',sans-serif;
  --font-mono:ui-monospace,'Cascadia Mono',Consolas,Menlo,monospace;
  /*__THEME__*/
}
*{box-sizing:border-box; margin:0; padding:0}
html{-webkit-text-size-adjust:100%; background:var(--bg)}
body{
  min-height:100vh; min-height:100dvh; background:var(--bg);
  color:var(--text); font:14px/1.45 var(--font-body);
  -webkit-font-smoothing:antialiased;
  display:flex; flex-direction:column; align-items:center;
  padding:calc(10px + env(safe-area-inset-top)) 12px calc(14px + env(safe-area-inset-bottom));
}
.wrap{width:100%; max-width:480px; display:flex; flex-direction:column; gap:8px; flex:1}
.top{display:flex; align-items:center; justify-content:space-between; gap:8px; padding:2px 4px}
.top .group-name{
  font:800 13px var(--font-display); letter-spacing:.06em; text-transform:uppercase;
  color:var(--accent); display:flex; align-items:center; gap:6px;
  border-left:3px solid var(--accent); padding-left:9px; line-height:1.1;
}
.top .jam-id{font:600 10.5px var(--font-mono); color:var(--text-muted); letter-spacing:.06em; white-space:nowrap}
.lang-sel{height:30px; max-width:120px; border-radius:15px; border:1px solid var(--border);
  background:color-mix(in srgb, var(--surface) 84%, transparent); color:var(--text-muted);
  font:600 11.5px var(--font-body); cursor:pointer; padding:0 10px; -webkit-appearance:none; appearance:none}
.lang-sel option{background:var(--surface); color:var(--text)}
.card{
  background:color-mix(in srgb, var(--surface) 84%, transparent);
  backdrop-filter:blur(10px); -webkit-backdrop-filter:blur(10px);
  border:1px solid var(--border); border-radius:var(--radius); padding:14px;
}
h1{font:800 17px var(--font-display); letter-spacing:.02em; margin-bottom:4px}
.hint{font-size:12px; color:var(--text-muted); line-height:1.5}
.meter{display:flex; align-items:center; gap:8px; margin:12px 0 10px}
.meter .chip{
  font:700 11px var(--font-mono); letter-spacing:.05em; padding:4px 10px;
  border:1px solid var(--border); border-radius:999px; color:var(--text-muted);
}
.meter .chip b{color:var(--accent)}
.grid{display:grid; grid-template-columns:1fr 1fr; gap:9px}
.code{
  position:relative; border-radius:var(--radius-sm); padding:13px 8px 11px;
  text-align:center; cursor:pointer; user-select:none;
  font:800 19px var(--font-mono); letter-spacing:.14em;
  background:color-mix(in srgb, var(--surface-2) 80%, transparent);
  border:1.5px solid color-mix(in srgb, var(--accent) 45%, var(--border));
  color:var(--text); transition:transform .12s, border-color .15s;
}
.code:active{transform:scale(.96)}
.code .st{display:block; margin-top:5px; font:700 9.5px var(--font-body);
  letter-spacing:.12em; color:var(--accent)}
.code.used{
  cursor:default; border-color:var(--border); color:var(--text-muted);
  background:color-mix(in srgb, var(--surface) 55%, transparent); opacity:.62;
}
.code.used .cv{text-decoration:line-through; text-decoration-thickness:2px}
.code.used .st{color:var(--text-muted)}
.empty{padding:18px 8px; text-align:center; color:var(--text-muted); font-size:12.5px}
.gobtn{
  display:block; width:100%; margin-top:10px; padding:13px; border:none; cursor:pointer;
  border-radius:var(--radius-sm); font:800 14px var(--font-display); letter-spacing:.03em;
  background:var(--accent); color:var(--accent-ink);
  box-shadow:var(--glow); text-align:center; text-decoration:none;
}
.toast{
  position:fixed; top:calc(10px + env(safe-area-inset-top)); left:50%; z-index:50;
  transform:translate(-50%,-130%); opacity:0; visibility:hidden;
  transition:transform .28s cubic-bezier(.2,.8,.2,1), opacity .25s, visibility .25s;
  width:calc(100% - 24px); max-width:456px;
  background:color-mix(in srgb, var(--surface) 94%, transparent);
  backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
  border:1px solid color-mix(in srgb, var(--accent) 40%, var(--border));
  border-radius:var(--radius-sm); padding:11px 14px; font:600 12.5px var(--font-body);
}
.toast.show{transform:translate(-50%,0); opacity:1; visibility:visible}
</style></head><body>
<div class="toast" id="toast"></div>
<div class="wrap">
  <div class="top">
    <span class="group-name" id="grpName"><span id="grpLabel">__LABEL__</span> · <span id="codesWord"></span></span>
    <span style="display:flex;align-items:center;gap:8px">
      <span class="jam-id">__JAM__</span>
      <select class="lang-sel" id="voterLang" aria-label="language"></select>
    </span>
  </div>
  <div class="card">
    <h1 id="codesH1"></h1>
    <p class="hint" id="codesHint"></p>
    <div class="meter">
      <span class="chip" id="meter">— / —</span>
      <span class="chip" id="freeChip"></span>
    </div>
    <div class="grid" id="grid"></div>
    <a class="gobtn" id="goVote" href="#"></a>
  </div>
</div>
<script>
/*__I18N__*/
var TOKEN=location.pathname.split('/k/')[1]||'';
document.getElementById('goVote').href='/v/'+TOKEN;
var lastSig='', lastData=null;
function applyStaticI18n(){
  document.getElementById('codesWord').textContent=S.codes_word;
  document.title=document.getElementById('grpLabel').textContent+' '+S.codes_page_title;
  document.getElementById('codesH1').textContent=S.codes_h1;
  document.getElementById('codesHint').innerHTML=S.codes_hint_a+'<b>'+S.codes_hint_b+'</b>'+S.codes_hint_c;
  document.getElementById('goVote').textContent=S.go_vote;
}
function setVoterLang(code){
  if(!I18N[code]) return; LANG=code; S=I18N[code];
  try{ localStorage.setItem('jamdeck_voter_lang',code); }catch(e){}
  document.documentElement.setAttribute('lang',code);
  applyStaticI18n();
  if(lastData) render(lastData);
  else{ document.getElementById('freeChip').innerHTML='<b>—</b>&nbsp;'+S.free;
        document.getElementById('grid').innerHTML='<div class="empty">'+S.loading+'</div>'; }
}
(function(){
  var sel=document.getElementById('voterLang');
  if(sel){ sel.innerHTML=LANGS.map(function(l){return '<option value="'+l.code+'"'+(l.code===LANG?' selected':'')+'>'+l.name+'</option>';}).join('');
    sel.addEventListener('change',function(){ setVoterLang(this.value); }); }
  document.documentElement.setAttribute('lang',LANG);
  applyStaticI18n();
  document.getElementById('freeChip').innerHTML='<b>—</b>&nbsp;'+S.free;
  document.getElementById('grid').innerHTML='<div class="empty">'+S.loading+'</div>';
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
    grid.innerHTML='<div class="empty">'+S.not_codes+'</div>';
    document.getElementById('meter').textContent='—';
    document.getElementById('freeChip').innerHTML='';
    return;
  }
  var codes=data.codes||[], used=0;
  var h='';
  for(var i=0;i<codes.length;i++){
    var c=codes[i];
    if(c.claimed) used++;
    h+= c.claimed
      ? '<div class="code used"><span class="cv">'+c.code+'</span><span class="st">'+S.used_state+'</span></div>'
      : '<div class="code" data-code="'+c.code+'"><span class="cv">'+c.code+'</span><span class="st">'+S.tap_copy+'</span></div>';
  }
  grid.innerHTML=h||'<div class="empty">'+S.no_codes+'</div>';
  document.getElementById('meter').innerHTML='<b>'+used+'</b> / '+codes.length+' '+S.used_count;
  document.getElementById('freeChip').innerHTML='<b>'+(codes.length-used)+'</b>&nbsp;'+S.free;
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
