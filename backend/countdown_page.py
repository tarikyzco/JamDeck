"""Standalone countdown page over HTTP — for browsers and OBS Browser Source.

Serves a self-contained page that mirrors the in-app countdown stage
(same phase machine: pre -> main -> done) and polls /config.json every 5 s,
so changes made in the launcher (logos, style, start time, theme) appear
live in any open tab/OBS source. `?transparent=1` clears the background
for stream overlays.
"""
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

DEFAULT_PORT = 8771


class _ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    # Windows: SO_REUSEADDR meşgul porta ikinci bind'e izin verir → münhasır bağlan
    # (bkz. voting_server.ThreadingHTTPServer; tests/port_busy_test.py)
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()
    daemon_threads = True


PAGE = r"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>JamDeck — Countdown</title>
<link rel="icon" type="image/png" href="data:image/png;base64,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">
<style>
/*__FONTS__*/
/* PUSULA sahnesi. Sahne kuralları frontend/index.html "EKRAN: countdown" bloğuyla eşlenmeli; burada yalnız sayfa kabuğu farklı.
   OBS'in gömülü Chromium'u eski olabilir: color-mix() YOK, türetilmiş renkler JS'te düz hex hesaplanıp :root'a yazılır. */
:root{
  --accent:#ff5a1f; --accent-ink:#141414; --accent-2:#1f7a8c;
  --stage-bg:#ff5a1f; --stage-ink:#141414; --stage-soft:#e14f1d; --mark-bg:#141414; --mark-ink:#ff5a1f;
  --fx-accent:#141414; --fx-accent2:#1f7a8c; --fx-text:#141414; --fx-bg:#ff5a1f;   /* efekt motoru bunları okur */
  --f-ui:"Sora","Segoe UI","Yu Gothic UI","Meiryo",system-ui,sans-serif;
  --f-num:"Alfa Slab One",Georgia,serif;
  --f-serial:"Ubuntu Mono","Cascadia Mono",Consolas,ui-monospace,monospace;
  --r:3px; --ease:cubic-bezier(.2,.8,.2,1);
}
:lang(ja){--f-ui:"Yu Gothic UI","Meiryo","Sora","Segoe UI",system-ui,sans-serif}
*,*::before,*::after{box-sizing:border-box}
*{margin:0;padding:0}
html,body{height:100%}
body{background:var(--stage-bg); color:var(--stage-ink); overflow:hidden; font-family:var(--f-ui);
  letter-spacing:-.005em; font-variant-numeric:tabular-nums; -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility}
body.transparent{background:transparent}
/* arka plan fotoğrafı + efekt tuvali sahnenin ALTINDA, sabit (yeniden çizimde efekt sıfırlanmasın) */
#cdBg{position:fixed; inset:0; z-index:0; display:none; pointer-events:none; background-size:cover; background-position:center}
#cdBg::after{content:""; position:absolute; inset:0; background:rgba(0,0,0,var(--bg-dim,.22))}
/* efekt yalnız sahne süsü: metnin arkasında, en fazla %35 */
#fx{position:fixed; inset:0; width:100%; height:100%; z-index:0; pointer-events:none; opacity:.35}
body.transparent #cdBg{display:none !important}
/* ayrı pencere (?win=…): fare oynayınca çıkan tam ekran düğmesi; fare durunca düğme ve imleç gizlenir */
#fsBtn{position:fixed; right:18px; bottom:18px; z-index:5; width:48px; height:48px; display:grid; place-items:center; padding:0;
  border-radius:6px; border:1.5px solid currentColor; background:var(--stage-bg); color:var(--stage-ink); cursor:pointer;
  opacity:0; pointer-events:none; transition:opacity .25s}
#fsBtn[hidden]{display:none}
#fsBtn svg{width:22px; height:22px}
#fsBtn:focus-visible{outline:3px solid currentColor; outline-offset:3px}
body.fs-show #fsBtn{opacity:.92; pointer-events:auto}
body.fs-idle{cursor:none}
#frame{position:relative; z-index:1; width:100vw; height:100vh; animation:cdIn .4s ease-out both}
@keyframes cdIn{from{opacity:0}}
#frame .cd-stage{background:transparent}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.001ms !important; animation-iteration-count:1 !important; transition:none !important}
}
.cd-frame{position:relative; width:100%; height:100%; container-type:size; overflow:hidden}
.cd-stage{position:relative; width:100%; height:100%; display:grid; grid-template-rows:auto minmax(0,1fr) auto;
  padding:4cqh 4cqw; overflow:hidden; background:var(--stage-bg); color:var(--stage-ink); font-family:var(--f-ui)}
.cd-stage>*{position:relative; z-index:1; min-width:0}
.cd-stage>.cd-bg,.cd-stage>.cd-fx{position:absolute; inset:0; z-index:0; pointer-events:none}
.cd-bg{background-size:cover; background-position:center; background-repeat:no-repeat}
.cd-bg::after{content:""; position:absolute; inset:0; background:rgba(0,0,0,var(--bg-dim,.22))}
.cd-fx{width:100%; height:100%; display:block; opacity:.35}

/* üst sıra: sol logo · jam işareti/orta logo + jam adı · sağ logo */
.cd-top{display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); align-items:center; gap:3cqw;
  font-size:clamp(16px,2.4cqh,26px); line-height:1.2}
.cd-side{display:flex; align-items:center; height:8cqh; min-width:0; opacity:.9}
.cd-side.r{justify-content:flex-end}
.cd-side img{max-height:100%; max-width:100%; object-fit:contain; display:block}
.cd-mid{display:flex; align-items:center; justify-content:center; gap:.6em; min-width:0; max-width:56cqw; font-size:1.3em}
.cd-mid img{max-height:9cqh; max-width:24cqw; object-fit:contain; display:block; flex:none}
.cd-mark{display:grid; place-items:center; flex:none; width:2.2em; height:2.2em; border-radius:50%;
  background:var(--mark-bg); color:var(--mark-ink); font:.7em/1 var(--f-num); letter-spacing:0}
.cd-name{font-weight:700; letter-spacing:-.015em; text-wrap:balance; overflow-wrap:anywhere; min-width:0}

/* orta: faz başlığı + sayaç (kullanıcı boyut/konum ayarı .cd-bottom bloğunu taşır) */
.cd-body{display:grid; align-items:center; justify-items:center; min-height:0}
.cd-bottom{display:flex; flex-direction:column; align-items:center; gap:1.2cqh; min-width:0}
.cd-phase{font:400 clamp(20px,3.7cqh,44px)/1.15 var(--f-ui); letter-spacing:-.01em; text-align:center}
.cd-phase[hidden]{display:none}
/* jam teması ("Tema: …"): sayacın altında; tema boşsa ya da başlamadan önce satır hiç yok */
.cd-theme{font:400 clamp(18px,3cqh,36px)/1.25 var(--f-ui); letter-spacing:-.01em; text-align:center;
  max-width:80cqw; text-wrap:balance; overflow-wrap:anywhere; margin-top:.6cqh}
.cd-theme b{font-weight:700}
.cd-stage.done .cd-theme{visibility:hidden}
.cd-digit-wrap{position:relative; --dpx:100px}
.cd-digits{position:relative; z-index:1; display:flex; align-items:flex-start; justify-content:center;
  font-family:var(--f-num); font-weight:400; font-size:100px; line-height:.9; letter-spacing:-.01em;
  font-variant-numeric:tabular-nums; color:inherit; white-space:nowrap}
/* sabit hane genişliği: rakam değişince sayaç yatayda OYNAMAZ */
.cd-d,.cd-sep{display:inline-block; text-align:center}
.cd-d{width:.72em}
.cd-sep{width:.36em; opacity:.45}
.cd-ghost{display:none; position:absolute; inset:0; z-index:0; opacity:.08; pointer-events:none;
  justify-content:center; line-height:.9; font-variant-numeric:tabular-nums; white-space:nowrap}
.cd-cursor{display:none}
.cd-bar{display:none}
.cd-idle{display:flex; align-items:center; gap:.7em; max-width:72cqw; font:400 clamp(20px,4cqh,44px)/1.3 var(--f-ui); text-align:left}
.cd-pict{display:grid; place-items:center; flex:none; width:2.2em; height:2.2em; border-radius:50%;
  border:3px solid currentColor; transform:rotate(-8deg); position:relative}
.cd-pict::before{content:""; position:absolute; inset:4px; border-radius:50%; border:1.5px solid currentColor}
.cd-pict svg{width:50%; height:50%}

/* süre doldu: rakamlar söner, üstüne eğik çift çerçeveli mühür basılır */
.cd-done-msg{position:absolute; z-index:2; left:50%; top:50%; max-width:92cqw;
  font:700 calc(var(--dpx) * .2)/1.1 var(--f-ui); letter-spacing:-.015em; text-align:center; text-wrap:balance;
  background:var(--stage-bg); color:var(--stage-ink); padding:.45em .8em;
  border:.11em solid currentColor; outline:.04em solid currentColor; outline-offset:-.24em; border-radius:var(--r);
  transform:translate(-50%,-50%) rotate(-4deg); animation:cdStamp .32s var(--ease) both}
@keyframes cdStamp{0%{transform:translate(-50%,-50%) rotate(-4deg) scale(1.5); opacity:0}
  60%{transform:translate(-50%,-50%) rotate(-4deg) scale(.94); opacity:1}
  100%{transform:translate(-50%,-50%) rotate(-4deg) scale(1)}}
.cd-done-msg[hidden]{display:none}
.cd-stage.done .cd-digits,.cd-stage.done .cd-ghost{opacity:.22}
.cd-stage.done .cd-bottom>.cd-phase{visibility:hidden}   /* mühür aynı şeyi söylüyor; yer korunur */

/* ── PUSULA / NUMARATÖR (varsayılan; eski "tabela" kimliği buraya düşer): Alfa Slab hane + altında birim ── */
.cd-style-pusula .cd-digits{gap:.06em}
.cd-cell{display:grid; justify-items:center; min-width:0}
.cd-n{display:flex; line-height:.9; white-space:nowrap}
/* Alfa Slab'ın rakamları orantılı (tnum yok): sabit kutu, saniye değişince sayaç kaymaz */
.cd-style-pusula .cd-d{width:.7em}
.cd-u{display:block; font:400 max(14px,.1em)/1.2 var(--f-ui); letter-spacing:0; opacity:.8; margin-top:.1em; white-space:nowrap}
.cd-style-pusula .cd-sep{width:auto; font-size:.67em; line-height:1.2; padding:0 .06em}

/* alt cetvel: başlangıç · ilerleme · teslim */
.cd-foot{display:grid; gap:1.3cqh}
.cd-track{display:block; height:max(8px,1.1cqh); border-radius:99px; overflow:hidden; background:var(--stage-soft)}
.cd-track i{display:block; height:100%; width:0; border-radius:99px; background:currentColor}
.cd-foot-l{display:grid; grid-template-columns:1fr auto 1fr; gap:2cqw; font:400 clamp(14px,2.05cqh,22px)/1.2 var(--f-ui); opacity:.85; white-space:nowrap}
.cd-foot-l>:last-child{text-align:right}
.cd-foot-l>:nth-child(2){text-align:center}

/* ── diğer 7 kullanıcı stili: karakter korunur, Pusula sahnesine uyarlanır (parıltı/degrade yok) ──
   :is(.cd-digits,.cd-mini) hem sahnede hem stil seçici kartında geçerli */
.cd-style-minimal :is(.cd-digits,.cd-mini){font-family:var(--f-ui); font-weight:300; letter-spacing:-.02em; line-height:1}
.cd-style-minimal .cd-d{width:.64em}
.cd-style-minimal .cd-sep{width:.3em}
.cd-style-segment :is(.cd-digits,.cd-mini){font-family:var(--f-serial); font-weight:700; letter-spacing:0; line-height:1}
.cd-style-segment .cd-d{width:.6em}
.cd-style-segment .cd-sep{width:.42em}
.cd-style-segment .cd-ghost{display:flex; font-family:var(--f-serial); font-weight:700; line-height:1}
/* Kayan kart: her hane mürekkep dolgulu kart, rakam zemin renginde */
.cd-style-flip :is(.cd-digits,.cd-mini){font-family:var(--f-ui); font-weight:800; letter-spacing:0; gap:.05em; line-height:1}
.cd-style-flip .cd-d{width:.74em; padding:.06em 0 .04em; background:var(--stage-ink); color:var(--stage-bg); border-radius:max(3px,.04em)}
.cd-style-flip .cd-sep{width:.3em}
.cd-style-terminal :is(.cd-digits,.cd-mini){font-family:var(--f-serial); font-weight:700; letter-spacing:0; line-height:1}
.cd-style-terminal .cd-d{width:.6em}
.cd-style-terminal .cd-sep{width:.5em; opacity:1}
.cd-style-terminal .cd-cursor{display:inline-block; width:.5em; height:.1em; align-self:flex-end; margin:0 0 .08em .08em; background:currentColor;
  animation:cdBlink 1.1s steps(2,start) infinite}
@keyframes cdBlink{50%{opacity:.15}}
/* PIXEL (8-bit): rakamlar 5×7 piksel ızgarasından çizilir */
.cd-style-pixel :is(.cd-digits,.cd-mini){gap:.12em}
.cd-d.cd-px{width:.78em; height:1em; display:grid; grid-template-columns:repeat(5,1fr);
  grid-auto-rows:1fr; gap:7%; padding:.02em 0}
.cd-px.sep{width:.5em}
.cd-px i.on{background:currentColor}
/* GLITCH: tek başına text-shadow taşıyan stil; ikinci renk + aralıklı sıçrama */
.cd-style-glitch :is(.cd-digits,.cd-mini){text-shadow:.035em 0 var(--accent-2), -.035em 0 var(--glitch-b,#fff);
  animation:cdGlitch 2.4s steps(1) infinite}
@keyframes cdGlitch{
  0%,84%,100%{transform:none}
  86%{transform:translate(.02em,-.012em) skewX(4deg)}
  89%{transform:translate(-.018em,.008em) skewX(-3deg)}
  92%{transform:translate(.008em,0)}
  94%{transform:none}
}
/* CAN BARI: kalan süre = düz dolgulu çubuk */
.cd-style-hpbar .cd-bar{display:block; width:min(72cqw,920px); border:max(2px,.3cqh) solid currentColor; border-radius:99px; padding:max(3px,.45cqh)}
.cd-bar i{display:block; height:clamp(14px,2.6cqh,26px); width:100%; border-radius:99px; background:currentColor; transition:width .9s linear}
.cd-bar.low i{opacity:.55}

/* ── YENİ STİLLER: Kontur · Bilet · Mühür · Halka · İkili · Mekanik · Fiş · Çetele (düz renk; parıltı/degrade yok) ── */
.cd-style-kontur :is(.cd-digits,.cd-mini){color:transparent; -webkit-text-stroke:max(1.5px,.026em) var(--stage-ink)}
.cd-style-kontur .cd-fill{color:var(--stage-ink)}
.cd-style-kontur .cd-sep{color:var(--stage-ink); -webkit-text-stroke:0}
.cd-style-bilet :is(.cd-digits,.cd-mini){gap:.1em}
.cd-tk{--np:calc(100% - .27em); background:var(--stage-ink); color:var(--stage-bg); padding:.1em .13em .07em; border-radius:.07em;
  -webkit-mask:radial-gradient(circle .075em at 0 var(--np),#0000 96%,#000),radial-gradient(circle .075em at 100% var(--np),#0000 96%,#000);
  -webkit-mask-composite:source-in; mask-composite:intersect}
.cd-tk .cd-d,.cd-st .cd-d{width:.7em}
.cd-tk .cd-u{justify-self:stretch; text-align:center; margin-top:.9em; padding-top:.7em; border-top:max(2px,.16em) dashed currentColor; opacity:1}
.cd-style-muhur :is(.cd-digits,.cd-mini){gap:.17em; padding:.1em .04em}
.cd-st{border:.042em solid currentColor; outline:.016em solid currentColor; outline-offset:-.088em; border-radius:.1em;
  padding:.14em .17em .1em; transform:rotate(-3deg)}
.cd-st:nth-child(2n){transform:rotate(2.2deg) translateY(.03em)}
.cd-st:nth-child(3n){transform:rotate(-1.4deg)}
.cd-st .cd-u{font-weight:700; opacity:1}
.cd-style-halka :is(.cd-digits,.cd-mini){gap:.15em}
.cd-rg{position:relative; width:1.55em; grid-template-rows:1.55em auto}
.cd-rg svg{position:absolute; left:0; top:0; width:1.55em; height:1.55em; transform:rotate(-90deg); overflow:visible}
.cd-rg circle{fill:none; stroke-width:6}
.cd-rg .t{stroke:var(--stage-soft)}
.cd-rg .v{stroke:var(--stage-ink)}
.cd-rg .cd-n{font-size:.5em; align-self:center; line-height:1}
.cd-rg .cd-u{margin-top:.6em}
.cd-style-ikili :is(.cd-digits,.cd-mini){gap:.22em; line-height:1}
.cd-bgp{display:flex; gap:.07em}
.cd-bn{display:grid; justify-items:center; gap:.055em; width:.25em}
.cd-bn i{width:.21em; height:.21em; border-radius:50%; box-shadow:inset 0 0 0 max(1.5px,.018em) var(--stage-soft)}
.cd-bn i.on{background:currentColor; box-shadow:none}
.cd-bn b{font:400 .2em/1.1 var(--f-num); margin-top:.3em}
.cd-style-mekanik :is(.cd-digits,.cd-mini){align-items:center; line-height:1}
.cd-odg{border:max(2px,.03em) solid currentColor; border-radius:.07em; line-height:1; overflow:hidden}
.cd-od{height:1.64em; overflow:hidden; border-left:max(1px,.014em) solid var(--stage-soft)}
.cd-od:first-child{border-left:0}
.cd-od>span{display:flex; flex-direction:column; margin-top:-.68em; line-height:1}
.cd-od i{font-style:normal; opacity:.22}
.cd-od b{font-weight:inherit}
.cd-od.roll>span{animation:cdRoll .38s cubic-bezier(.2,.8,.2,1)}
@keyframes cdRoll{from{transform:translateY(1em)}}
@media (prefers-reduced-motion:reduce){ .cd-od.roll>span{animation:none} }
/* Fiş: ortada beyaz kâğıt şerit (tema ne olursa olsun kâğıt beyaz, mürekkep koyu), altı tırtıklı, barkodlu */
.cd-style-fis:not(.is-transparent) .cd-digits,.cd-style-fis .cd-mini{background:#fff; color:#17181c; --stage-ink:#17181c;
  font-family:var(--f-serial); font-weight:700; letter-spacing:0; line-height:1}
.cd-style-fis:not(.is-transparent) .cd-digits{flex-wrap:wrap; row-gap:.1em; padding:.16em .24em .3em;
  -webkit-mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/.14em 100%;
  mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/.14em 100%}
.cd-style-fis:not(.is-transparent) .cd-digits::before{content:""; order:-1; flex:0 0 100%; height:.1em;
  border-top:max(2px,.014em) dashed currentColor; border-bottom:max(2px,.014em) dashed currentColor; opacity:.55}
.cd-style-fis:not(.is-transparent) .cd-digits::after{content:""; flex:0 0 100%; height:.2em;
  background:repeating-linear-gradient(90deg,currentColor 0 .018em,#0000 .018em .045em,currentColor .045em .09em,#0000 .09em .11em,currentColor .11em .125em,#0000 .125em .17em)}
.cd-style-fis .cd-d{width:.6em}
.cd-style-fis .cd-sep{width:.5em; opacity:1}
/* Çetele: her saat bir oy kutusu; geçen saatler çarpılanır, içinde bulunulan saat dolu */
.cd-style-cetele .cd-digits{gap:.06em}
.cd-style-cetele .cd-d{width:.7em}
.cd-style-cetele .cd-sep{width:auto; font-size:.67em; line-height:1.2; padding:0 .06em}
.cd-tally{display:none}
.cd-style-cetele .cd-tally{display:grid; grid-template-columns:repeat(var(--cols,24),minmax(0,5cqh)); justify-content:center;
  gap:max(3px,.55cqh); width:min(80cqw,1240px); margin-top:1cqh}
.cd-tally i{aspect-ratio:1; border:max(1.5px,.22cqh) solid currentColor; border-radius:2px}
.cd-tally i.x{opacity:.5; background:linear-gradient(45deg,#0000 44%,currentColor 44% 56%,#0000 56%),linear-gradient(-45deg,#0000 44%,currentColor 44% 56%,#0000 56%)}
.cd-tally i.now{background:currentColor}
.cd-stage.done .cd-tally{opacity:.5}

/* ── SAYDAM (OBS katmanı): yayının sol-altına binen plaka ── */
.cd-plate{position:absolute; left:3cqw; bottom:5cqh; display:flex; align-items:stretch; max-width:94cqw;
  box-shadow:0 12px 30px -12px rgba(0,0,0,.6); border-radius:var(--r); overflow:hidden}
.cd-who{background:var(--accent); color:var(--accent-ink); padding:1.4cqh 1.4cqw; display:grid; align-content:center; gap:.3cqh;
  font:400 clamp(14px,1.9cqh,20px)/1.25 var(--f-ui); min-width:0}
.cd-who b{font-size:1.3em; font-weight:700; letter-spacing:-.015em; overflow-wrap:anywhere}
.cd-who .cd-wtheme b{font-size:1em}
.cd-t{background:#fff; color:#17181c; padding:1cqh 1.6cqw; display:grid; align-content:center; gap:.2cqh; min-width:0}
.cd-t small{font:400 clamp(12px,1.6cqh,17px)/1.2 var(--f-ui); color:#5b5f69}
.cd-t .cd-digits{font-size:clamp(40px,6.4cqh,72px); justify-content:flex-start; --stage-ink:#17181c; --stage-bg:#fff}
.cd-t .cd-sep{opacity:1}
.cd-t .cd-idle{font-size:clamp(14px,2.2cqh,22px); max-width:40cqw}
.cd-t .cd-bar{display:none}
.cd-pdone{font:700 clamp(22px,4.2cqh,44px)/1.15 var(--f-ui); letter-spacing:-.015em; max-width:44cqw; text-wrap:balance}

/* sahne ölçerek boyutlanır/yerleşir: geçiş OLMAMALI (ölçüm eski boyutu okurdu). Can barı dolumu kendi geçişini korur. */
.cd-stage :is(.cd-bottom,.cd-digit-wrap,.cd-digits,.cd-ghost,.cd-d,.cd-sep,.cd-phase,.cd-cell){transition:none !important}
</style>
</head>
<body>
<div class="cd-bg" id="cdBg"></div>
<canvas id="fx"></canvas>
<div class="cd-frame" id="frame"></div>
<button id="fsBtn" type="button" hidden title="F11" aria-label="F11"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button>
<script>
const qs=new URLSearchParams(location.search);
const TRANSPARENT=!!qs.get("transparent");
if(TRANSPARENT) document.body.classList.add("transparent");

/* ============================================================
   ARKA PLAN EFEKTİ — launcher motorundan birebir (14 efekt)
   Tema renklerini canlı okur; rAF/resize/aç-kapa/intensity yönetir.
   ============================================================ */
function themeColors(){
  const cs=getComputedStyle(document.documentElement);
  const g=v=>cs.getPropertyValue(v).trim()||"#ffffff";
  const acc=g("--fx-accent"), bg=g("--fx-bg");
  return { accent:acc, accent2:(g("--fx-accent2")||acc), text:g("--fx-text"), bg, bg2:bg, surface:bg };
}
function hexToRgb(hex){ hex=(hex||"#000").replace("#",""); if(hex.length===3) hex=hex.split("").map(c=>c+c).join("");
  const n=parseInt(hex.slice(0,6),16); return {r:(n>>16)&255,g:(n>>8)&255,b:n&255}; }
function rgba(hex,a){ const c=hexToRgb(hex); return `rgba(${c.r},${c.g},${c.b},${a})`; }
function lerpColor(h1,h2,t){ const a=hexToRgb(h1),b=hexToRgb(h2);
  return `rgb(${Math.round(a.r+(b.r-a.r)*t)},${Math.round(a.g+(b.g-a.g)*t)},${Math.round(a.b+(b.b-a.b)*t)})`; }
const rnd=(a,b)=>a+Math.random()*(b-a);
const Effects={
  none:{ init(){}, frame(ctx,w,h){ ctx.clearRect(0,0,w,h); } },
  snow:{ init(ctx,w,h,o){ this.p=Array.from({length:o.count},()=>({x:Math.random()*w,y:Math.random()*h,r:rnd(1,3.4),sp:rnd(.3,1.1),dr:rnd(-.4,.4),ph:rnd(0,6.28)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors();
      for(const f of this.p){ f.y+=f.sp*o.speed; f.x+=Math.sin(t*0.001+f.ph)*0.3+f.dr;
        if(f.y>h+5){f.y=-5;f.x=Math.random()*w} if(f.x>w+5)f.x=-5; if(f.x<-5)f.x=w+5;
        ctx.beginPath();ctx.arc(f.x,f.y,f.r,0,6.283);ctx.fillStyle=rgba(c.text,0.55*(f.r/3.4));ctx.fill(); } } },
  rain:{ init(ctx,w,h,o){ this.p=Array.from({length:o.count},()=>({x:Math.random()*w,y:Math.random()*h,len:rnd(10,26),sp:rnd(7,15)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); ctx.lineWidth=1.1;
      for(const d of this.p){ d.y+=d.sp*o.speed; d.x+=d.sp*0.32*o.speed;
        if(d.y>h){d.y=-d.len;d.x=Math.random()*w}
        ctx.strokeStyle=rgba(c.accent,0.22); ctx.beginPath(); ctx.moveTo(d.x,d.y); ctx.lineTo(d.x-d.len*0.32,d.y-d.len); ctx.stroke(); } } },
  starfield:{ init(ctx,w,h,o){ this.cx=w/2;this.cy=h/2; this.s=Array.from({length:o.count},()=>({x:rnd(-w,w),y:rnd(-h,h),z:rnd(1,w)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); const cx=w/2,cy=h/2;
      for(const s of this.s){ s.z-=2.2*o.speed; if(s.z<1){s.x=rnd(-w,w);s.y=rnd(-h,h);s.z=w}
        const k=128/s.z, x=cx+s.x*k, y=cy+s.y*k, px=cx+s.x*(128/(s.z+2.2*o.speed)), py=cy+s.y*(128/(s.z+2.2*o.speed));
        const a=Math.min(1,(w-s.z)/w); ctx.strokeStyle=rgba(c.accent,a*0.8); ctx.lineWidth=Math.max(.5,(1-s.z/w)*2.4);
        ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(x,y);ctx.stroke(); } } },
  plexus:{ init(ctx,w,h,o){ const n=Math.min(o.count,140); this.p=Array.from({length:n},()=>({x:Math.random()*w,y:Math.random()*h,vx:rnd(-.4,.4),vy:rnd(-.4,.4)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); const d2=150*150;
      for(const p of this.p){ p.x+=p.vx*o.speed;p.y+=p.vy*o.speed; if(p.x<0||p.x>w)p.vx*=-1; if(p.y<0||p.y>h)p.vy*=-1; }
      for(let i=0;i<this.p.length;i++){ const a=this.p[i];
        for(let j=i+1;j<this.p.length;j++){ const b=this.p[j]; const dx=a.x-b.x,dy=a.y-b.y,dd=dx*dx+dy*dy;
          if(dd<d2){ ctx.strokeStyle=rgba(c.accent,(1-dd/d2)*0.3); ctx.lineWidth=.7; ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke(); } }
        ctx.beginPath();ctx.arc(a.x,a.y,2,0,6.283);ctx.fillStyle=rgba(c.accent,0.8);ctx.fill(); } } },
  orbs:{ init(ctx,w,h,o){ const n=Math.max(6,Math.round(o.count/14)); this.o=Array.from({length:n},()=>({x:Math.random()*w,y:Math.random()*h,r:rnd(40,150),vx:rnd(-.3,.3),vy:rnd(-.3,.3),a:rnd(.05,.18),c:Math.random()<.5})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors();
      for(const b of this.o){ b.x+=b.vx*o.speed;b.y+=b.vy*o.speed;
        if(b.x<-b.r)b.x=w+b.r; if(b.x>w+b.r)b.x=-b.r; if(b.y<-b.r)b.y=h+b.r; if(b.y>h+b.r)b.y=-b.r;
        const col=b.c?c.accent:c.accent2; const g=ctx.createRadialGradient(b.x,b.y,0,b.x,b.y,b.r);
        g.addColorStop(0,rgba(col,b.a)); g.addColorStop(1,rgba(col,0)); ctx.fillStyle=g;ctx.beginPath();ctx.arc(b.x,b.y,b.r,0,6.283);ctx.fill(); } } },
  matrix:{ init(ctx,w,h,o){ this.fs=16; this.cols=Math.floor(w/this.fs); this.y=Array.from({length:this.cols},()=>rnd(-50,0)); this.glyph="0123456789<>[]{}#$%&ABCDEF"; },
    frame(ctx,w,h,t,o){ const c=themeColors(); ctx.fillStyle=rgba(c.bg,0.12); ctx.fillRect(0,0,w,h); ctx.font=this.fs+"px monospace";
      for(let i=0;i<this.cols;i++){ const ch=this.glyph[Math.floor(Math.random()*this.glyph.length)]; const x=i*this.fs,y=this.y[i]*this.fs;
        ctx.fillStyle=rgba(c.text,0.9); ctx.fillText(ch,x,y); ctx.fillStyle=rgba(c.accent,0.85); ctx.fillText(ch,x,y-this.fs);
        if(y>h&&Math.random()>0.975)this.y[i]=0; this.y[i]+=0.45*o.speed; } } },
  aurora:{ init(ctx,w,h,o){ this.blobs=Array.from({length:4},(_,i)=>({ph:rnd(0,6.28),sp:rnd(.0002,.0006),r:rnd(.4,.7),i})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); const cols=[c.accent,c.accent2,c.accent,c.accent2];
      for(const b of this.blobs){ const x=w*(0.5+0.4*Math.sin(t*b.sp*o.speed+b.ph)); const y=h*(0.4+0.35*Math.cos(t*b.sp*1.4*o.speed+b.ph)); const rr=Math.min(w,h)*b.r;
        const g=ctx.createRadialGradient(x,y,0,x,y,rr); g.addColorStop(0,rgba(cols[b.i],0.22)); g.addColorStop(1,rgba(cols[b.i],0)); ctx.fillStyle=g; ctx.beginPath();ctx.arc(x,y,rr,0,6.283);ctx.fill(); } } },
  confetti:{ init(ctx,w,h,o){ this.p=Array.from({length:o.count},()=>this.spawn(w,h,true)); },
    spawn(w,h,init){ return {x:Math.random()*w,y:init?Math.random()*h:-10,vx:rnd(-1,1),vy:rnd(2,5),s:rnd(5,11),rot:rnd(0,6.28),vr:rnd(-.2,.2),k:Math.random()}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); const pal=[c.accent,c.accent2,c.text];
      for(let i=0;i<this.p.length;i++){ const q=this.p[i]; q.x+=q.vx*o.speed;q.y+=q.vy*o.speed;q.rot+=q.vr*o.speed; if(q.y>h+12)this.p[i]=this.spawn(w,h,false);
        ctx.save();ctx.translate(q.x,q.y);ctx.rotate(q.rot); ctx.fillStyle=pal[Math.floor(q.k*pal.length)]; ctx.globalAlpha=.85; ctx.fillRect(-q.s/2,-q.s/2,q.s,q.s*0.6); ctx.restore();ctx.globalAlpha=1; } } },
  fireflies:{ init(ctx,w,h,o){ this.p=Array.from({length:o.count},()=>({x:Math.random()*w,y:Math.random()*h,vx:rnd(-.3,.3),vy:rnd(-.6,-.1),ph:rnd(0,6.28),r:rnd(1,2.6)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors();
      for(const f of this.p){ f.x+=f.vx*o.speed+Math.sin(t*0.001+f.ph)*0.2; f.y+=f.vy*o.speed; if(f.y<-5){f.y=h+5;f.x=Math.random()*w}
        const a=0.4+0.5*Math.sin(t*0.003+f.ph); const g=ctx.createRadialGradient(f.x,f.y,0,f.x,f.y,f.r*4); g.addColorStop(0,rgba(c.accent,a)); g.addColorStop(1,rgba(c.accent,0));
        ctx.fillStyle=g;ctx.beginPath();ctx.arc(f.x,f.y,f.r*4,0,6.283);ctx.fill(); ctx.fillStyle=rgba(c.text,a);ctx.beginPath();ctx.arc(f.x,f.y,f.r,0,6.283);ctx.fill(); } } },
  gradient:{ init(){}, frame(ctx,w,h,t,o){ const c=themeColors(); const a=(Math.sin(t*0.0003*o.speed)+1)/2; const x1=w*a,y1=h*(1-a),x2=w*(1-a),y2=h*a;
      const g=ctx.createLinearGradient(x1,y1,x2,y2); g.addColorStop(0,rgba(c.accent,0.5)); g.addColorStop(.5,rgba(c.bg,0.2)); g.addColorStop(1,rgba(c.accent2,0.5));
      ctx.clearRect(0,0,w,h); ctx.fillStyle=g; ctx.fillRect(0,0,w,h); } },
  lowpoly:{ init(ctx,w,h,o){ const n=Math.max(6,Math.round(o.count/12)); this.tr=Array.from({length:n},()=>({x:Math.random()*w,y:Math.random()*h,r:rnd(30,90),rot:rnd(0,6.28),vr:rnd(-.005,.005),vx:rnd(-.25,.25),vy:rnd(-.25,.25),sides:Math.random()<.5?3:4})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); ctx.lineWidth=1.2;
      for(const p of this.tr){ p.x+=p.vx*o.speed;p.y+=p.vy*o.speed;p.rot+=p.vr*o.speed; if(p.x<-p.r)p.x=w+p.r; if(p.x>w+p.r)p.x=-p.r; if(p.y<-p.r)p.y=h+p.r; if(p.y>h+p.r)p.y=-p.r;
        ctx.strokeStyle=rgba(c.accent,0.28); ctx.beginPath(); for(let i=0;i<=p.sides;i++){ const a=p.rot+i/p.sides*6.283; const x=p.x+Math.cos(a)*p.r,y=p.y+Math.sin(a)*p.r; i?ctx.lineTo(x,y):ctx.moveTo(x,y); } ctx.stroke(); } } },
  bubbles:{ init(ctx,w,h,o){ this.p=Array.from({length:o.count},()=>({x:Math.random()*w,y:Math.random()*h,r:rnd(4,16),sp:rnd(.5,1.6),ph:rnd(0,6.28),wob:rnd(.4,1.1)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors(); ctx.lineWidth=1.2;
      for(const b of this.p){ b.y-=b.sp*o.speed; b.x+=Math.sin(t*0.001+b.ph)*b.wob*0.5; if(b.y<-b.r){b.y=h+b.r;b.x=Math.random()*w}
        ctx.strokeStyle=rgba(c.accent,0.4); ctx.fillStyle=rgba(c.accent,0.06); ctx.beginPath();ctx.arc(b.x,b.y,b.r,0,6.283);ctx.fill();ctx.stroke();
        ctx.fillStyle=rgba(c.text,0.4); ctx.beginPath();ctx.arc(b.x-b.r*0.3,b.y-b.r*0.3,b.r*0.2,0,6.283);ctx.fill(); } } },
  waves:{ init(ctx,w,h,o){ this.bars=64; this.ph=Array.from({length:this.bars},(_,i)=>i*0.4); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); const c=themeColors();
      for(let l=0;l<3;l++){ ctx.beginPath(); ctx.strokeStyle=rgba(l%2?c.accent2:c.accent,0.3-l*0.08); ctx.lineWidth=2;
        for(let x=0;x<=w;x+=8){ const y=h*0.78+Math.sin(x*0.012+t*0.002*o.speed+l*1.3)*(28+l*14); x?ctx.lineTo(x,y):ctx.moveTo(x,y); } ctx.stroke(); }
      const bw=w/this.bars; for(let i=0;i<this.bars;i++){ const v=(Math.sin(t*0.004*o.speed+this.ph[i])+1)/2; const bh=20+v*120; const x=i*bw;
        const g=ctx.createLinearGradient(0,h,0,h-bh); g.addColorStop(0,rgba(c.accent,0.55)); g.addColorStop(1,rgba(c.accent2,0.05)); ctx.fillStyle=g; ctx.fillRect(x+bw*0.18,h-bh,bw*0.64,bh); } } }
};
function makeEffectController(canvas){
  const ctx=canvas.getContext("2d");
  let inst=Object.create(Effects.snow), opts={count:150,speed:1}, raf=null, running=false, w=0,h=0,dpr=1;
  function resize(){ dpr=Math.min(window.devicePixelRatio||1,2); w=canvas.clientWidth; h=canvas.clientHeight;
    if(w<1||h<1) return; canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr); ctx.setTransform(dpr,0,0,dpr,0,0); if(inst.init) inst.init(ctx,w,h,opts); }
  function loop(ts){ if(!running) return; if(w>0&&h>0) inst.frame(ctx,w,h,ts||0,opts); else resize(); raf=requestAnimationFrame(loop); }
  function start(){ if(running) return; running=true; raf=requestAnimationFrame(loop); }
  function stop(){ running=false; if(raf)cancelAnimationFrame(raf); if(w>0&&h>0)ctx.clearRect(0,0,w,h); }
  function setEffect(name,intensity,speed){ inst=Object.create(Effects[name]?Effects[name]:Effects.none);
    if(intensity!=null) opts.count=Math.max(0,Math.round(intensity)); if(speed!=null) opts.speed=speed; resize(); }
  function setEnabled(on){ on?start():stop(); }
  window.addEventListener("resize",resize);
  document.addEventListener("visibilitychange",()=>{ document.hidden?stop():(running||start()); });
  resize();
  return { setEffect, setEnabled };
}
let fxCtl=null;
function applyEffect(){
  const cv=document.getElementById("fx");
  if(TRANSPARENT){ cv.style.display="none"; if(fxCtl) fxCtl.setEnabled(false); return; }
  cv.style.display="";
  if(!fxCtl) fxCtl=makeEffectController(cv);
  const e=(CFG&&CFG.effect)||{};
  fxCtl.setEffect(e.name||"snow", (e.intensity!=null?e.intensity:150), 1);
  fxCtl.setEnabled(e.enabled!==false);
}

/* ── SAHNE MOTORU — frontend/index.html ile eşlenmeli (cdStageHTML / cdStageSync / cdStageFit …) ── */
/* "pusula" = Numaratör (varsayılan). Kayıtlı eski kimlikler BOZULMAZ: "tabela" ve tasarımdan çıkan
   "neon"/"ice" (parıltı/degrade) aynı Pusula görünümüne düşer. */
const CD_STYLE_IDS=["pusula","minimal","segment","flip","terminal","pixel","glitch","hpbar","kontur","bilet","muhur","halka","ikili","mekanik","fis","cetele"];
const CD_STYLE_ALIAS={tabela:"pusula", neon:"pusula", ice:"pusula"};
const CD_DEFAULT_STYLE="pusula";
function cdStyleOf(cd){ const s=cd&&cd.style; const a=CD_STYLE_ALIAS[s]||s; return CD_STYLE_IDS.includes(a)?a:CD_DEFAULT_STYLE; }
const CD_PICT={
  clock:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><circle cx="12" cy="12" r="8"/><path d="M12 7.5v4.5l3 2"/></svg>`
};
const CD_PIX={
  "0":"01110"+"10001"+"10011"+"10101"+"11001"+"10001"+"01110",
  "1":"00100"+"01100"+"00100"+"00100"+"00100"+"00100"+"01110",
  "2":"01110"+"10001"+"00001"+"00010"+"00100"+"01000"+"11111",
  "3":"11111"+"00010"+"00100"+"00010"+"00001"+"10001"+"01110",
  "4":"00010"+"00110"+"01010"+"10010"+"11111"+"00010"+"00010",
  "5":"11111"+"10000"+"11110"+"00001"+"00001"+"10001"+"01110",
  "6":"00110"+"01000"+"10000"+"11110"+"10001"+"10001"+"01110",
  "7":"11111"+"00001"+"00010"+"00100"+"01000"+"01000"+"01000",
  "8":"01110"+"10001"+"10001"+"01110"+"10001"+"10001"+"01110",
  "9":"01110"+"10001"+"10001"+"01111"+"00001"+"00010"+"01100",
  ":":"00000"+"00100"+"00100"+"00000"+"00100"+"00100"+"00000",
  "-":"00000"+"00000"+"00000"+"01110"+"00000"+"00000"+"00000"
};
function cdEsc(s){ return String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
/* compact: OBS plakası — birim etiketleri yok */
function cdDigitsHTML(str,style,T,compact,o){
  const parts=str.split(":"), U=parts.length===4?["unit_d","unit_h","unit_m","unit_s"]:["unit_h","unit_m","unit_s"];
  const ds=p=>[...p].map(d=>`<span class="cd-d">${d}</span>`).join("");
  const un=i=>`<span class="cd-u">${cdEsc(T?T(U[i]):"")}</span>`;
  const SEP=`<span class="cd-sep">:</span>`;
  if(!compact){
    if(style==="pusula"||style==="cetele")
      return parts.map((p,i)=>(i?SEP:"")+`<span class="cd-cell"><span class="cd-n">${ds(p)}</span>${un(i)}</span>`).join("");
    /* Bilet: her birim delikli bilet koçanı · Mühür: her birim eğik çift çerçeveli damga */
    if(style==="bilet"||style==="muhur"){ const k=style==="bilet"?"cd-tk":"cd-st";
      return parts.map((p,i)=>`<span class="cd-cell ${k}"><span class="cd-n">${ds(p)}</span>${un(i)}</span>`).join(""); }
    /* Kontur: içi boş dev rakamlar, yalnız saniye dolu */
    if(style==="kontur")
      return parts.map((p,i)=>(i?SEP:"")+`<span class="cd-n${i===parts.length-1?" cd-fill":""}">${ds(p)}</span>`).join("");
    /* Halka: her birimin çevresinde kalan payı gösteren düz halka */
    if(style==="halka"){ const H=(o&&o.hours)||48;
      return parts.map((p,i)=>{ const v=+p, k=U[i];
        const mx=(k==="unit_s"||k==="unit_m")?60:k==="unit_h"?(parts.length===4?24:Math.max(H,v,1)):Math.max(v,1);
        const pc=Math.max(0,Math.min(100,v/mx*100)).toFixed(1);
        return `<span class="cd-cell cd-rg"><svg viewBox="0 0 100 100" aria-hidden="true"><circle class="t" cx="50" cy="50" r="45"/><circle class="v" cx="50" cy="50" r="45" pathLength="100" stroke-dasharray="${pc} 100"/></svg><span class="cd-n">${ds(p)}</span>${un(i)}</span>`; }).join(""); }
    /* İkili: her hane 8-4-2-1 noktalarıyla (BCD), altında küçük rakam */
    if(style==="ikili")
      return parts.map(p=>`<span class="cd-bgp">`+[...p].map(d=>`<span class="cd-bn">${[8,4,2,1].map(b=>`<i${(+d&b)?' class="on"':""}></i>`).join("")}<b>${d}</b></span>`).join("")+`</span>`).join("");
    /* Mekanik: kilometre sayacı penceresi; üstte/altta komşu rakamlar, değişen hane yuvarlanır */
    if(style==="mekanik"){ const pv=(o&&o.prev&&o.prev.length===str.length)?o.prev:""; let ix=0;
      return parts.map((p,i)=>{ const h=[...p].map(d=>{ const n=+d, ch=pv&&pv[ix]!==d; ix++;
          return `<span class="cd-d cd-od${ch?" roll":""}"><span><i>${(n+1)%10}</i><b>${d}</b><i>${(n+9)%10}</i></span></span>`; }).join(""); ix++;
        return (i?SEP:"")+`<span class="cd-n cd-odg">${h}</span>`; }).join(""); }
  }
  if(style==="pixel")
    return [...str].map(ch=>{
      const bm=CD_PIX[ch]||CD_PIX["-"];
      return `<span class="cd-d cd-px${ch===":"?" sep":""}">${[...bm].map(b=>`<i class="${b==="1"?"on":""}"></i>`).join("")}</span>`;
    }).join("");
  return [...str].map(ch=>ch===":"?SEP:`<span class="cd-d">${ch}</span>`).join("")
    +`<span class="cd-cursor">&nbsp;</span>`;
}
function cdParts(ms,daysSplit){
  let s=Math.max(0,Math.ceil(ms/1000));
  const sec=s%60, min=Math.floor(s/60)%60;
  if(daysSplit&&s>=86400) return [Math.floor(s/86400),Math.floor(s/3600)%24,min,sec];
  return [Math.floor(s/3600),min,sec];
}
function cdStr(ms,daysSplit){ return cdParts(ms,daysSplit).map(v=>String(v).padStart(2,"0")).join(":"); }
/* Mutlak başlangıç: sunucu startMs gönderir (JamDeck bilgisayarının saat dilimiyle çözülmüş). Eskiden
   startAt ("2026-12-11T18:00", dilimsiz) TARAYICININ diliminde çözülüyordu: başka dilimdeki yayın
   PC'si/telefon sayacı saatlerce kaymış gösteriyordu. CLOCK_OFF: sunucu saati − bu cihazın saati. */
let CLOCK_OFF=0;
function cdNow(){ return Date.now()+CLOCK_OFF; }
function cdStartMs(cd){
  if(!cd||!cd.startAt) return NaN;
  return (typeof cd.startMs==="number"&&isFinite(cd.startMs))?cd.startMs:Date.parse(cd.startAt);
}
function cdTimes(cd){
  const s=cdStartMs(cd); if(isNaN(s)) return null;
  const h=parseFloat(cd.durationHours)||48; return {start:s, end:s+h*3600e3, hours:h};
}
function cdWhen(ms,lang){
  const o={weekday:"long",hour:"2-digit",minute:"2-digit"};
  const off=CFG&&CFG.countdown&&typeof CFG.countdown.tzOffsetMin==="number"?CFG.countdown.tzOffsetMin:null;
  /* saat, JamDeck bilgisayarının (mekanın) yerel saatiyle yazılır — izleyen cihazın diliminden bağımsız */
  try{ if(off!==null) return new Date(ms+off*60000).toLocaleString(lang||undefined,Object.assign({timeZone:"UTC"},o));
       return new Date(ms).toLocaleString(lang||undefined,o); }
  catch(e){ return new Date(ms).toLocaleString(); }
}
function cdPct(f,lang){
  try{ return new Intl.NumberFormat(lang||undefined,{style:"percent",maximumFractionDigits:0}).format(f); }
  catch(e){ return Math.round(f*100)+"%"; }
}
function cdInitials(name){
  const w=String(name||"").trim().split(/\s+/).filter(x=>/^\p{L}/u.test(x));
  return (w.length>1?w[0][0]+w[1][0]:(w[0]||"").slice(0,2)).toLocaleUpperCase();
}
function cdBgDim(cd){ const v=Number(cd&&cd.bgDim); return isNaN(v)||cd.bgDim==null?22:Math.max(0,Math.min(80,v)); }
function cdBgBright(cd){ const v=Number(cd&&cd.bgBright); return isNaN(v)||cd.bgBright==null?100:Math.max(50,Math.min(200,v)); }
function cdBgStyle(cd){ return `--bg-dim:${cdBgDim(cd)/100};filter:brightness(${cdBgBright(cd)/100})`; }
/* logo yerleşimi (yuva başına): boyut % + yatay/dikey kaydırma. transform kullanılır → düzeni itmez,
   logo sayacın üstüne/yanına serbestçe taşınabilir. Köken yuvaya göre: sol=sol, orta=orta, sağ=sağ. */
function cdLogoLay(cd,slot){
  const n=(v,d,lo,hi)=>{ v=Number(v); return isFinite(v)?Math.min(hi,Math.max(lo,v)):d; };
  const k="logo"+slot;
  return { s:n(cd&&cd[k+"Size"],100,30,400), x:n(cd&&cd[k+"X"],0,-60,60), y:n(cd&&cd[k+"Y"],0,-10,90) };
}
function cdLogoStyle(cd,slot){
  const L=cdLogoLay(cd,slot), o={Left:"left center",Center:"center center",Right:"right center"}[slot];
  return (L.s===100&&!L.x&&!L.y)?"":`transform:translate(${L.x}cqw,${L.y}cqh) scale(${L.s/100});transform-origin:${o}`;
}
function cdClockLayout(cd){
  const n=(v,d,lo,hi)=>{ if(v==null||v==="") return d; v=Number(v); return isNaN(v)?d:Math.max(lo,Math.min(hi,v)); };
  return { s:n(cd&&cd.clockSize,100,30,130), x:n(cd&&cd.clockX,0,-45,45), y:n(cd&&cd.clockY,0,-70,10) };
}
function cdPlaceBottom(bottom,stage,cd){
  if(!bottom||!stage) return;
  const L=cdClockLayout(cd), W=stage.clientWidth, H=stage.clientHeight;
  let dx=L.x*W/100, dy=L.y*H/100;
  bottom.style.transform="none";
  const s=stage.getBoundingClientRect(), b=bottom.getBoundingClientRect();
  const k=(W&&s.width)?s.width/W:1;
  const left=(b.left-s.left)/k, top=(b.top-s.top)/k, bw=b.width/k, bh=b.height/k;
  const fit=(pos,size,d,total)=> size>=total ? (total-size)/2-pos : Math.max(-pos, Math.min(total-size-pos, d));
  dx=fit(left,bw,dx,W); dy=fit(top,bh,dy,H);
  bottom.style.transform=`translate(${Math.round(dx)}px,${Math.round(dy)}px)`;
}
function cdScaledPx(autoPx,fitW,cd){
  const L=cdClockLayout(cd);
  return Math.max(24, Math.min(autoPx*L.s/100, Math.max(autoPx, fitW*1.04)));
}
function cdPhaseKey(phase){ return phase==="pre"?"pre":phase==="done"?"over":"main"; }
/* saydam OBS katmanı: sol-alt plaka (vurgu: jam adı + teslim; beyaz: faz + süre) */
/* "Tema: …" — şablonun {t} yeri kalın; tema boşsa ya da başlamadan önceyse (tema açıklanmadı) yok */
function cdThemeLine(c,st){
  const th=String(c.jamTheme||"").trim();
  if(!th||st.phase==="pre"||st.phase==="idle") return "";
  const tpl=c.T("theme_line")||"{t}", k=tpl.indexOf("{t}");
  return k<0?`${cdEsc(tpl)} <b>${cdEsc(th)}</b>`:`${cdEsc(tpl.slice(0,k))}<b>${cdEsc(th)}</b>${cdEsc(tpl.slice(k+3))}`;
}
function cdPlateHTML(c,st,style,id){
  const cd=c.cd||{}, T=c.T, tm=cdTimes(cd);
  const sub=tm?`${cdEsc(T("deadline"))} · ${cdEsc(cdWhen(tm.end,c.lang))}`:"";
  const th=cdThemeLine(c,st);
  const who=(c.jamName||sub||th)?`<div class="cd-who">${c.jamName?`<b>${cdEsc(c.jamName)}</b>`:""}${th?`<span class="cd-wtheme">${th}</span>`:""}${sub?`<span>${sub}</span>`:""}</div>`:"";
  const t=st.phase==="idle"
    ?`<div class="cd-t"><div class="cd-idle">${cdEsc(T("empty"))}</div></div>`
    :st.phase==="done"
    ?`<div class="cd-t"><small>${cdEsc(T("over"))}</small><b class="cd-pdone" role="status">${cdEsc(T("done"))}</b></div>`
    :`<div class="cd-t"><small${id("phase")}${cd.showPhase===false?" hidden":""}>${cdEsc(T(cdPhaseKey(st.phase)))}</small>
       <div class="cd-digit-wrap"><div class="cd-ghost"${id("ghost")} aria-hidden="true"></div><div class="cd-digits"${id("digits")}></div></div></div>`;
  return `<div class="cd-plate${st.phase==="done"?" done":""}">${who}${t}</div>`;
}
function cdStageHTML(c,st){
  const cd=c.cd||{}, style=cdStyleOf(cd), T=c.T;
  const id=n=>c.ids==null?"":` id="${c.ids?c.ids+n[0].toUpperCase()+n.slice(1):n}"`;
  const cls=`cd-stage cd-style-${style}${st.phase==="done"?" done":""}${c.transparent?" is-transparent":""}`;
  if(c.transparent)
    return `<div class="${cls}" data-phase="${st.phase}"${id("stage")}>${cdPlateHTML(c,st,style,id)}</div>`;
  const img=(src,slot)=>{ if(!src) return ""; const ls=slot?cdLogoStyle(cd,slot):"";
    return `<img src="${cdEsc(src)}" alt=""${slot?` data-cdlogo="${slot}"`:""}${ls?` style="${ls}"`:""}>`; };
  const center=cd.logoCenter||c.jamLogo;
  const bg=(c.bg&&cd.background)?`<div class="cd-bg"${id("bg")} style="background-image:url('${cdEsc(cd.background)}');${cdBgStyle(cd)}"></div>`:"";
  const fx=c.fx?`<canvas class="cd-fx"${id("fx")}></canvas>`:"";
  const ini=cdInitials(c.jamName);
  const mark=center?img(center,"Center"):(ini?`<span class="cd-mark" aria-hidden="true">${cdEsc(ini)}</span>`:"");
  /* jam adı yalnız logo YOKKEN yazılır (baş harf işaretinin yanında); logo varsa logo tek başına durur */
  const top=`<div class="cd-top"><div class="cd-side">${img(cd.logoLeft,"Left")}</div>
    <div class="cd-mid">${mark}${(c.jamName&&!center)?`<span class="cd-name">${cdEsc(c.jamName)}</span>`:""}</div>
    <div class="cd-side r">${img(cd.logoRight,"Right")}</div></div>`;
  let body, foot="";
  if(st.phase==="idle"){
    body=`<div class="cd-idle"><span class="cd-pict" aria-hidden="true">${CD_PICT.clock}</span><span>${cdEsc(T("empty"))}</span></div>`;
  } else {
    body=`<div class="cd-bottom"${id("bottom")}>
      <div class="cd-phase"${id("phase")}${cd.showPhase===false?" hidden":""}>${cdEsc(T(cdPhaseKey(st.phase)))}</div>
      <div class="cd-digit-wrap"><div class="cd-ghost"${id("ghost")} aria-hidden="true"></div><div class="cd-digits"${id("digits")}></div>
        <div class="cd-done-msg" role="status"${id("doneMsg")}${st.phase==="done"?"":" hidden"}>${cdEsc(T("done"))}</div></div>
      <div class="cd-bar"${id("bar")}><i></i></div>
      <div class="cd-tally" aria-hidden="true"></div>
      ${(th=>th?`<div class="cd-theme"${id("theme")}>${th}</div>`:"")(cdThemeLine(c,st))}
    </div>`;
    const tm=cdTimes(cd);
    if(tm){
      const w=ms=>cdEsc(cdWhen(ms,c.lang));
      const left=`<span>${cdEsc(T(st.phase==="pre"?"starts":"started"))} · ${w(tm.start)}</span>`;
      const mid=st.phase==="pre"?`<span>${tm.hours} ${cdEsc(T("unit_h"))}</span>`:`<span class="cd-pct"></span>`;
      const right=`<span>${cdEsc(T("deadline"))} · ${w(tm.end)}</span>`;
      foot=`<div class="cd-foot"><span class="cd-track"><i></i></span><div class="cd-foot-l">${left}${mid}${right}</div></div>`;
    }
  }
  return `<div class="${cls}" data-phase="${st.phase}"${id("stage")}>${bg}${fx}${top}<div class="cd-body">${body}</div>${foot}</div>`;
}
function cdStageSync(el,c,st){
  if(!el||el.dataset.phase!==st.phase) return false;
  if(st.phase==="idle") return true;
  const cd=c.cd||{}, style=cdStyleOf(cd), tm=cdTimes(cd);
  const span=tm?tm.end-tm.start:48*3600e3;
  const f=Math.max(0,Math.min(1,st.phase==="main"?1-st.deltaMs/span:st.phase==="done"?1:0));
  const tr=el.querySelector(".cd-track i");
  if(tr) tr.style.width=(f*100).toFixed(2)+"%";
  const pc=el.querySelector(".cd-pct");
  if(pc){ const s=cdPct(Math.floor(f*100)/100,c.lang); if(pc.textContent!==s) pc.textContent=s; }
  const bar=el.querySelector(".cd-bar");
  if(bar){ let frac=st.phase==="main"?st.deltaMs/span:st.phase==="pre"?1:0; frac=Math.max(0,Math.min(1,frac));
    bar.classList.toggle("low", st.phase!=="pre"&&frac<=.25); bar.querySelector("i").style.width=(frac*100)+"%"; }
  const tl=el.querySelector(".cd-tally");
  if(tl&&style==="cetele"){   /* saat başına bir kutu (en çok 96); geçenler çarpılı */
    const N=Math.max(1,Math.min(96,Math.ceil(tm?tm.hours:48))), gone=Math.min(N,Math.floor(f*N+1e-9)), key=N+"|"+gone+"|"+st.phase;
    if(tl.dataset.k!==key){ tl.dataset.k=key;
      tl.style.setProperty("--cols",Math.ceil(N/(N<=24?1:N<=60?2:3)));
      tl.innerHTML=Array.from({length:N},(_,i)=>`<i class="${i<gone?"x":(i===gone&&st.phase==="main")?"now":""}"></i>`).join(""); }
  }
  const str=st.phase==="done"?"00:00:00":cdStr(st.deltaMs, st.phase==="pre");
  const dg=el.querySelector(".cd-digits");
  if(dg&&dg.dataset.v!==str){
    const prev=dg.dataset.v||"", lenChanged=prev.length!==str.length;
    dg.dataset.v=str;
    const compact=el.classList.contains("is-transparent");
    dg.innerHTML=cdDigitsHTML(str,style,c.T,compact,{prev, hours:tm?tm.hours:48});
    const gh=el.querySelector(".cd-ghost");
    if(gh) gh.innerHTML=[...str].map(ch=>ch===":"?`<span class="cd-sep">:</span>`:`<span class="cd-d">8</span>`).join("");
    if(lenChanged) cdStageFit(el,cd);
  }
  return true;
}
function cdStageFit(el,cd){
  const dg=el&&el.querySelector(".cd-digits"); if(!dg) return;
  if(el.classList.contains("is-transparent")) return;   // plaka sabit ölçülü (CSS clamp)
  const W=el.clientWidth, H=el.clientHeight;
  if(W<80||H<80) return;   // küçültülmüş/gizli pencere: yanlış ölçü kalıcı olmasın
  const gh=el.querySelector(".cd-ghost"), bottom=el.querySelector(".cd-bottom"), body=el.querySelector(".cd-body");
  const wrap=el.querySelector(".cd-digit-wrap");
  dg.style.fontSize="100px"; if(gh) gh.style.fontSize="100px";
  const w=dg.scrollWidth||1, h=dg.offsetHeight||100;
  const cs=getComputedStyle(el);
  const availW=W-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight);
  const fitW=100*availW/w;
  const other=bottom?Math.max(0,bottom.offsetHeight-h):0;
  const availH=(body?body.clientHeight:H*0.6)-other;
  /* Pusula ölçeği: --t-clock = clamp(110px, 15vw, 300px); kenarda nefes payı kalır. Büyütmek için boyut ayarı (%130'a kadar). */
  let px=Math.min(fitW*0.9, 100*availH/h, H*0.46, Math.max(110, Math.min(W*0.15, 300)));
  px=cdScaledPx(Math.max(24,px), fitW, cd);
  dg.style.fontSize=px+"px"; if(gh) gh.style.fontSize=px+"px";
  if(wrap) wrap.style.setProperty("--dpx", px+"px");
  cdPlaceBottom(bottom, el, cd);
}

/* ── OBS / tarayıcı yapıştırıcısı: config yoklama, tema, efekt, tik ── */
/* yedek metinler: eski sunucu / eksik cdtext alanı için (asıl kaynak frontend/i18n.js → state.cdtext) */
const L={
  tr:{pre:"Başlamasına", main:"Kalan süre", over:"Süre doldu", done:"Süre doldu. Teslim zamanı.",
      empty:"Başlangıç zamanı ayarlanmadı. Sayaç bölümünden kurun.",
      unit_d:"gün", unit_h:"saat", unit_m:"dakika", unit_s:"saniye", started:"Başladı", starts:"Başlangıç", deadline:"Teslim", theme_line:"Tema: {t}"},
  en:{pre:"Starts in", main:"Time remaining", over:"Time's up", done:"Time's up. Submit now.",
      empty:"No start time set. Configure it in the Countdown section.",
      unit_d:"days", unit_h:"hours", unit_m:"minutes", unit_s:"seconds", started:"Started", starts:"Starts", deadline:"Deadline", theme_line:"Theme: {t}"}
};
let CFG=null, lastApplied="";
function lang(){ return (CFG&&CFG.jam&&CFG.jam.language)||"tr"; }
function strings(){ return Object.assign({}, L[lang()]||L.en, (CFG&&CFG.cdtext)||{}); }

/* renk yardımcıları — Pusula türetmesi (DESIGN-taslak-pusula 2.1/2.2), düz hex (eski OBS Chromium'unda color-mix yok) */
function normHex(hex){
  let c=String(hex||"").trim().replace("#","");
  if(c.length===3) c=c.split("").map(x=>x+x).join("");
  return /^[0-9a-fA-F]{6}/.test(c) ? "#"+c.slice(0,6).toLowerCase() : null;
}
function relLum(hex){
  const c=normHex(hex)||"#000000";
  const ch=[1,3,5].map(i=>parseInt(c.substr(i,2),16)/255).map(x=>x<=0.03928?x/12.92:Math.pow((x+0.055)/1.055,2.4));
  return 0.2126*ch[0]+0.7152*ch[1]+0.0722*ch[2];
}
function contrastRatio(a,b){ const A=relLum(a),B=relLum(b); return (Math.max(A,B)+0.05)/(Math.min(A,B)+0.05); }
/* sabit parlaklık eşiği YOK: siyah/beyazdan vurguyla kontrastı yüksek olan */
function inkOn(hex){ return contrastRatio(hex,"#141414") >= contrastRatio(hex,"#ffffff") ? "#141414" : "#ffffff"; }
function mixHex(a,b,t){ const A=hexToRgb(a),B=hexToRgb(b),h=v=>Math.round(v).toString(16).padStart(2,"0");
  return "#"+h(A.r+(B.r-A.r)*t)+h(A.g+(B.g-A.g)*t)+h(A.b+(B.b-A.b)*t); }
/* mod: ?mode=light|dark > theme.mode (backend arayüzün GERÇEK modunu gönderir) > eski sunucu için zemin parlaklığı */
function stageMode(theme){
  const q=qs.get("mode"); if(q==="light"||q==="dark") return q;
  const m=theme&&theme.mode; if(m==="light"||m==="dark") return m;
  const bg=normHex(theme&&theme.colors&&theme.colors.bg);
  return bg&&relLum(bg)>0.4?"light":"dark";
}
/* sahne zemini — açık: vurgunun kendisi; koyu: vurgu %30 + karbon */
function stageColors(acc,acc2,mode){
  const accInk=inkOn(acc);
  const bg=mode==="light"?acc:mixHex("#0c0d11",acc,0.30);
  const ink=mode==="light"?accInk:"#ffffff";
  return { "--accent":acc, "--accent-ink":accInk, "--accent-2":acc2,
    "--stage-bg":bg, "--stage-ink":ink, "--stage-soft":mixHex(bg,ink,0.18),
    "--mark-bg":mode==="light"?ink:acc, "--mark-ink":mode==="light"?bg:accInk,
    "--glitch-b":mixHex(bg,ink,0.55),
    /* efekt: açık sahnede vurgu rengi zeminle aynı → efekt mürekkeple çizilir */
    "--fx-accent":mode==="light"?ink:acc, "--fx-accent2":acc2, "--fx-text":ink, "--fx-bg":bg };
}

function ctx(){
  const S=strings(), jam=(CFG&&CFG.jam)||{};
  return {cd:(CFG&&CFG.countdown)||{}, jamName:jam.name||"", jamLogo:jam.logo||null, jamTheme:jam.theme||"", lang:lang(),
          T:k=>S[k]||"", transparent:TRANSPARENT, ids:"", bg:false, fx:false};
}
function computeState(){
  const cd=(CFG&&CFG.countdown)||{};
  const startMs=cdStartMs(cd);
  if(!cd.startAt||isNaN(startMs)) return {phase:"idle",deltaMs:0};
  const endMs=startMs+(parseFloat(cd.durationHours)||48)*3600e3;
  const now=cdNow();
  if(now<startMs) return {phase:"pre", deltaMs:startMs-now};
  if(now<endMs)   return {phase:"main", deltaMs:endMs-now};
  return {phase:"done", deltaMs:0};
}
function render(){
  const st=computeState(), c=ctx();
  document.getElementById("frame").innerHTML=cdStageHTML(c,st);
  cdStageSync(document.getElementById("stage"),c,st);
  refit();
}
function apply(){
  if(!CFG) return;
  const cd=CFG.countdown||{};
  const sig=JSON.stringify([CFG.theme, cd, CFG.jam, CFG.cdtext,
    CFG.effect&&[CFG.effect.name,CFG.effect.intensity,CFG.effect.enabled]]);
  if(sig===lastApplied) return;
  lastApplied=sig;
  const theme=CFG.theme||{}, colors=theme.colors||{};
  const acc=normHex(colors.accent)||"#ff5a1f", acc2=normHex(colors.accent2)||"#1f7a8c";
  const mode=stageMode(theme);
  const root=document.documentElement, rs=root.style;
  root.lang=lang(); root.dataset.mode=mode;
  for(const [k,v] of Object.entries(stageColors(acc,acc2,mode))) rs.setProperty(k,v);
  applyEffect();   // launcher'daki arka plan efekti (renkler set edildikten SONRA)
  const bgEl=document.getElementById("cdBg");
  if(cd.background){ bgEl.style.backgroundImage=`url("${cd.background}")`; bgEl.style.display="block";
    bgEl.style.setProperty("--bg-dim",cdBgDim(cd)/100); bgEl.style.filter="brightness("+(cdBgBright(cd)/100)+")"; }
  else { bgEl.style.backgroundImage=""; bgEl.style.display="none"; }
  render();
}
/* pencere olayları (küçült/geri aç, başka monitöre taşı) her zaman gelmez → gerçek boyutu izle */
let _fitRaf=0;
function refit(){ cancelAnimationFrame(_fitRaf); _fitRaf=requestAnimationFrame(()=>requestAnimationFrame(()=>{
  const el=document.getElementById("stage"); if(el) cdStageFit(el,(CFG&&CFG.countdown)||{}); })); }
window.addEventListener("resize",refit);
window.addEventListener("focus",refit);
document.addEventListener("visibilitychange",()=>{ if(!document.hidden) refit(); });
if(window.ResizeObserver) new ResizeObserver(refit).observe(document.getElementById("frame"));
if(document.fonts&&document.fonts.ready) document.fonts.ready.then(refit);
if(document.fonts&&document.fonts.addEventListener) document.fonts.addEventListener("loadingdone",refit);   // Sora / Alfa Slab ilk kullanımda yüklenir
function tick(){
  if(!CFG) return;
  const st=computeState();
  if(!cdStageSync(document.getElementById("stage"),ctx(),st)) render();   // faz geçişi → tam çizim
}
async function poll(){
  try{
    const t0=Date.now();
    const r=await fetch("/config.json",{cache:"no-store"});
    const j=await r.json(), cd=j&&j.countdown;
    if(cd&&typeof cd.serverNow==="number"){ CLOCK_OFF=cd.serverNow-(t0+Date.now())/2; delete cd.serverNow; }   // imzaya girmesin (her poll'da yeniden çizim)
    CFG=j; apply();
  }catch(e){ /* launcher kapalı olabilir; eldeki config ile saymaya devam */ }
}
/* Ayrı pencere (uygulama ?win=<anahtar> ile açar): F11 / çift tık / düğme → pencere BULUNDUĞU ekranda tam ekran.
   İstek uygulamaya gider (pencereyi o yönetir); anahtar yoksa ya da yanlışsa sunucu reddeder. */
const WIN=qs.get("win");
if(WIN){
  const fb=document.getElementById("fsBtn"); fb.hidden=false;
  const act=a=>fetch("/win/"+a+"?k="+encodeURIComponent(WIN),{method:"POST"}).catch(()=>{});
  let idleT=0;
  const wake=()=>{ document.body.classList.add("fs-show"); document.body.classList.remove("fs-idle"); clearTimeout(idleT);
    idleT=setTimeout(()=>{ document.body.classList.remove("fs-show"); document.body.classList.add("fs-idle"); },2500); };
  document.addEventListener("mousemove",wake);
  fb.addEventListener("click",e=>{ e.stopPropagation(); act("fullscreen"); });
  document.addEventListener("dblclick",()=>act("fullscreen"));
  document.addEventListener("keydown",e=>{
    if(e.key==="F11"){ e.preventDefault(); act("fullscreen"); }
    else if(e.key==="Escape") act("exitfullscreen"); });
}
poll();
setInterval(poll,5000);
setInterval(tick,250);
</script>
</body>
</html>
"""

try:
    from backend.fonts import FONT_FACE_CSS
except ImportError:  # backend/ doğrudan sys.path'teyse
    from fonts import FONT_FACE_CSS
PAGE = PAGE.replace("/*__FONTS__*/", FONT_FACE_CSS)

try:
    from backend.voting_server import page_csp
except ImportError:
    from voting_server import page_csp
PAGE_CSP = page_csp(PAGE, frame_ancestors=None, style_attrs=True)



def _make_handler(get_state, on_action=None):
    class Handler(BaseHTTPRequestHandler):
        server_version = "JamDeck"   # sürüm sızdırma yok ("BaseHTTP/0.6 Python/3.x.y")
        sys_version = ""

        def log_message(self, *a):
            pass

        def _send(self, body, ctype):
            # CORS YOK: sayfa /config.json'u aynı kökenden okur; "*" herhangi bir sitenin
            # (organizatörün gezdiği) yerel sayaç yapılandırmasını okumasına izin veriyordu.
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if ctype.startswith("text/html"):
                # Betik yalnız özetli satır içi blok; stiller style="…" özniteliği kullanır
                # (arka plan görseli) → stil özeti yok. frame-ancestors YOK: OBS tarayıcı
                # kaynağı sayfayı doğrudan açar, ama yayın araçlarının (vMix/Streamlabs
                # katmanı) çerçeveyle gömmesi de bozulmasın; sayfada tıklanacak eylem yok.
                self.send_header("Content-Security-Policy", PAGE_CSP)
            self.end_headers()
            return body

        def do_GET(self):
            try:
                path = self.path.split("?", 1)[0]
                if path == "/config.json":
                    body = json.dumps(get_state()).encode("utf-8")
                    self.wfile.write(self._send(body, "application/json; charset=utf-8"))
                elif path.startswith("/fonts/"):
                    try:
                        from backend.fonts import send_font
                    except ImportError:
                        from fonts import send_font
                    send_font(self, path)
                elif path in ("/", "/index.html"):
                    self.wfile.write(self._send(PAGE.encode("utf-8"), "text/html; charset=utf-8"))
                else:
                    self.send_error(404)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            """Ayrı sayaç penceresinin eylemleri (/win/fullscreen …). Yalnız uygulamanın pencereye
            verdiği anahtarla; on_action anahtarı doğrular ve pencereyi yönetir."""
            try:
                path, _, query = self.path.partition("?")
                key = ""
                for part in query.split("&"):
                    if part.startswith("k="):
                        key = part[2:]
                ok = False
                if on_action and path.startswith("/win/") and key:
                    try:
                        ok = bool(on_action(path[5:], key))
                    except Exception:
                        ok = False
                self.send_response(204 if ok else 403)
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_HEAD(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html", "/config.json"):
                self._send(b"", "text/html; charset=utf-8")
            else:
                self.send_error(404)

    return Handler


def start_countdown_server(get_state, port=DEFAULT_PORT, lan=False, on_action=None):
    """Serve the countdown page on <port> (free port if busy).

    Varsayılan YALNIZ bu bilgisayar (127.0.0.1): aynı PC'deki tarayıcı/OBS için
    yeterli ve Windows güvenlik duvarı uyarısı ÇIKMAZ (0.0.0.0 uyarıyı tetikler;
    oylamada aynı sebeple kaldırılmıştı). lan=True → ağdaki diğer cihazlar
    (ayrı yayın PC'si) da açabilir; ilk seferde güvenlik duvarı izni sorulabilir.

    `get_state` is called per /config.json request and must return the
    JSON-serializable dict {countdown, jam, theme}. Returns (httpd, port);
    stop with httpd.shutdown().
    """
    host = "0.0.0.0" if lan else "127.0.0.1"
    try:
        httpd = _ThreadingHTTPServer((host, port), _make_handler(get_state, on_action))
    except OSError:
        httpd = _ThreadingHTTPServer((host, 0), _make_handler(get_state, on_action))
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port
