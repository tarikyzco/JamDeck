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
<link rel="icon" type="image/png" href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAKHElEQVR4nI1XC3BVxRn+ds859517ScglgQAhBAgRKhZ5jEqVFrUdRXn5rC201ke1ndFSKVQZqW2tM4DVqtVS2mrH+hoZ62tQCWp9xExEYHgooETeArlJ7jv33HPO7t/ZvfdiYJiWndnJuSe7+///9//ft/9hOLPBGWOSiKIApgOQlfcAtpqm2UNEYIydtEm9E0KY5fWVPScNdgbGWfnwwbNnz/7rtKlT57mepw83TRPt7e2vtLW1tQEwAIiK7fLZXYZhvCmlVOtZ+f1Jw/x/katNY8eObQiFQm0zZswYv3TpUjnQ8R07dszZvHnzHM45lCFJEsITMAwDu3bt6lm9evWzAJ4H0HGKk2c0uDoIwLh58+aR67peoVCQjuNQZRKRICL3dDOVStErr7xMixYt/AzARCJSAfFTIzyTIX2WzzVN01CwD5xCCO66rnnqdBzXjMWq6Mor5zgB3+BWAA2WZZ2Enhqnc0AtYCtWrODARdzzPLWGEbT3ZXcIEEJVGRT0pzpVmYBkPd2uefSrpD7XdV0FZ2WedjDGTvbJMPTvEXPnzvUU3m6xqNigh3qQQpB0PZKOS1LKE9NxXFL/evbZ50Q4XLWradj4cQY3oSZj2r5xahFyzgwpSYSi0eicaKj+55m0LQpODzf9XrC+ro7riH0+5n56GM72vQheNh08FjyBIwmpCKvpaNsenIIphXCNfD7bts/b3QCJUWU6Fhgz2onECSQMzvXzsJYxUzZfddmywoO/7qDZk58nA6Pp/AumULFYJOkJKrbvouR1t1Li7G9ScvGDJLIFyj69gTJrXi+homGRlM8XaduWBC1ZsoQYYzSq+iq65rsr6UfzHqLm+HUOgBtVshUCjDEmpBRjLpl59br5Fz4xad0bD+BXK78lTMMHwQoI+Ecxn8+n48yv6wB3d6B24UjkHtuAlB0Af2MjRDqLLBEit1yuqRgK+bBp0yasWrVKGaCC20Pp7FewXR9dceE9ZsfWsWs37X8gylesIEbkG/PtC657ZtY5Kyc99MQS7+1ND5IQnuEK2wCRkUwmuRIeNRzTB7EnDHwURqi6FuZLGxCtDaKmsQaJR9aDJIHxUqEbhsq3fmbHc//hb330MH/1nZXGoGEJOap2FpdS3sJ//ztFjeK0i86bP+39j//pfZ540uTcYJxxkATi8TiWL18OBgaSEoGLWlFwm+BsLWojVcOqwInj2FEg5yqDJb1TDpMU+m+psEtOzZz2E0odGs437rgrB8g7eVkbiwe6EvKyixeyUKCqRAfOQCQRCAQwf/58vV85ELt8MkL334hUtA7SlWCckEoDB495qL76PJXQslGGUCisjUspEArEMGXiXEyM/xJbt3QxR+ZdAJ28jCz77OMMb6htwojh4/QGRRW1ubm5CbZtVzgJ6bioXjAd6dHNSHxhI5sLYt8XRYxYcS1G3H+9jl5pw5ZPDuHRP/9BB1FfNxKLF67HFdP+gu0796AgE7C4X0ESOUF6goe+4x6W3f4CGke0wPMcBAImHnv0Sfj9Aa3zWqFMA+QJxG+7GKnGkdi7O426Py7CsN9co2lIkHAcoKcnhfaON1EfH4uFl7wIp68RH7d3acQ417WvJc2sXFCcM7S/kcHMBcNwzx0v4OHVj+Fw8j0c2JfChImA5xEMxXFVYBwYdMnZsF5aDOdIH6ovPadsXGWAY8+naex8J4TFNz+FvgN1OLw7ikTPF3DYEQABMHxdE/yEBHIG0zSwYd0hWHYLfrt0LeKDh8KRWRQdCcsywI2yjDMG6QqEJozUxqUntACp9yr3Cq192yy0xBch0z0YPcmjSHrt+OTIMnjS0Q5QOXBTSk/pgJJADY+q/M6NR9E8IYwFs+/A1vXV+PydrxAOM8y4PIpJF1RBreXW13LOVVpAqmtBKmWj6LiIxDjyxW5kc70I+ePYe+RpFL1eGMwPh5QOlarP5NxUD2mCgBQEw2LIZyQ629Jobp2F+tbSFS48wvp/5bDu8V4N36A6jrOmBLUD2zvyyPR6MEwGISXsAuBm/YhNssCZCSEd1AQnY2ztzTB4AEx6Ci2/LqnBwYahKbv3FsuoUlFw4TBYloWqmMChfd3I9wegRNBzJYaNDmJ0a5X2vee4jX+vSenncecaaDqHw3UAf8BC5+sO4FEpzaSc6sf4IbfCMiLIFntwLLsBOfvL/ZFIvWv29B8c2jx4wbyW2h8gWdjJNifuxiA2HZMblsC08kh2O1rdlKF0r4e92/Pamdp6P6bOHKKN7N6awo4PbJiWKikB1wZi1SWQlQZx7oOURRzLvIuQ9Q0qeIeYK9M/9XK5hOKDZxkRJ9ff6/u0eBcW33st7vjZUoR8Q9FatwgwU2Dl61txulgo9ZZHD/bjUFde596yOAzTgFdUAlTOri7IkiI6XhqSXGw5eh/OHboGBgup7KuGApoPUkpDed91cCeWL/sdVD0cyrSBlPwObCNLha6jMi2GYJgjEvGrqxSe6+l8M8418qqeCtlSn/jB/puQ6u9Cy5Afwm9VQZKn4taUMktULEknCYZMNj3AohL1SmtaoWspwtJUbbeDvdm/42D6LTQE5mNC3U2AlUdjaw1efO1vONDTiZroaIRD1Rjun4W8kz6pQ+eqOVDqFbSGYGbzGvjNajTXXIvzG1fCk1kd0dfRay0sOUsCYX8cHZ8/gqlX9mHx3Tdg0+H7cDjzNgJWFEMb/Uilu2F7CUxveBRVviY4oq+E4AANMn1G9ei0fQBpez81xr7DBk94GxYPw2eE4JE9QLXKl0b5slGvpAQiUR+e+seTCAdqdeoOp9/HmCFXaIh8lg8GD0J4SpxUQgFPuGDMUkcV7oXHeSDQ+Goiv8nY1f00evuTyNk2MnYKRWHD4gFiTH1RVL4qFBtKkluiVxHRUCPyaeDo8QMavSr/CEjp6h0l9qiLTYXLUHDzyNj7UHSPw7Kqx90HLk3G/LeFg2NWHcm+G0vkt4FUgTCCZQQwpvoGFg22aENK5WLBOPkMf0lGuYmiSLNxtd9H0UthT+IZTKy7HeNqr0dRJEFy0ImUKZUueDm4gqGn/z2WLG4TkWDLWvhlv5nOda6tiVz4YV/ufaVM5WzrIBvThS9fClr1CmySJHhT9Vw2PPY9XRuSCEGrCmbAT+PjC9FSu1DvFJSDwTgsbrKy2MF2Jbpz23Ak87LnyBQiwfEmY4ZF5D3OgKsN4EX9uVThu7ZfKrSWcrGosh0Z8jW8FraauJQuESQLWNVma+0vmMH9uodQLXfEV4NYOA570AbZ1rGG8vYx1EUuRnf/Rk4GZ5YRA4fZ5aJ/iZTBjspXyuk+UBTOOveVG5BIjCz/0gIG4MdR/1l3clhKVErNPvcjaMVwOPPhoIC/VhexoCL8VhwGjz5HVBQe9d2Vz+87XoH7f42BjilYqMSKEiOax1zq37v3zZrTbYyGx883eF2cmCsN5udC9idT2c4/DViibf8Xe+wmjZhMfuAAAAAASUVORK5CYII=">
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
/* efekt yalnız sahne süsü: metnin arkasında (uygulamadaki sayaç sahnesiyle aynı .7) */
#fx{position:fixed; inset:0; width:100%; height:100%; z-index:0; pointer-events:none; opacity:.7}
body.transparent #cdBg{display:none !important}
/* ayrı pencere (?win=…): fare oynayınca çıkan tam ekran düğmesi; fare durunca düğme ve imleç gizlenir */
#fsBtn{position:fixed; right:18px; top:18px; z-index:5; width:48px; height:48px; display:grid; place-items:center; padding:0;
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
.cd-fx{width:100%; height:100%; display:block; opacity:.7}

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
   ARKA PLAN EFEKTİ — uygulamanın motoru (FX-ENGINE bloğu frontend/index.html ile birebir)
   Renkler sahne değişkenlerinden (--fx-*) okunur; apply() renkleri değiştirince refreshColors().
   Bilinmeyen efekt adı "none"a düşer (sayfa bozulmaz).
   ============================================================ */
function themeColors(){
  const cs=getComputedStyle(document.documentElement);
  const g=v=>cs.getPropertyValue(v).trim()||"#ffffff";
  const acc=g("--fx-accent"), bg=g("--fx-bg");
  return { accent:acc, accent2:(g("--fx-accent2")||acc), text:g("--fx-text"), bg, bg2:bg, surface:bg };
}
/* FX-ENGINE:BEGIN — sahne efekt motoru (22 efekt).
   Bu blok backend/countdown_page.py içinde BİREBİR aynıdır (tests/fx_engine_test.mjs karşılaştırır):
   birini değiştiren ikisini birlikte günceller. Bloğun dışında her sayfa yalnız themeColors() verir.
   Efekt: { init(ctx,w,h,o), frame(ctx,w,h,t,o) } — o: {count, speed, k: bu karenin (hızla ölçeklenmiş)
   saniyesi, time: toplam saniye, s: boyut ölçeği (1080 px = 1), af: alan çarpanı, dpr, c: renkler}.
   Hareket kare hızından bağımsızdır (delta zaman). Parçacık başına shadowBlur / kare başına gradyan yok:
   yumuşak kenarlar önceden çizilmiş sprite'lardan (fxSprite) gelir. */
const _RGB_CACHE=new Map();   /* efektler her karede yüzlerce kez çağırır: ayrıştırmayı önbellekle */
function hexToRgb(hex){
  const key=hex||"#000"; const hit=_RGB_CACHE.get(key); if(hit) return hit;
  let s=String(key).trim().replace("#","");
  if(s.length===3) s=s.split("").map(c=>c+c).join("");
  const n=parseInt(s.slice(0,6),16), r=isNaN(n)?{r:0,g:0,b:0}:{r:(n>>16)&255,g:(n>>8)&255,b:n&255};
  if(_RGB_CACHE.size>512) _RGB_CACHE.clear(); _RGB_CACHE.set(key,r); return r;
}
function rgba(hex,a){ const c=hexToRgb(hex); return `rgba(${c.r},${c.g},${c.b},${a})`; }
function lerpColor(h1,h2,t){ const a=hexToRgb(h1),b=hexToRgb(h2);
  return `rgb(${Math.round(a.r+(b.r-a.r)*t)},${Math.round(a.g+(b.g-a.g)*t)},${Math.round(a.b+(b.b-a.b)*t)})`; }
const rnd=(a,b)=>a+Math.random()*(b-a);
function fxMix(a,b,t){ const A=hexToRgb(a),B=hexToRgb(b),h=v=>Math.round(v).toString(16).padStart(2,"0");
  return "#"+h(A.r+(B.r-A.r)*t)+h(A.g+(B.g-A.g)*t)+h(A.b+(B.b-A.b)*t); }
function fxLum(hex){ const c=hexToRgb(hex); return (.2126*c.r+.7152*c.g+.0722*c.b)/255; }
const fxN=(o,m)=>Math.max(1,Math.round(o.count*m*o.af));
/* önceden çizilmiş sprite'lar (renk + tür anahtarlı; tema değişince yeni anahtar → yeni sprite) */
const _FX_SPR=new Map();
function fxCanvas(w,h){ const c=document.createElement("canvas"); c.width=Math.max(1,Math.ceil(w)); c.height=Math.max(1,Math.ceil(h)); return c; }
function fxSprite(key,w,h,draw){
  let s=_FX_SPR.get(key);
  if(!s){ s=fxCanvas(w,h); draw(s.getContext("2d"),s.width,s.height); if(_FX_SPR.size>300) _FX_SPR.clear(); _FX_SPR.set(key,s); }
  return s;
}
/* disk: soft 0 = net kenar (kenarı yumuşatılmış), 1 = tamamen yumuşak ışık lekesi */
function fxDot(col,soft){ return fxSprite("dot|"+col+"|"+soft,64,64,x=>{
  const g=x.createRadialGradient(32,32,0,32,32,32), core=(1-soft)*.86;
  g.addColorStop(0,rgba(col,1)); if(core>0) g.addColorStop(core,rgba(col,1));
  g.addColorStop(core+(1-core)*.45,rgba(col,soft>.5?.3:.62)); g.addColorStop(1,rgba(col,0));
  x.fillStyle=g; x.fillRect(0,0,64,64); }); }
/* zemin açık mı (efekt rengi seçerken: açık zeminde beyaz ışık görünmez) */
const fxLight=c=>fxLum(c.bg)>.78;
/* ikinci vurgu zeminle yeterince ayrışmıyorsa mürekkep */
const fxAlt=c=>Math.abs(fxLum(c.accent2)-fxLum(c.bg))<.2?c.text:c.accent2;
/* koyu sahnede vurgu, zeminle aynı tondan türediği için az ayrışır → biraz açılmış vurgu; açık sahnede mürekkep olduğu gibi */
const fxInk=c=>fxLum(c.accent)<fxLum(c.bg);
const fxHi=c=>fxInk(c)?c.accent:fxMix(c.accent,c.text,.35);

/* 8-bit karakterler (bizim çizimimiz): her biri 1-2 kare */
const FX_PIX={
  blob:[["...XXXX...",".XXXXXXXX.","XX..XX..XX","XXXXXXXXXX","XXX....XXX",".XXXXXXXX.","X.X....X.X","X........X"],
        ["...XXXX...",".XXXXXXXX.","XX..XX..XX","XXXXXXXXXX","XXX....XXX",".XXXXXXXX.",".X.X..X.X.",".X......X."]],
  ghost:[["..XXXX..",".XXXXXX.","X..XX..X","X..XX..X","XXXXXXXX","XXXXXXXX","XXXXXXXX","X.XX.XX."],
         ["..XXXX..",".XXXXXX.","X..XX..X","X..XX..X","XXXXXXXX","XXXXXXXX","XXXXXXXX",".XX.XX.X"]],
  heart:[[".XX.XX.","XXXXXXX","XXXXXXX",".XXXXX.","..XXX..","...X..."]],
  star:[["...X...","..XXX..","XXXXXXX",".XXXXX.","..XXX..",".XX.XX.",".X...X."]],
  coin:[[".XXXX.","XX..XX","X.XX.X","X.XX.X","X.XX.X","X.XX.X","XX..XX",".XXXX."],
        ["..XX..",".XXXX.",".X.XX.",".X.XX.",".X.XX.",".X.XX.",".XXXX.","..XX.."]],
  pad:[[".XXXXXXXXX.","XX.XXXXX.XX","X...XXX.X.X","XX.XXXXX.XX","XXXXXXXXXXX","XXX.....XXX","XX.......XX"]],
  sword:[["......XX",".....XXX","....XXX.","X..XXX..",".XXXX...","..XX....",".X.X....","X......."]],
  potion:[["..XXX..","...X...","..XXX..",".XXXXX.","XX.XXXX","XXXXX.X",".XXXXX."]]
};
function fxPixSprite(name,f,col){ const art=FX_PIX[name][f];
  return fxSprite("px|"+name+"|"+f+"|"+col,art[0].length,art.length,x=>{ x.fillStyle=col;
    for(let j=0;j<art.length;j++) for(let i=0;i<art[j].length;i++) if(art[j][i]==="X") x.fillRect(i,j,1,1); }); }
const FX_TETRO=[[[0,0],[1,0],[2,0],[3,0]],[[0,0],[1,0],[0,1],[1,1]],[[0,0],[1,0],[2,0],[1,1]],[[0,0],[1,0],[1,1],[2,1]],
  [[1,0],[2,0],[0,1],[1,1]],[[0,0],[0,1],[1,1],[2,1]],[[2,0],[0,1],[1,1],[2,1]]];

const Effects={
  none:{ init(){}, frame(ctx,w,h){ ctx.clearRect(0,0,w,h); } },

  /* KAR — 3 derinlik: uzak taneler küçük/yumuşak/yavaş, yakınlar iri/net/hızlı; ortak rüzgâr esintisi */
  snow:{
    init(ctx,w,h,o){ const n=fxN(o,1.5); this.p=[];
      for(let i=0;i<n;i++){ const z=Math.random();
        this.p.push({x:Math.random()*w,y:Math.random()*h,z,r:(.9+z*z*5.2)*o.s,v:(22+z*80)*o.s,f:rnd(.5,1.6),ph:rnd(0,6.28),a:.3+.65*z}); }
      this.p.sort((a,b)=>a.z-b.z); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const k=o.k, T=o.time, s=o.s, soft=fxDot(o.c.text,.85), firm=fxDot(o.c.text,.2);
      const gust=(Math.sin(T*.11)*.7+Math.sin(T*.31+2)*.3)*28*s;
      for(const f of this.p){
        f.y+=f.v*k; f.x+=(Math.cos(T*f.f+f.ph)*18*f.z*s+gust*(.35+f.z))*k;
        if(f.y>h+f.r*3){ f.y=-f.r*3-Math.random()*20*s; f.x=Math.random()*w; }
        if(f.x>w+14) f.x-=w+28; else if(f.x<-14) f.x+=w+28;
        const far=f.z<.45, r=f.r*(far?2.3:1.45); ctx.globalAlpha=f.a; ctx.drawImage(far?soft:firm,f.x-r,f.y-r,r+r,r+r); }
      ctx.globalAlpha=1; } },

  /* YAĞMUR — 3 katman (katman başına tek yol), eğim yavaşça değişir, ön katman yere sıçrar */
  rain:{
    init(ctx,w,h,o){ const n=fxN(o,2); this.p=[]; this.sp=[]; for(let i=0;i<n;i++) this.p.push(this.drop(w,h,o,true)); },
    drop(w,h,o,init){ const z=Math.random(), L=z<.42?0:z<.8?1:2;
      return {x:rnd(-.15,1.05)*w,y:init?Math.random()*h:-rnd(10,h*.4),L,v:(620+z*980)*o.s,len:(12+z*z*46)*o.s,floor:L===2?h*rnd(.84,1.02):h+90}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const k=o.k, s=o.s, sl=.2+Math.sin(o.time*.17)*.05, LW=[1,1.6,2.4], LA=[.24,.4,.62];
      ctx.lineCap="round"; ctx.strokeStyle=fxHi(o.c);
      for(let L=0;L<3;L++){ ctx.beginPath();
        for(let i=0;i<this.p.length;i++){ const d=this.p[i]; if(d.L!==L) continue;
          d.y+=d.v*k; d.x+=d.v*sl*k;
          if(d.y>d.floor){ if(L===2&&this.sp.length<90) this.sp.push({x:d.x,y:d.floor,t:0,r:rnd(6,12)*s}); this.p[i]=this.drop(w,h,o,false); continue; }
          ctx.moveTo(d.x,d.y); ctx.lineTo(d.x-d.len*sl,d.y-d.len); }
        ctx.globalAlpha=LA[L]; ctx.lineWidth=Math.max(.6,LW[L]*s); ctx.stroke(); }
      ctx.lineWidth=Math.max(.6,1.3*s);
      for(let i=this.sp.length-1;i>=0;i--){ const q=this.sp[i]; q.t+=k*2.6; if(q.t>=1){ this.sp.splice(i,1); continue; }
        const r=q.r*(.3+q.t); ctx.globalAlpha=(1-q.t)*.5; ctx.beginPath(); ctx.ellipse(q.x,q.y,r,r*.28,0,Math.PI,2*Math.PI); ctx.stroke(); }
      ctx.globalAlpha=1; } },

  /* YILDIZ ALANI — perspektifli warp; iz uzunluğu/kalınlığı/parlaklık derinliğe bağlı, 8 kovada toplu çizim */
  starfield:{
    init(ctx,w,h,o){ const n=fxN(o,1.7); this.s=[]; for(let i=0;i<n;i++) this.s.push(this.star(rnd(.02,1)));
      this.B=Array.from({length:8},()=>[]); },
    star(z){ return {x:rnd(-1,1),y:rnd(-1,1),z,t:Math.random()<.3}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const cx=w/2, cy=h/2, F=Math.max(w,h)*.55, v=.16*o.k, tr=.018+.03*Math.min(2,o.speed), s=Math.max(o.s,.45), B=this.B;
      for(const b of B) b.length=0;
      for(const st of this.s){
        st.z-=v; if(st.z<.012){ Object.assign(st,this.star(1)); continue; }
        const X=cx+st.x/st.z*F, Y=cy+st.y/st.z*F;
        if(X<-30||X>w+30||Y<-30||Y>h+30){ Object.assign(st,this.star(1)); continue; }
        const pz=st.z+tr, b=Math.min(1,(1-st.z)*1.2), bk=Math.min(3,(b*4)|0);
        B[bk+(st.t?4:0)].push(cx+st.x/pz*F,cy+st.y/pz*F,X,Y); }
      const LW=[.8,1.2,1.9,2.9], LA=[.34,.55,.8,1], head=fxDot(o.c.text,.3), hi=fxHi(o.c);
      ctx.lineCap="round";
      for(let i=0;i<8;i++){ const a=B[i]; if(!a.length) continue; const bk=i&3;
        ctx.strokeStyle=i<4?hi:o.c.text; ctx.globalAlpha=LA[bk]; ctx.lineWidth=LW[bk]*s; ctx.beginPath();
        for(let j=0;j<a.length;j+=4){ ctx.moveTo(a[j],a[j+1]); ctx.lineTo(a[j+2],a[j+3]); } ctx.stroke();
        if(bk>=1){ const r=[0,1.3,1.9,2.8][bk]*s; for(let j=0;j<a.length;j+=4) ctx.drawImage(head,a[j+2]-r,a[j+3]-r,r+r,r+r); } }
      ctx.globalAlpha=1; } },

  /* PARÇACIK AĞI — derinlikli düğümler, bağlar 5 saydamlık kovasında toplu çizilir */
  plexus:{
    init(ctx,w,h,o){ const n=Math.min(fxN(o,.85),190); this.p=[];
      for(let i=0;i<n;i++){ const z=Math.random(), a=rnd(0,6.283), sp=(6+z*20)*o.s;
        this.p.push({x:Math.random()*w,y:Math.random()*h,z,vx:Math.cos(a)*sp,vy:Math.sin(a)*sp,r:(1.1+z*2.8)*o.s}); }
      this.B=Array.from({length:5},()=>[]); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const k=o.k, P=this.p, n=P.length, D=Math.max(34,165*o.s), D2=D*D, B=this.B;
      for(const p of P){ p.x+=p.vx*k; p.y+=p.vy*k;
        if(p.x<-20)p.x=w+20; else if(p.x>w+20)p.x=-20; if(p.y<-20)p.y=h+20; else if(p.y>h+20)p.y=-20; }
      for(const b of B) b.length=0;
      for(let i=0;i<n;i++){ const a=P[i];
        for(let j=i+1;j<n;j++){ const b=P[j], dx=a.x-b.x, dy=a.y-b.y, dd=dx*dx+dy*dy; if(dd>=D2) continue;
          const al=(1-Math.sqrt(dd)/D)*(.35+.65*Math.min(a.z,b.z)); B[Math.min(4,(al*5)|0)].push(a.x,a.y,b.x,b.y); } }
      ctx.strokeStyle=fxHi(o.c); ctx.lineWidth=Math.max(.7,1.15*o.s);
      const LA=[.1,.2,.3,.42,.56];
      for(let i=0;i<5;i++){ const a=B[i]; if(!a.length) continue; ctx.globalAlpha=LA[i]; ctx.beginPath();
        for(let j=0;j<a.length;j+=4){ ctx.moveTo(a[j],a[j+1]); ctx.lineTo(a[j+2],a[j+3]); } ctx.stroke(); }
      const dot=fxDot(fxHi(o.c),.15);
      for(const p of P){ const r=p.r*1.5; ctx.globalAlpha=.45+.55*p.z; ctx.drawImage(dot,p.x-r,p.y-r,r+r,r+r); }
      ctx.globalAlpha=1; } },

  /* BOKEH — odak dışı ışık diskleri (parlak kenarlı sprite), uzak küçük/net, yakın iri/silik */
  orbs:{
    spr(col){ return fxSprite("bokeh|"+col,128,128,x=>{ const g=x.createRadialGradient(64,64,0,64,64,64);
      g.addColorStop(0,rgba(col,.46)); g.addColorStop(.7,rgba(col,.6)); g.addColorStop(.86,rgba(col,.92)); g.addColorStop(.93,rgba(col,.45)); g.addColorStop(1,rgba(col,0));
      x.fillStyle=g; x.fillRect(0,0,128,128); }); },
    init(ctx,w,h,o){ const n=Math.max(8,fxN(o,.13)); this.o=[];
      for(let i=0;i<n;i++){ const z=Math.random();
        this.o.push({x:Math.random()*w,y:Math.random()*h,z,r:(24+z*z*150)*o.s,vx:rnd(-1,1)*(5+z*16)*o.s,vy:rnd(-1,1)*(4+z*12)*o.s,
          ci:Math.random()<.18?2:Math.random()<.55?0:1,ph:rnd(0,6.28),a:.2-.08*z}); }
      this.o.sort((a,b)=>a.z-b.z); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, S=[this.spr(c.accent),this.spr(fxAlt(c)),this.spr(c.text)], k=o.k, T=o.time;
      for(const b of this.o){ b.x+=b.vx*k; b.y+=b.vy*k; const m=b.r;
        if(b.x<-m)b.x=w+m; else if(b.x>w+m)b.x=-m; if(b.y<-m)b.y=h+m; else if(b.y>h+m)b.y=-m;
        ctx.globalAlpha=b.a*(.72+.28*Math.sin(T*.5+b.ph)); ctx.drawImage(S[b.ci],b.x-m,b.y-m,m+m,m+m); }
      ctx.globalAlpha=1; } },

  /* MATRIX — iki derinlikte glif sütunları; glifler önceden çizilmiş atlastan, iz saydamlığı 6 bantta */
  matrix:{
    G:"ｦｱｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾅﾆﾇﾈﾊﾋﾌﾍﾎﾏﾐ0123456789<>[]{}#$%&*+=",
    atlas(fs,col){ const G=this.G; return fxSprite("mx|"+fs+"|"+col,G.length*fs,Math.ceil(fs*1.25),x=>{
      x.font=fs+"px 'Cascadia Mono',Consolas,'MS Gothic',monospace"; x.textBaseline="top"; x.textAlign="center"; x.fillStyle=col;
      for(let i=0;i<G.length;i++) x.fillText(G[i],i*fs+fs/2,fs*.1); }); },
    init(ctx,w,h,o){ const act=Math.min(1,Math.max(.3,o.count/240)); this.fs=[Math.max(7,Math.round(14*o.s)),Math.max(9,Math.round(22*o.s))]; this.cols=[];
      for(let L=0;L<2;L++){ const fs=this.fs[L], n=Math.floor(w/fs)+1, rows=Math.ceil(h/fs)+1;
        for(let i=0;i<n;i++){ if(Math.random()>act*(L?.62:.5)) continue;
          this.cols.push(this.col({x:i*fs,L,rows,g:Uint8Array.from({length:rows},()=>(Math.random()*this.G.length)|0)},true)); } } },
    col(c,init){ c.len=7+((Math.random()*18)|0); c.v=(c.L?10:6.5)*rnd(.7,1.4); c.y=init?rnd(-c.len,c.rows+c.len):-rnd(0,c.rows*.6); return c; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, NG=this.G.length;
      for(const col of this.cols){ col.y+=col.v*k; if(col.y-col.len>col.rows) this.col(col,false);
        if(Math.random()<.3) col.g[(Math.random()*col.rows)|0]=(Math.random()*NG)|0; }
      for(let L=0;L<2;L++){ const fs=this.fs[L], ah=Math.ceil(fs*1.25), tail=this.atlas(fs,fxHi(c)), head=this.atlas(fs,c.text), A=L?.95:.55;
        for(let band=0;band<6;band++){ ctx.globalAlpha=A*Math.pow(1-band/6,1.5);
          for(const col of this.cols){ if(col.L!==L) continue;
            const hy=Math.floor(col.y), j0=Math.floor(band*col.len/6), j1=Math.floor((band+1)*col.len/6);
            for(let j=j0;j<j1;j++){ const r=hy-j; if(r<0||r>=col.rows) continue;
              ctx.drawImage(j===0?head:tail,col.g[r]*fs,0,fs,ah,col.x,r*fs,fs,ah); } } } }
      ctx.globalAlpha=1; } },

  /* KUTUP IŞIĞI — dikey ışın dilimlerinden perdeler (alt kenarı parlak şerit sprite'ı) */
  aurora:{
    strip(col){ return fxSprite("aur|"+col,4,256,x=>{ const g=x.createLinearGradient(0,0,0,256);
      g.addColorStop(0,rgba(col,0)); g.addColorStop(.55,rgba(col,.26)); g.addColorStop(.88,rgba(col,1)); g.addColorStop(1,rgba(col,0));
      x.fillStyle=g; x.fillRect(0,0,4,256); }); },
    init(ctx,w,h,o){ this.R=[0,1,2].map(i=>({ci:i===1?1:0,y:.3+i*.12+rnd(-.03,.03),amp:rnd(.05,.1),f:rnd(1.1,2.1),sp:rnd(.05,.1)*(i%2?-1:1),
      ph:rnd(0,6.28),len:rnd(.3,.44),a:[.62,.5,.36][i]})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, T=o.time, ka=fxInk(c)?.6:1, S=[this.strip(fxHi(c)),this.strip(fxInk(c)?"#ffffff":fxAlt(c))], N=Math.max(24,Math.min(220,Math.round(w/9))), sw=w/N;
      for(const R of this.R){ const sp=S[R.ci];
        for(let i=0;i<=N;i++){ const u=i/N, x=i*sw;
          const y=h*(R.y+R.amp*Math.sin(u*R.f*6.283+T*R.sp*6.283+R.ph)+.025*Math.sin(u*17+T*.8+R.ph));
          const H=h*R.len*(.62+.38*Math.sin(u*9.3-T*.33+R.ph)), q=.5+.5*Math.sin(u*23+T*.55+R.ph*2);
          ctx.globalAlpha=R.a*ka*(.3+.7*q*q); ctx.drawImage(sp,x,y-H,sw+1,H*1.08); } }
      ctx.globalAlpha=1; } },

  /* KONFETİ — iki yüzlü kâğıtlar 3B takla atar (ön/arka yüz rengi), derinliğe göre boy/hız */
  confetti:{
    init(ctx,w,h,o){ const n=fxN(o,1.1); this.p=[]; for(let i=0;i<n;i++) this.p.push(this.spawn(w,h,o,true)); this.p.sort((a,b)=>a.z-b.z); },
    spawn(w,h,o,init){ const z=Math.random(), sz=(7+z*z*17)*Math.max(o.s,.25);
      return {x:Math.random()*w,y:init?rnd(-.1,1)*h:-rnd(10,60)*o.s,z,w:sz,h:sz*(Math.random()<.6?rnd(.36,.55):1),v:(50+z*120)*o.s,
        rot:rnd(0,6.28),vr:rnd(-2.4,2.4),fl:rnd(0,6.28),vf:rnd(3,9),sw:rnd(.8,2),ph:rnd(0,6.28),ci:(Math.random()*3)|0}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, d=o.dpr, F=[c.accent,fxAlt(c),c.text], key=F.join()+c.bg;
      if(this._bk!==key){ this._bk=key; this._b=F.map(x=>fxMix(x,c.bg,.38)); }
      const Bk=this._b;
      for(let i=0;i<this.p.length;i++){ let q=this.p[i];
        q.y+=q.v*k; q.x+=Math.sin(T*q.sw+q.ph)*40*o.s*(.4+q.z)*k; q.rot+=q.vr*k; q.fl+=q.vf*k;
        if(q.y>h+24){ q=this.p[i]=this.spawn(w,h,o,false); }
        const cr=Math.cos(q.rot), sr=Math.sin(q.rot), fy=Math.cos(q.fl);
        ctx.setTransform(d*cr,d*sr,-d*sr*fy,d*cr*fy,d*q.x,d*q.y);
        ctx.globalAlpha=.6+.4*q.z; ctx.fillStyle=fy>=0?F[q.ci]:Bk[q.ci]; ctx.fillRect(-q.w/2,-q.h/2,q.w,q.h); }
      ctx.setTransform(d,0,0,d,0,0); ctx.globalAlpha=1; } },

  /* ATEŞ BÖCEKLERİ — yumuşak hale + net çekirdek; dolanma ve ara ara yanıp sönme */
  fireflies:{
    init(ctx,w,h,o){ const n=fxN(o,.55); this.p=[];
      for(let i=0;i<n;i++){ const z=Math.random();
        this.p.push({x:Math.random()*w,y:Math.random()*h,z,a:rnd(0,6.28),sp:(10+z*26)*o.s,f:rnd(.3,.9),ph:rnd(0,6.28),per:rnd(2.2,5.5),off:Math.random(),r:(1.1+z*2.3)*Math.max(o.s,.25)}); } },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, glow=fxDot(c.accent,1), core=fxDot(c.text,.15);
      for(const f of this.p){ f.a+=Math.sin(T*f.f+f.ph)*1.4*k; f.x+=Math.cos(f.a)*f.sp*k; f.y+=(Math.sin(f.a)*f.sp-8*o.s)*k;
        if(f.y<-20){f.y=h+20;f.x=Math.random()*w} else if(f.y>h+20) f.y=-20; if(f.x<-20)f.x=w+20; else if(f.x>w+20)f.x=-20;
        const ph=(T/f.per+f.off)%1, b=ph<.42?Math.pow(Math.sin(ph/.42*Math.PI),1.5):0, a=.14+.86*b;
        const R=f.r*9; ctx.globalAlpha=a*.5*(.5+.5*f.z); ctx.drawImage(glow,f.x-R,f.y-R,R+R,R+R);
        const r=f.r*1.6; ctx.globalAlpha=a; ctx.drawImage(core,f.x-r,f.y-r,r+r,r+r); }
      ctx.globalAlpha=1; } },

  /* RENK ALANI — düşük çözünürlüklü tuvalde yavaş renk lekeleri, tam ekrana yumuşak büyütülür */
  gradient:{
    init(){ this.g=fxCanvas(128,72); this.gx=this.g.getContext("2d");
      this.B=[{ci:0,x:.22,y:.3,r:.55,fx:.035,fy:.025,ph:rnd(0,6.28),a:.6},{ci:1,x:.78,y:.7,r:.6,fx:.025,fy:.04,ph:rnd(0,6.28),a:.55},
              {ci:0,x:.7,y:.15,r:.4,fx:.045,fy:.03,ph:rnd(0,6.28),a:.4},{ci:2,x:.3,y:.85,r:.36,fx:.03,fy:.045,ph:rnd(0,6.28),a:.14}]; },
    frame(ctx,w,h,t,o){ const c=o.c, T=o.time, g=this.gx, ink=fxInk(c), C=[c.accent,fxAlt(c),ink?"#ffffff":c.text], W=128, H=72, ka=ink?.5:1;
      g.clearRect(0,0,W,H);
      for(const b of this.B){ const x=W*(b.x+.22*Math.sin(T*b.fx*6.283+b.ph)), y=H*(b.y+.25*Math.cos(T*b.fy*6.283+b.ph)), r=W*b.r;
        g.globalAlpha=b.ci===2&&ink?.45:b.a*ka; g.drawImage(fxDot(C[b.ci],1),x-r,y-r,r+r,r+r); }
      ctx.clearRect(0,0,w,h); ctx.drawImage(this.g,0,0,w,h); } },

  /* ALÇAK POLİ — titreşen üçgen ağ, düz tonlu yüzeyler (8 ton kovası) + ince kenarlar */
  lowpoly:{
    init(ctx,w,h,o){ const cell=Math.max(18,(260-Math.min(400,o.count)*.38)*Math.max(o.s,.25)); this.cell=cell;
      this.C=Math.ceil(w/cell)+3; this.R=Math.ceil(h/cell)+3; this.v=[];
      for(let j=0;j<this.R;j++) for(let i=0;i<this.C;i++)
        this.v.push({bx:(i-1.5+rnd(-.3,.3)+(j%2?.5:0))*cell,by:(j-1+rnd(-.3,.3))*cell,ph:rnd(0,6.28),f:rnd(.25,.6),x:0,y:0});
      this.tone=Float32Array.from({length:this.C*this.R*2},()=>Math.random()); this.B=Array.from({length:8},()=>[]); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, T=o.time, cell=this.cell, V=this.v, C=this.C, R=this.R, B=this.B;
      for(const p of V){ p.x=p.bx+Math.sin(T*p.f+p.ph)*cell*.14; p.y=p.by+Math.cos(T*p.f*.8+p.ph)*cell*.14; }
      for(const b of B) b.length=0;
      const add=(a,b,d,ti)=>{ const u=(a.x+b.x+d.x)/(3*w), v=(a.y+b.y+d.y)/(3*h);
        const L=.5+.5*Math.sin(u*3.2+v*2.2-T*.32), val=L*.72+this.tone[ti]*.28; B[Math.min(7,(val*8)|0)].push(a.x,a.y,b.x,b.y,d.x,d.y); };
      for(let j=0;j<R-1;j++) for(let i=0;i<C-1;i++){ const a=V[j*C+i], b=V[j*C+i+1], d=V[(j+1)*C+i], e=V[(j+1)*C+i+1], ti=(j*C+i)*2;
        if(j%2){ add(a,b,e,ti); add(a,e,d,ti+1); } else { add(a,b,d,ti); add(b,e,d,ti+1); } }
      ctx.fillStyle=c.accent;
      for(let i=0;i<8;i++){ const a=B[i]; if(!a.length) continue; ctx.globalAlpha=.03+i*.04; ctx.beginPath();
        for(let j=0;j<a.length;j+=6){ ctx.moveTo(a[j],a[j+1]); ctx.lineTo(a[j+2],a[j+3]); ctx.lineTo(a[j+4],a[j+5]); ctx.closePath(); } ctx.fill(); }
      ctx.strokeStyle=c.text; ctx.globalAlpha=.09; ctx.lineWidth=1; ctx.lineJoin="round"; ctx.beginPath();
      for(const a of B) for(let j=0;j<a.length;j+=6){ ctx.moveTo(a[j],a[j+1]); ctx.lineTo(a[j+2],a[j+3]); ctx.lineTo(a[j+4],a[j+5]); ctx.closePath(); }
      ctx.stroke(); ctx.globalAlpha=1; } },

  /* BALONCUKLAR — parlak halkalı sprite, yükselirken hızlanır ve salınır, bazıları kesik halkayla patlar */
  bubbles:{
    spr(col,hi){ return fxSprite("bub|"+col+"|"+hi,96,96,x=>{
      x.fillStyle=rgba(col,.08); x.beginPath(); x.arc(48,48,44,0,6.283); x.fill(); x.lineWidth=3; x.strokeStyle=rgba(col,.62); x.stroke();
      x.lineWidth=5; x.lineCap="round"; x.strokeStyle=rgba(hi,.55); x.beginPath(); x.arc(48,48,34,3.6,4.5); x.stroke();
      x.fillStyle=rgba(hi,.75); x.beginPath(); x.arc(66,30,4.5,0,6.283); x.fill(); }); },
    init(ctx,w,h,o){ const n=fxN(o,.55); this.p=[]; this.pop=[]; for(let i=0;i<n;i++) this.p.push(this.mk(w,h,o,true)); },
    mk(w,h,o,init){ const z=Math.random(), r=(4+z*z*30)*Math.max(o.s,.25);
      return {x:Math.random()*w,y:init?Math.random()*h:h+r+rnd(0,40),z,r,v:(26+z*50)*o.s,wob:rnd(.8,2),ph:rnd(0,6.28),top:Math.random()<.35?h*rnd(.05,.45):-r*3}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, S=this.spr(c.accent,c.text);
      for(let i=0;i<this.p.length;i++){ const b=this.p[i]; b.v+=6*o.s*k; b.y-=b.v*k; b.x+=Math.sin(T*b.wob+b.ph)*(8+b.r*.6)*k;
        if(b.y<b.top){ if(b.top>0&&this.pop.length<30) this.pop.push({x:b.x,y:b.y,r:b.r,t:0}); this.p[i]=this.mk(w,h,o,false); continue; }
        const q=1+Math.sin(T*b.wob*2.2+b.ph)*.05, r=b.r; ctx.globalAlpha=.45+.55*b.z; ctx.drawImage(S,b.x-r*q,b.y-r/q,2*r*q,2*r/q); }
      ctx.strokeStyle=c.accent; ctx.lineWidth=Math.max(.8,1.4*o.s);
      for(let i=this.pop.length-1;i>=0;i--){ const q=this.pop[i]; q.t+=k*4; if(q.t>=1){ this.pop.splice(i,1); continue; }
        const R=q.r*(1+q.t*.9); ctx.globalAlpha=(1-q.t)*.7; ctx.setLineDash([R*.35,R*.5]); ctx.beginPath(); ctx.arc(q.x,q.y,R,0,6.283); ctx.stroke(); }
      ctx.setLineDash([]); ctx.globalAlpha=1; } },

  /* DALGALAR — 4 katman düz renkli tepe (uzak açık, yakın koyu) + yaylı ekolayzer çubukları ve tepe imleri */
  waves:{
    init(ctx,w,h,o){ this.L=[0,1,2,3].map(i=>({y:.6+i*.085,amp:14+i*12,cyc:rnd(1.1,2.3),sp:rnd(.35,.6)*(i%2?-1:1),ph:rnd(0,6.28),a:[.07,.11,.16,.24][i]}));
      const nb=Math.max(16,Math.min(72,Math.round(w/(34*Math.max(o.s,.5))))); this.nb=nb;
      this.lv=new Float32Array(nb); this.tg=new Float32Array(nb); this.pk=new Float32Array(nb); this.tt=1; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, T=o.time, s=o.s, k=o.k, step=Math.max(6,w/160);
      ctx.fillStyle=c.accent;
      for(const L of this.L){ ctx.globalAlpha=L.a; ctx.beginPath(); ctx.moveTo(0,h);
        for(let x=0;x<=w+step;x+=step){ const u=x/w;
          ctx.lineTo(x,h*L.y+Math.sin(u*6.283*L.cyc+T*L.sp+L.ph)*L.amp*s+Math.sin(u*6.283*L.cyc*2.3-T*L.sp*1.3)*L.amp*.35*s); }
        ctx.lineTo(w,h); ctx.closePath(); ctx.fill(); }
      const nb=this.nb, bw=w/nb, M=130*s;
      this.tt+=k; if(this.tt>.11){ this.tt=0; for(let i=0;i<nb;i++) this.tg[i]=Math.pow(Math.random(),1.5)*(.35+.65*(.5+.5*Math.sin(i*.35+T*1.3))); }
      ctx.fillStyle=c.text; ctx.globalAlpha=.22; ctx.beginPath();
      for(let i=0;i<nb;i++){ this.lv[i]+=(this.tg[i]-this.lv[i])*Math.min(1,k*12); this.pk[i]=Math.max(this.pk[i]-k*.35,this.lv[i]);
        const bh=Math.max(2,this.lv[i]*M); ctx.rect(i*bw+bw*.2,h-bh,bw*.6,bh); }
      ctx.fill(); ctx.globalAlpha=.5; ctx.beginPath();
      for(let i=0;i<nb;i++) ctx.rect(i*bw+bw*.2,h-this.pk[i]*M-6*s,bw*.6,Math.max(1.5,3*s));
      ctx.fill(); ctx.globalAlpha=1; } },

  /* ── YENİ ── */

  /* PİKSEL KARAKTERLER — kendi 8-bit sprite'larımız; net piksel (yumuşatma kapalı), 2 kareli yürüme/dönme */
  pixels:{
    init(ctx,w,h,o){ const n=Math.max(6,fxN(o,.2)), names=Object.keys(FX_PIX); this.p=[];
      for(let i=0;i<n;i++) this.p.push(this.mk(w,h,o,names,true)); this.p.sort((a,b)=>a.z-b.z); this.names=names; },
    mk(w,h,o,names,init){ const z=Math.random(), nm=names[(Math.random()*names.length)|0];
      return {nm,z,px:Math.max(1,Math.round((2+z*z*6.5)*Math.max(o.s,.25))),x:Math.random()*w,y:init?Math.random()*h:h+rnd(10,80),
        vy:-(14+z*42)*o.s,vx:rnd(-1,1)*(5+z*12)*o.s,ph:rnd(0,6.28),ci:Math.random()<.5?2:Math.random()<.6?0:1,fr:rnd(.35,.6)}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, C=[c.accent,fxAlt(c),c.text];
      ctx.imageSmoothingEnabled=false;
      for(let i=0;i<this.p.length;i++){ const e=this.p[i]; e.x+=e.vx*k; e.y+=e.vy*k;
        const art=FX_PIX[e.nm], aw=art[0][0].length*e.px, ah=art[0].length*e.px;
        if(e.y<-ah-10||e.x<-aw-40||e.x>w+40){ this.p[i]=this.mk(w,h,o,this.names,false); continue; }
        const f=art.length>1?((T/e.fr+e.ph)|0)%art.length:0, bob=Math.round(Math.sin(T*2+e.ph)*e.px);
        ctx.globalAlpha=.4+.55*e.z; ctx.drawImage(fxPixSprite(e.nm,f,C[e.ci]),Math.round(e.x),Math.round(e.y)+bob,aw,ah); }
      ctx.imageSmoothingEnabled=true; ctx.globalAlpha=1; } },

  /* DÜŞEN BLOKLAR — dörtlü bloklar derinlikte düşer, ara ara 90° döner (yumuşak oturur); kabartmalı düz hücre */
  blocks:{
    init(ctx,w,h,o){ const n=Math.max(6,fxN(o,.15)); this.p=[]; for(let i=0;i<n;i++) this.p.push(this.mk(w,h,o,true)); this.p.sort((a,b)=>a.z-b.z); },
    mk(w,h,o,init){ const z=Math.random(), sz=(8+z*z*30)*Math.max(o.s,.25), r=((Math.random()*4)|0)*Math.PI/2;
      return {sh:(Math.random()*7)|0,z,sz,x:Math.random()*w,y:init?rnd(-.1,1)*h:-sz*4-rnd(0,h*.3),v:(30+z*95)*o.s,rot:r,tr:r,nt:rnd(.6,3),ci:(Math.random()*3)|0}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, d=o.dpr, F=[c.accent,fxAlt(c),c.text], key=F.join()+c.bg;
      if(this._k!==key){ this._k=key; this._in=F.map(x=>fxMix(x,c.bg,.3)); }
      for(let i=0;i<this.p.length;i++){ let b=this.p[i]; b.y+=b.v*k; b.nt-=k;
        if(b.nt<=0){ b.tr+=Math.PI/2*(Math.random()<.5?1:-1); b.nt=rnd(1,3.5); }
        b.rot+=(b.tr-b.rot)*Math.min(1,k*14);
        if(b.y>h+b.sz*4){ b=this.p[i]=this.mk(w,h,o,false); }
        const cs=Math.cos(b.rot), sn=Math.sin(b.rot), sz=b.sz, g=Math.max(.6,sz*.07), cells=FX_TETRO[b.sh];
        ctx.setTransform(d*cs,d*sn,-d*sn,d*cs,d*b.x,d*b.y); ctx.globalAlpha=.3+.55*b.z;
        ctx.fillStyle=F[b.ci]; for(const q of cells) ctx.fillRect((q[0]-1.5)*sz+g/2,(q[1]-1)*sz+g/2,sz-g,sz-g);
        ctx.fillStyle=this._in[b.ci]; const m=sz*.26; for(const q of cells) ctx.fillRect((q[0]-1.5)*sz+m,(q[1]-1)*sz+m,sz-2*m,sz-2*m); }
      ctx.setTransform(d,0,0,d,0,0); ctx.globalAlpha=1; } },

  /* ARCADE IZGARA — kayan perspektif zemin, çizgili düz güneş, iki katman dağ silueti, yıldızlar */
  grid:{
    init(ctx,w,h,o){ this.m=[0,1].map(()=>Float32Array.from({length:33},()=>rnd(.15,1)));
      this.st=Array.from({length:Math.round(70*o.af)},()=>({x:Math.random(),y:Math.random()*.5,ph:rnd(0,6.28)})); },
    fog(col){ return fxSprite("fog|"+col,4,128,x=>{ const g=x.createLinearGradient(0,0,0,128); g.addColorStop(0,rgba(col,1)); g.addColorStop(1,rgba(col,0)); x.fillStyle=g; x.fillRect(0,0,4,128); }); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, T=o.time, s=Math.max(o.s,.25), hy=h*.6, cx=w/2, line=c.accent, sun=fxAlt(c);
      ctx.fillStyle=c.text;
      for(const st of this.st){ ctx.globalAlpha=.12+.3*(.5+.5*Math.sin(T*1.3+st.ph)); ctx.fillRect(st.x*w,st.y*hy,1.6*s,1.6*s); }
      const sr=Math.min(w*.32,h*.24), sy=hy-sr*.42;
      ctx.save(); ctx.beginPath(); ctx.arc(cx,sy,sr,0,6.283); ctx.clip(); ctx.fillStyle=sun; ctx.globalAlpha=.55;
      const off=(T*14*s)%(sr*.2);
      for(let y=sy-sr-off; y<sy+sr; y+=sr*.2){ const u=Math.max(0,(y-(sy-sr))/(2*sr)), gap=u<.35?0:(u-.35)*sr*.26;
        ctx.fillRect(cx-sr,y+gap,sr*2,Math.max(1,sr*.2-gap)); }
      ctx.restore();
      for(let L=0;L<2;L++){ const M=this.m[L], n=M.length-1, seg=w/(n-2), sh=((T*(L?9:4)*s)%seg), base=hy;
        ctx.beginPath(); ctx.moveTo(0,base);
        for(let i=0;i<=n;i++){ const x=i*seg-sh, mh=M[(i+Math.floor(T*(L?9:4)*s/seg))%n]*h*(L?.07:.11); ctx.lineTo(x,base-mh); }
        ctx.lineTo(w,base); ctx.closePath(); ctx.globalAlpha=1; ctx.fillStyle=fxMix(c.bg,c.text,L?.1:.05); ctx.fill();
        ctx.globalAlpha=L?.35:.2; ctx.strokeStyle=line; ctx.lineWidth=1.2*s; ctx.stroke(); }
      ctx.globalAlpha=1; ctx.fillStyle=c.bg; ctx.fillRect(0,hy,w,h-hy);
      ctx.strokeStyle=line; ctx.lineWidth=1.4*s; ctx.globalAlpha=.55; ctx.beginPath();
      const span=w*1.6, nv=18;
      for(let i=-nv;i<=nv;i++){ ctx.moveTo(cx+i*w*.004,hy); ctx.lineTo(cx+i*span/nv,h); }
      const ph=(T*.9)%1;
      for(let j=0;j<22;j++){ const z=j+1-ph; if(z<=.05) continue; const y=hy+(h-hy)*.55/z; if(y>h) continue; ctx.moveTo(0,y); ctx.lineTo(w,y); }
      ctx.stroke();
      ctx.globalAlpha=1; ctx.drawImage(this.fog(c.bg),0,hy-1,w,(h-hy)*.38);
      ctx.globalAlpha=.75; ctx.lineWidth=1.6*s; ctx.beginPath(); ctx.moveTo(0,hy); ctx.lineTo(w,hy); ctx.stroke(); ctx.globalAlpha=1; } },

  /* OY PUSULALARI — işaretli pusulalar yaprak gibi süzülür (ön/arka yüz), arada bir mühür basılıp solar */
  ballots:{
    cols(c){ const paper=fxLight(c)?c.text:"#ffffff", mark=fxLight(c)?c.bg:(fxLum(c.bg)<.5?c.bg:"#1a1a1a"); return [paper,mark]; },
    front(paper,mark){ return fxSprite("bal|"+paper+"|"+mark,60,80,x=>{ x.fillStyle=paper; x.fillRect(0,0,60,80);
      x.fillStyle=mark; x.globalAlpha=.8; x.fillRect(7,8,30,4); x.globalAlpha=.55; x.strokeStyle=mark; x.lineWidth=2;
      for(let i=0;i<3;i++){ const y=20+i*15; x.strokeRect(8,y,10,10); x.fillRect(23,y+3,28,3); }
      x.globalAlpha=.95; x.lineWidth=3; x.lineCap="round"; x.beginPath(); x.moveTo(6,33); x.lineTo(20,47); x.moveTo(20,33); x.lineTo(6,47); x.stroke();
      x.globalAlpha=.6; x.lineWidth=2.2; x.beginPath(); x.arc(45,66,9,0,6.283); x.stroke(); x.lineWidth=1; x.beginPath(); x.arc(45,66,6.5,0,6.283); x.stroke(); }); },
    back(paper,mark){ return fxSprite("balb|"+paper+"|"+mark,60,80,x=>{ x.fillStyle=fxMix(paper,mark,.16); x.fillRect(0,0,60,80);
      x.globalAlpha=.25; x.fillStyle=mark; for(let i=0;i<5;i++) x.fillRect(8,14+i*12,44,2); }); },
    init(ctx,w,h,o){ const n=Math.max(5,fxN(o,.17)); this.p=[]; this.st=[]; this.nx=.4;
      for(let i=0;i<n;i++) this.p.push(this.mk(w,h,o,true)); this.p.sort((a,b)=>a.z-b.z);
      for(let i=0;i<2;i++) this.st.push(this.stamp(w,h,o,rnd(.5,2))); },
    mk(w,h,o,init){ const z=Math.random(), W=(16+z*z*36)*Math.max(o.s,.25);
      return {x:Math.random()*w,y:init?rnd(-.1,1)*h:-W*2-rnd(0,h*.2),z,W,v:(26+z*58)*o.s,am:(26+z*60)*o.s,f:rnd(.6,1.3),ph:rnd(0,6.28),fl:rnd(0,6.28),vf:rnd(.8,2.6),r0:rnd(-.5,.5)}; },
    stamp(w,h,o,t){ return {x:rnd(.08,.92)*w,y:rnd(.1,.9)*h,r:rnd(34,70)*Math.max(o.s,.25),rot:-.14+rnd(-.12,.12),t:t||0}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, d=o.dpr, [paper,mark]=this.cols(c), Fr=this.front(paper,mark), Bk=this.back(paper,mark);
      this.nx-=k; if(this.nx<=0&&this.st.length<4){ this.st.push(this.stamp(w,h,o)); this.nx=rnd(1.2,2.6); }
      const ink=c.accent;
      for(let i=this.st.length-1;i>=0;i--){ const S=this.st[i]; S.t+=k; if(S.t>3.8){ this.st.splice(i,1); continue; }
        const u=Math.min(1,S.t/.32), sc=u<.6?1.5-.56*(u/.6):.94+.06*((u-.6)/.4), a=(S.t<.32?u:1)*(S.t>2.8?1-(S.t-2.8):1)*.5, r=S.r*sc;
        ctx.setTransform(d*Math.cos(S.rot),d*Math.sin(S.rot),-d*Math.sin(S.rot),d*Math.cos(S.rot),d*S.x,d*S.y);
        ctx.globalAlpha=a; ctx.strokeStyle=ink; ctx.lineCap="round"; ctx.lineJoin="round";
        ctx.lineWidth=r*.1; ctx.beginPath(); ctx.arc(0,0,r,0,6.283); ctx.stroke();
        ctx.lineWidth=r*.035; ctx.beginPath(); ctx.arc(0,0,r*.8,0,6.283); ctx.stroke();
        ctx.lineWidth=r*.12; ctx.beginPath(); ctx.moveTo(-r*.36,r*.02); ctx.lineTo(-r*.08,r*.3); ctx.lineTo(r*.4,-r*.28); ctx.stroke(); }
      for(let i=0;i<this.p.length;i++){ let b=this.p[i];
        b.y+=b.v*k; b.fl+=b.vf*k; const sw=Math.sin(T*b.f+b.ph);
        b.x+=Math.cos(T*b.f+b.ph)*b.am*b.f*k;
        if(b.y>h+b.W*2){ b=this.p[i]=this.mk(w,h,o,false); }
        const rot=b.r0+sw*.45, cr=Math.cos(rot), sr=Math.sin(rot), fy=Math.cos(b.fl), H=b.W*4/3;
        ctx.setTransform(d*cr,d*sr,-d*sr*fy,d*cr*fy,d*b.x,d*b.y); ctx.globalAlpha=.5+.45*b.z;
        ctx.drawImage(fy>=0?Fr:Bk,-b.W/2,-H/2,b.W,H); }
      ctx.setTransform(d,0,0,d,0,0); ctx.globalAlpha=1; } },

  /* HAVAİ FİŞEK — roketler yükselir, tepe noktasında patlar; kıvılcımlar sürüklenme + yerçekimiyle iz bırakır */
  fireworks:{
    init(ctx,w,h,o){ this.r=[]; this.sp=[]; this.fl=[]; this.B=Array.from({length:12},()=>[]); this.nx=.3;
      for(let i=0;i<3;i++){ this.burst(rnd(.15,.85)*w,rnd(.12,.45)*h,o,(Math.random()*3)|0); for(let j=0;j<10;j++) this.sim(w,h,o,1/30); } this.launch(w,h,o); },
    rate(o){ return Math.min(2.2,Math.max(.45,o.count/150)); },
    launch(w,h,o){ const top=h*rnd(.1,.4), tr=rnd(.75,1.05), vy=2*(h+8-top)/tr; this.r.push({x:rnd(.12,.88)*w,y:h+8,vx:rnd(-40,40)*o.s,vy:-vy,g:vy/tr,ci:(Math.random()*3)|0}); },
    burst(x,y,o,ci){ const n=Math.round(rnd(60,96)*Math.min(1.6,Math.max(.6,o.count/150))), V=(300+rnd(0,190))*o.s;
      for(let i=0;i<n;i++){ const a=i/n*6.283+rnd(-.05,.05), sp=V*rnd(.35,1);
        this.sp.push({x,y,vx:Math.cos(a)*sp,vy:Math.sin(a)*sp,ci,life:rnd(1.4,2.4),age:0}); }
      this.fl.push({x,y,ci,t:0}); },
    sim(w,h,o,k){ const g=320*o.s;
      this.nx-=k; if(this.nx<=0){ this.launch(w,h,o); this.nx=rnd(.35,.95)/this.rate(o); }
      for(let i=this.r.length-1;i>=0;i--){ const r=this.r[i]; r.vy+=r.g*k; r.x+=r.vx*k; r.y+=r.vy*k;
        if(r.vy>-20){ this.burst(r.x,r.y,o,r.ci); this.r.splice(i,1); } }
      for(let i=this.fl.length-1;i>=0;i--){ this.fl[i].t+=k; if(this.fl[i].t>.35) this.fl.splice(i,1); }
      const drag=Math.exp(-1.7*k), S=this.sp;
      for(let i=S.length-1;i>=0;i--){ const p=S[i]; p.age+=k; if(p.age>=p.life){ S[i]=S[S.length-1]; S.pop(); continue; }
        p.vx*=drag; p.vy=p.vy*drag+g*.32*k; p.x+=p.vx*k; p.y+=p.vy*k; }
      if(S.length>1400) S.splice(0,S.length-1400); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h); this.sim(w,h,o,o.k);
      const c=o.c, s=o.s, F=[fxHi(c),fxAlt(c),c.text], B=this.B;
      ctx.lineCap="round"; ctx.strokeStyle=c.text; ctx.lineWidth=Math.max(.8,2*s); ctx.globalAlpha=.7; ctx.beginPath();
      for(const r of this.r){ ctx.moveTo(r.x,r.y); ctx.lineTo(r.x-r.vx*.05,r.y-r.vy*.05); }
      ctx.stroke();
      for(const f of this.fl){ const R=60*s*(1+f.t*2); ctx.globalAlpha=.3*(1-f.t/.35); ctx.drawImage(fxDot(F[f.ci],1),f.x-R,f.y-R,R+R,R+R); }
      for(const b of B) b.length=0;
      for(const p of this.sp){ const u=1-p.age/p.life; if(u<.25&&Math.random()<.4) continue;
        B[p.ci*4+Math.min(3,(u*4)|0)].push(p.x-p.vx*.07,p.y-p.vy*.07,p.x,p.y); }
      ctx.lineWidth=Math.max(1,3*s);
      for(let i=0;i<12;i++){ const a=B[i]; if(!a.length) continue; ctx.strokeStyle=F[(i/4)|0]; ctx.globalAlpha=[.25,.5,.75,1][i&3]; ctx.beginPath();
        for(let j=0;j<a.length;j+=4){ ctx.moveTo(a[j],a[j+1]); ctx.lineTo(a[j+2],a[j+3]); } ctx.stroke(); }
      ctx.globalAlpha=1; } },

  /* KUYRUKLU YILDIZLAR — sivrilen kuyruk sprite'ı + parlak baş, derinliğe göre boy/hız; arkada kıpırdayan yıldızlar */
  comets:{
    tail(col){ return fxSprite("tail|"+col,256,32,x=>{ const g=x.createLinearGradient(0,0,256,0);
      g.addColorStop(0,rgba(col,0)); g.addColorStop(.7,rgba(col,.4)); g.addColorStop(1,rgba(col,1));
      x.fillStyle=g; x.beginPath(); x.moveTo(0,16); x.lineTo(244,6); x.arc(244,16,10,-Math.PI/2,Math.PI/2); x.closePath(); x.fill(); }); },
    init(ctx,w,h,o){ const n=Math.max(4,fxN(o,.07)); this.p=[]; for(let i=0;i<n;i++) this.p.push(this.mk(w,h,o,true));
      this.st=Array.from({length:Math.round(150*o.af)},()=>({x:Math.random()*w,y:Math.random()*h,ph:rnd(0,6.28),r:rnd(.8,1.8)})); },
    mk(w,h,o,init){ const z=Math.random(), ang=rnd(.38,.62), L=(90+z*z*420)*o.s, q=Math.random()*(w+h);
      const x=init?Math.random()*w:(q<w?q-w*.3:-20), y=init?Math.random()*h:(q<w?-20:q-w);
      return {x,y,z,ang,L,v:(150+z*430)*o.s,th:(1.6+z*4.6)*Math.max(o.s,.25),ci:Math.random()<.6?0:1}; },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, d=o.dpr;
      ctx.fillStyle=c.text;
      for(const s of this.st){ ctx.globalAlpha=.1+.35*(.5+.5*Math.sin(T*1.7+s.ph)); ctx.fillRect(s.x,s.y,s.r*Math.max(o.s,.5),s.r*Math.max(o.s,.5)); }
      const T0=[this.tail(fxHi(c)),this.tail(c.text)], head=fxDot(c.text,.15), glow=fxDot(c.accent,1);
      for(let i=0;i<this.p.length;i++){ let m=this.p[i]; const ca=Math.cos(m.ang), sa=Math.sin(m.ang);
        m.x+=ca*m.v*k; m.y+=sa*m.v*k;
        if(m.x-ca*m.L>w+20||m.y-sa*m.L>h+20){ m=this.p[i]=this.mk(w,h,o,false); continue; }
        ctx.setTransform(d*ca,d*sa,-d*sa,d*ca,d*m.x,d*m.y); ctx.globalAlpha=.6+.4*m.z;
        ctx.drawImage(T0[m.ci],-m.L,-m.th*1.6,m.L,m.th*3.2);
        ctx.setTransform(d,0,0,d,0,0);
        const G=m.th*7; ctx.globalAlpha=.3+.3*m.z; ctx.drawImage(glow,m.x-G,m.y-G,G+G,G+G);
        const r=m.th*1.25; ctx.globalAlpha=.95; ctx.drawImage(head,m.x-r,m.y-r,r+r,r+r); }
      ctx.globalAlpha=1; } },

  /* RASTER NOKTALAR — baskı noktası ızgarası; yarıçapı gezen dalga + dairesel halka alanından gelir */
  halftone:{
    init(ctx,w,h,o){ this.g=Math.max(9,Math.max(30,46-Math.min(400,o.count)*.04)*Math.max(o.s,.25)); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const g=this.g, T=o.time, cols=Math.ceil(w/g)+1, rows=Math.ceil(h/g)+1, R=g*.52;
      const px=w*(.5+.32*Math.sin(T*.13)), py=h*(.5+.3*Math.cos(T*.17)), rg=1/(g*2.8), ph=T*1.5, ph2=T*.6, ku=1.4*4.2/w, kv=4.2/h;
      ctx.fillStyle=o.c.accent; ctx.globalAlpha=.5; ctx.beginPath();
      for(let j=0;j<rows;j++){ const y=j*g, off=(j&1)?g/2:0, dy=y-py, dy2=dy*dy, bv=y*kv-ph2;
        for(let i=0;i<cols;i++){ const x=i*g+off, dx=x-px;
          const ring=.5+.5*Math.sin(Math.sqrt(dx*dx+dy2)*rg-ph), band=.5+.5*Math.sin(x*ku+bv);
          const f=ring*.5+band*.5, r=R*Math.min(1,f*f*1.15); if(r<.6) continue;
          ctx.moveTo(x+r,y); ctx.arc(x,y,r,0,6.2832); } }
      ctx.fill(); ctx.globalAlpha=1; } },

  /* SPOT IŞIKLARI — alttan taranan ışık konileri (yumuşak kenarlı sprite) + havada asılı toz */
  spotlights:{
    cone(col){ return fxSprite("cone|"+col,220,512,x=>{ x.filter="blur(5px)";
      const g=x.createLinearGradient(10,0,210,0); g.addColorStop(0,rgba(col,0)); g.addColorStop(.5,rgba(col,1)); g.addColorStop(1,rgba(col,0));
      x.fillStyle=g; x.beginPath(); x.moveTo(110,512); x.lineTo(210,0); x.lineTo(10,0); x.closePath(); x.fill(); x.filter="none";
      x.globalCompositeOperation="destination-in"; const v=x.createLinearGradient(0,0,0,512);
      v.addColorStop(0,"rgba(0,0,0,0)"); v.addColorStop(.55,"rgba(0,0,0,.5)"); v.addColorStop(1,"rgba(0,0,0,1)"); x.fillStyle=v; x.fillRect(0,0,220,512); }); },
    init(ctx,w,h,o){ const n=o.count<90?3:o.count>260?5:4; this.b=[];
      for(let i=0;i<n;i++){ const u=(i+.5)/n; this.b.push({u,base:(.5-u)*.55,amp:rnd(.22,.38),sp:rnd(.25,.45),ph:rnd(0,6.28),ci:i%2}); }
      this.d=Array.from({length:Math.round(55*o.af)},()=>({x:Math.random()*w,y:Math.random()*h,vx:rnd(-6,6)*o.s,vy:rnd(-8,-2)*o.s,r:rnd(1,2.4)*Math.max(o.s,.25),ph:rnd(0,6.28)})); },
    frame(ctx,w,h,t,o){ ctx.clearRect(0,0,w,h);
      const c=o.c, k=o.k, T=o.time, d=o.dpr, lt=fxLight(c), C=[this.cone(lt?c.text:"#ffffff"),this.cone(lt?c.text:fxInk(c)?"#ffffff":c.accent)];
      const Lb=h*1.3, Wd=Lb*220/512;
      for(const b of this.b){ const a=b.base+Math.sin(T*b.sp+b.ph)*b.amp+Math.sin(T*b.sp*2.3+b.ph)*b.amp*.25, ca=Math.cos(a), sa=Math.sin(a);
        ctx.setTransform(d*ca,d*sa,-d*sa,d*ca,d*b.u*w,d*(h+12));
        ctx.globalAlpha=(lt?.16:b.ci&&fxInk(c)?.14:.22)*(.8+.2*Math.sin(T*1.1+b.ph)); ctx.drawImage(C[b.ci],-Wd/2,-Lb,Wd,Lb); }
      ctx.setTransform(d,0,0,d,0,0);
      const dust=fxDot(lt?c.text:"#ffffff",.6);
      for(const p of this.d){ p.x+=p.vx*k; p.y+=p.vy*k; if(p.y<-10){p.y=h+10;p.x=Math.random()*w} if(p.x<-10)p.x=w+10; else if(p.x>w+10)p.x=-10;
        ctx.globalAlpha=.18+.2*Math.sin(T*.9+p.ph); const r=p.r*1.6; ctx.drawImage(dust,p.x-r,p.y-r,r+r,r+r); }
      ctx.globalAlpha=1; } }
};
const EFFECT_KEYS=["none","snow","rain","starfield","plexus","orbs","matrix","aurora","confetti","fireflies","gradient","lowpoly","bubbles","waves",
  "pixels","blocks","grid","ballots","fireworks","comets","halftone","spotlights"];

/* efekt seçenekleri: boyut ölçeği 1080 px yüksekliğe göre; alan çarpanı küçük tuvallerde (önizleme) yoğunluğu korur */
function fxOpts(w,h,count,speed,c,dpr){
  return {count:count==null?150:count, speed:speed==null?1:speed, dt:1/60, k:(speed==null?1:speed)/60, time:0,
    s:Math.min(2,Math.max(.2,h/1080)), af:Math.min(1.25,Math.max(.5,Math.sqrt(w*h/2073600))), dpr:dpr||1, c};
}

/* ---------- DENETLEYİCİ ----------
   Her denetleyici kendi efekt örneğini (Object.create) taşır: arka plan, önizleme ve Kurulum küçük
   resimleri parçacık durumunu paylaşmaz. perf: {fps, maxDpr, adaptive} — adaptive: bir karenin JS süresi
   ortalaması 5 ms'yi geçerse 30 kare/sn'ye, 9 ms'yi geçerse 1x çözünürlüğe iner (salon dizüstüsü). */
function makeEffectController(canvas, colorFn, perf){
  perf=perf||{};
  let fps=perf.fps||0, dprCap=perf.maxDpr||2;
  const adaptive=!!perf.adaptive, ctx=canvas.getContext("2d");
  let cur="none", inst=Object.create(Effects.none), count=150, speed=1, opts=fxOpts(1,1,count,speed,null,1);
  let raf=null, running=false, wanted=false, w=0, h=0, dpr=1, tries=0, frames=0, lastTs=-1e9, prevTs=0, inited=false, cols=null, ema=0, iv=0, gN=0;
  function readCols(){ cols=colorFn?colorFn():themeColors(); }
  function frame(ts){
    if(!cols) readCols();
    let dt=prevTs?(ts-prevTs)/1000:1/60; prevTs=ts; if(!(dt>0)) dt=1/60; if(dt>.1) dt=.1;
    opts.c=cols; opts.dt=dt; opts.k=dt*opts.speed; opts.time+=opts.k;
    ctx.globalAlpha=1; ctx.globalCompositeOperation="source-over"; ctx.imageSmoothingEnabled=true; ctx.imageSmoothingQuality="low";
    const t0=adaptive?performance.now():0;
    inst.frame(ctx,w,h,opts.time*1000,opts); frames++;
    if(adaptive) govern(performance.now()-t0, dt);
  }
  /* yük denetimi: JS süresi ya da kare aralığı (çizim GPU'da/yazılımda yavaşsa aralık uzar) hedefi aşarsa düş */
  function govern(ms,dt){
    ema=ema?ema*.94+ms*.06:ms; iv=iv?iv*.94+dt*1000*.06:dt*1000; if(++gN<120) return;
    const slow=fps?iv>(1000/fps)*1.45:iv>30;
    if((ema>5||slow) && (fps===0||fps>30)){ fps=30; gN=0; ema=0; iv=0; }
    else if((ema>9||(fps===30&&iv>48)) && dprCap>1){ dprCap=1; gN=0; ema=0; iv=0; resize(); }
  }
  function resize(){
    dpr=Math.min(window.devicePixelRatio||1, dprCap);
    const nw=canvas.clientWidth, nh=canvas.clientHeight;
    if(nw<1||nh<1){ w=nw; h=nh; return; }            // yerleşene kadar bekle — kümelenmiş başlatmayı önler
    const same=inited && nw===w && nh===h;
    w=nw; h=nh; canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0); opts.dpr=dpr;
    if(same) return;                                    // yalnız çözünürlük değişti: parçacıklar yerinde kalır
    if(!cols) readCols();
    const time=opts.time; opts=fxOpts(w,h,count,speed,cols,dpr); opts.time=time;
    if(inst.init) inst.init(ctx,w,h,opts); inited=true;
  }
  // hareket azaltma: tek kare çizilir (durağan görüntü), döngü kurulmaz
  const RM=window.matchMedia?window.matchMedia("(prefers-reduced-motion: reduce)"):null;
  /* PERF: yerleşmemiş (0 boyutlu / gizli ekrandaki) canvas için her karede resize() denenmez;
     birkaç denemeden sonra döngü bırakılır, window resize / start() yeniden dener. */
  function loop(ts){ if(!running) return;
    if(w>0&&h>0&&inited){ tries=0;
      const minDt=fps?1000/fps-2:0;
      if(minDt && ts && ts-lastTs<minDt && !(RM&&RM.matches)){ raf=requestAnimationFrame(loop); return; }
      lastTs=ts||0; frame(ts||0); if(RM&&RM.matches){ running=false; raf=null; return; } }
    else { resize(); if(!(w>0&&h>0) && ++tries>3){ running=false; raf=null; return; } }
    raf=requestAnimationFrame(loop);
  }
  function start(){ wanted=true; if(running||document.hidden) return; running=true; tries=0; prevTs=0; raf=requestAnimationFrame(loop); }
  function halt(){ running=false; if(raf) cancelAnimationFrame(raf); raf=null; }
  function stop(){ wanted=false; halt(); if(w>0&&h>0) ctx.clearRect(0,0,w,h); }
  /* durağan önizleme: efekti birkaç sanal karede ilerletip son kareyi bırakır (döngü yok) */
  function still(n){ wanted=false; halt(); if(!(w>0&&h>0&&inited)) resize(); if(!(w>0&&h>0)) return false;
    n=n||40; prevTs=0; for(let i=0;i<n;i++) frame(1000+i*16.7); prevTs=0; return true; }
  function setEffect(name, intensity, spd){
    cur=Effects[name]?name:"none";
    inst=Object.create(Effects[cur]);   // bu denetleyiciye özel yeni örnek
    if(intensity!=null) count=Math.max(0,Math.round(intensity));
    if(spd!=null) speed=spd;
    inited=false; resize();
  }
  function setIntensity(v){ count=Math.max(0,Math.round(v)); inited=false; resize(); }
  function setSpeed(v){ speed=v; opts.speed=v; }
  function setEnabled(on){ on?start():stop(); }
  function refreshColors(){ cols=null; }
  /* sekme/pencere gizlenince dur; görünür olunca YALNIZ önceden çalışıyorsa sürdür */
  function onVis(){ if(document.hidden){ halt(); } else if(wanted && !running){ running=true; tries=0; prevTs=0; raf=requestAnimationFrame(loop); } }
  const onResize=()=>resize();
  window.addEventListener("resize", onResize);
  document.addEventListener("visibilitychange", onVis);
  let dead=false;
  const offTheme=(typeof onThemeApplied==="function")?onThemeApplied(()=>{ if(!dead) cols=null; }):null;   // tema/mod değişti → renkleri yeniden oku
  function destroy(){
    dead=true; stop();
    window.removeEventListener("resize", onResize);
    document.removeEventListener("visibilitychange", onVis);
    if(typeof offTheme==="function") offTheme();
  }
  resize();
  return { setEffect, setIntensity, setSpeed, setEnabled, start, stop, still, resize, destroy, refreshColors,
    get current(){return cur}, get running(){return running}, get frames(){return frames},
    get fps(){return fps}, get dpr(){return dpr}, canvas };
}
/* FX-ENGINE:END */
let fxCtl=null;
function applyEffect(){
  const cv=document.getElementById("fx");
  if(TRANSPARENT){ cv.style.display="none"; if(fxCtl) fxCtl.setEnabled(false); return; }
  cv.style.display="";
  if(!fxCtl) fxCtl=makeEffectController(cv,null,{fps:60,maxDpr:2,adaptive:true});
  fxCtl.refreshColors();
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
  return { s:n(cd&&cd[k+"Size"],100,30,1000), x:n(cd&&cd[k+"X"],0,-60,60), y:n(cd&&cd[k+"Y"],0,-10,90) };
}
function cdLogoStyle(cd,slot){
  const L=cdLogoLay(cd,slot), o={Left:"left center",Center:"center center",Right:"right center"}[slot];
  return (L.s===100&&!L.x&&!L.y)?"":`transform:translate(${L.x}cqw,${L.y}cqh) scale(${L.s/100});transform-origin:${o}`;
}
function cdClockLayout(cd){
  const n=(v,d,lo,hi)=>{ if(v==null||v==="") return d; v=Number(v); return isNaN(v)?d:Math.max(lo,Math.min(hi,v)); };
  return { s:n(cd&&cd.clockSize,100,30,130), x:n(cd&&cd.clockX,0,-45,45), y:n(cd&&cd.clockY,0,-70,70) };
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
  /* aşağı sınır: alttaki ilerleme çubuğu varsa blok onun üstünde durur, üstüne binmez */
  const ft=stage.querySelector(".cd-foot"), fr=ft&&ft.getBoundingClientRect();
  const floor=(fr&&fr.height) ? Math.max(top+bh, (fr.top-s.top)/k - H*0.012) : H;
  dx=fit(left,bw,dx,W); dy=fit(top,bh,dy,floor);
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
