# Voter-facing page (/v/<token>) and code board (/k/<token>) templates, served by
# voting_server.render_page.  Plain strings with __LABEL__ / __SCALE__ / __JAM__ /
# __POLL_MS__ / /*__THEME__*/ / /*__I18N__*/ placeholders (NOT f-strings) so the
# embedded JS keeps normal { } braces.
#
# "Pusula" design (2026-12): the ballot paper.  Cold paper (light) / carbon (dark)
# ground, Sora for the interface, Alfa Slab One only for numerals (game number,
# scores).  Voting is a ballot list: rated categories collapse into one sealed row
# (a double-ring stamp with the score), the current one is open with the 1..N
# buttons, the rest show an empty circle.  The organizer's accent is the stamp ink:
# it fills the primary button and the picked score and marks "now"; nothing else.
# No shadow / gradient / glass / glow.  Only --accent comes from the organizer
# theme; everything derived from it (--accent-ink, --stamp, --rule, --tint …) is
# computed in the browser as plain hex (old phones have no color-mix()).
# Visibility is driven by body[data-state]:
#   gate-pin / gate-code / gate-name / vote / waiting / closed / full
# and body.is-done (vote sent, waiting for the next game).
# The JS is validated by tests (node --check + real-browser Playwright test).

try:
    from backend.fonts import FONT_FACE_CSS
except ImportError:  # backend/ on sys.path (tests, frozen build)
    from fonts import FONT_FACE_CSS

_FAVICON = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAKHElEQVR4nI1XC3BVxRn+ds859517ScglgQAhBAgRKhZ5jEqVFrUdRXn5rC201ke1ndFSKVQZqW2tM4DVqtVS2mrH+hoZ62tQCWp9xExEYHgooETeArlJ7jv33HPO7t/ZvfdiYJiWndnJuSe7+///9//ft/9hOLPBGWOSiKIApgOQlfcAtpqm2UNEYIydtEm9E0KY5fWVPScNdgbGWfnwwbNnz/7rtKlT57mepw83TRPt7e2vtLW1tQEwAIiK7fLZXYZhvCmlVOtZ+f1Jw/x/katNY8eObQiFQm0zZswYv3TpUjnQ8R07dszZvHnzHM45lCFJEsITMAwDu3bt6lm9evWzAJ4H0HGKk2c0uDoIwLh58+aR67peoVCQjuNQZRKRICL3dDOVStErr7xMixYt/AzARCJSAfFTIzyTIX2WzzVN01CwD5xCCO66rnnqdBzXjMWq6Mor5zgB3+BWAA2WZZ2Enhqnc0AtYCtWrODARdzzPLWGEbT3ZXcIEEJVGRT0pzpVmYBkPd2uefSrpD7XdV0FZ2WedjDGTvbJMPTvEXPnzvUU3m6xqNigh3qQQpB0PZKOS1LKE9NxXFL/evbZ50Q4XLWradj4cQY3oSZj2r5xahFyzgwpSYSi0eicaKj+55m0LQpODzf9XrC+ro7riH0+5n56GM72vQheNh08FjyBIwmpCKvpaNsenIIphXCNfD7bts/b3QCJUWU6Fhgz2onECSQMzvXzsJYxUzZfddmywoO/7qDZk58nA6Pp/AumULFYJOkJKrbvouR1t1Li7G9ScvGDJLIFyj69gTJrXi+homGRlM8XaduWBC1ZsoQYYzSq+iq65rsr6UfzHqLm+HUOgBtVshUCjDEmpBRjLpl59br5Fz4xad0bD+BXK78lTMMHwQoI+Ecxn8+n48yv6wB3d6B24UjkHtuAlB0Af2MjRDqLLBEit1yuqRgK+bBp0yasWrVKGaCC20Pp7FewXR9dceE9ZsfWsWs37X8gylesIEbkG/PtC657ZtY5Kyc99MQS7+1ND5IQnuEK2wCRkUwmuRIeNRzTB7EnDHwURqi6FuZLGxCtDaKmsQaJR9aDJIHxUqEbhsq3fmbHc//hb330MH/1nZXGoGEJOap2FpdS3sJ//ztFjeK0i86bP+39j//pfZ540uTcYJxxkATi8TiWL18OBgaSEoGLWlFwm+BsLWojVcOqwInj2FEg5yqDJb1TDpMU+m+psEtOzZz2E0odGs437rgrB8g7eVkbiwe6EvKyixeyUKCqRAfOQCQRCAQwf/58vV85ELt8MkL334hUtA7SlWCckEoDB495qL76PJXQslGGUCisjUspEArEMGXiXEyM/xJbt3QxR+ZdAJ28jCz77OMMb6htwojh4/QGRRW1ubm5CbZtVzgJ6bioXjAd6dHNSHxhI5sLYt8XRYxYcS1G3H+9jl5pw5ZPDuHRP/9BB1FfNxKLF67HFdP+gu0796AgE7C4X0ESOUF6goe+4x6W3f4CGke0wPMcBAImHnv0Sfj9Aa3zWqFMA+QJxG+7GKnGkdi7O426Py7CsN9co2lIkHAcoKcnhfaON1EfH4uFl7wIp68RH7d3acQ417WvJc2sXFCcM7S/kcHMBcNwzx0v4OHVj+Fw8j0c2JfChImA5xEMxXFVYBwYdMnZsF5aDOdIH6ovPadsXGWAY8+naex8J4TFNz+FvgN1OLw7ikTPF3DYEQABMHxdE/yEBHIG0zSwYd0hWHYLfrt0LeKDh8KRWRQdCcsywI2yjDMG6QqEJozUxqUntACp9yr3Cq192yy0xBch0z0YPcmjSHrt+OTIMnjS0Q5QOXBTSk/pgJJADY+q/M6NR9E8IYwFs+/A1vXV+PydrxAOM8y4PIpJF1RBreXW13LOVVpAqmtBKmWj6LiIxDjyxW5kc70I+ePYe+RpFL1eGMwPh5QOlarP5NxUD2mCgBQEw2LIZyQ629Jobp2F+tbSFS48wvp/5bDu8V4N36A6jrOmBLUD2zvyyPR6MEwGISXsAuBm/YhNssCZCSEd1AQnY2ztzTB4AEx6Ci2/LqnBwYahKbv3FsuoUlFw4TBYloWqmMChfd3I9wegRNBzJYaNDmJ0a5X2vee4jX+vSenncecaaDqHw3UAf8BC5+sO4FEpzaSc6sf4IbfCMiLIFntwLLsBOfvL/ZFIvWv29B8c2jx4wbyW2h8gWdjJNifuxiA2HZMblsC08kh2O1rdlKF0r4e92/Pamdp6P6bOHKKN7N6awo4PbJiWKikB1wZi1SWQlQZx7oOURRzLvIuQ9Q0qeIeYK9M/9XK5hOKDZxkRJ9ff6/u0eBcW33st7vjZUoR8Q9FatwgwU2Dl61txulgo9ZZHD/bjUFde596yOAzTgFdUAlTOri7IkiI6XhqSXGw5eh/OHboGBgup7KuGApoPUkpDed91cCeWL/sdVD0cyrSBlPwObCNLha6jMi2GYJgjEvGrqxSe6+l8M8418qqeCtlSn/jB/puQ6u9Cy5Afwm9VQZKn4taUMktULEknCYZMNj3AohL1SmtaoWspwtJUbbeDvdm/42D6LTQE5mNC3U2AlUdjaw1efO1vONDTiZroaIRD1Rjun4W8kz6pQ+eqOVDqFbSGYGbzGvjNajTXXIvzG1fCk1kd0dfRay0sOUsCYX8cHZ8/gqlX9mHx3Tdg0+H7cDjzNgJWFEMb/Uilu2F7CUxveBRVviY4oq+E4AANMn1G9ei0fQBpez81xr7DBk94GxYPw2eE4JE9QLXKl0b5slGvpAQiUR+e+seTCAdqdeoOp9/HmCFXaIh8lg8GD0J4SpxUQgFPuGDMUkcV7oXHeSDQ+Goiv8nY1f00evuTyNk2MnYKRWHD4gFiTH1RVL4qFBtKkluiVxHRUCPyaeDo8QMavSr/CEjp6h0l9qiLTYXLUHDzyNj7UHSPw7Kqx90HLk3G/LeFg2NWHcm+G0vkt4FUgTCCZQQwpvoGFg22aENK5WLBOPkMf0lGuYmiSLNxtd9H0UthT+IZTKy7HeNqr0dRJEFy0ImUKZUueDm4gqGn/z2WLG4TkWDLWvhlv5nOda6tiVz4YV/ufaVM5WzrIBvThS9fClr1CmySJHhT9Vw2PPY9XRuSCEGrCmbAT+PjC9FSu1DvFJSDwTgsbrKy2MF2Jbpz23Ak87LnyBQiwfEmY4ZF5D3OgKsN4EX9uVThu7ZfKrSWcrGosh0Z8jW8FraauJQuESQLWNVma+0vmMH9uodQLXfEV4NYOA570AbZ1rGG8vYx1EUuRnf/Rk4GZ5YRA4fZ5aJ/iZTBjspXyuk+UBTOOveVG5BIjCz/0gIG4MdR/1l3clhKVErNPvcjaMVwOPPhoIC/VhexoCL8VhwGjz5HVBQe9d2Vz+87XoH7f42BjilYqMSKEiOax1zq37v3zZrTbYyGx883eF2cmCsN5udC9idT2c4/DViibf8Xe+wmjZhMfuAAAAAASUVORK5CYII="

# Shared by all three pages: palette, type, top bar, buttons, toast.
# Variable names deliberately avoid the organizer theme's own names (--bg, --text,
# --surface, --border …) that theme_css() also writes into :root.
_BASE_CSS = r"""
.jd-sprite{position:absolute}  /* CSP: satır içi style özniteliği yok */
:root{
  --accent:#ff5a1f; --accent-ink:#141414;
  /*__THEME__*/
  --paper:#121318; --sheet:#1b1d24; --ink:#eceef2; --muted:#a3a7b2;
  --rule:#4a3f3f; --rule-soft:#2f2c31; --tint:#2c2527; --stamp:var(--accent); --accent-edge:var(--accent);
  --ok:#4cc283; --bad:#ff6b6b;
  --f-ui:"Sora","Segoe UI",system-ui,-apple-system,Roboto,"Hiragino Sans","Noto Sans JP",sans-serif;
  --f-num:"Alfa Slab One",Georgia,"Times New Roman",serif;
  --f-code:ui-monospace,"Cascadia Mono",Menlo,Consolas,"Roboto Mono",monospace;
  --r:3px; --ease:cubic-bezier(.16,1,.3,1);
  /* eski adlar (kod panosu / geçersiz sayfa) */
  --ground:var(--sheet); --panel:var(--sheet); --ink-2:var(--muted); --hair:var(--rule); --crit:var(--bad);
  color-scheme:dark;
}
:root.light{--paper:#f4f5f7; --sheet:#ffffff; --ink:#17181c; --muted:#5b5f69;
  --rule:#d3c7c4; --rule-soft:#e9e4e5; --tint:#fdf0eb; --stamp:#e0501b;
  --ok:#1d7a46; --bad:#c22a2a; color-scheme:light}
*,*::before,*::after{box-sizing:border-box}
html,body,h1,h2,p,ul,ol{margin:0; padding:0}
html{-webkit-text-size-adjust:100%; background:var(--paper)}
body{min-height:100vh; min-height:100dvh; background:var(--paper); color:var(--ink);
  font:400 15px/1.45 var(--f-ui); letter-spacing:-.005em; -webkit-font-smoothing:antialiased;
  font-variant-numeric:tabular-nums; display:flex; flex-direction:column}
::selection{background:var(--accent); color:var(--accent-ink)}
button,select,input{font:inherit; color:inherit; letter-spacing:inherit}
button{cursor:pointer; -webkit-tap-highlight-color:transparent; touch-action:manipulation}
:focus-visible{outline:2px solid var(--stamp); outline-offset:2px}
b,strong{font-weight:650}
.ic{width:20px; height:20px; flex:none; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round}
.sr{position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap}
.wrap{width:100%; max-width:480px; margin:0 auto; flex:1; display:flex; flex-direction:column; background:var(--sheet)}
h1,h2{font-weight:700; letter-spacing:-.015em; text-wrap:balance; overflow-wrap:anywhere}
:lang(ja) h1,:lang(ja) h2{word-break:auto-phrase; letter-spacing:0}
.band{background:var(--accent); color:var(--accent-ink)}

/* üst şerit: jam işareti · jam · grup (tek satır), dil kodu, görünüm — iki 44 px kare düğme */
.top{display:flex; align-items:center; gap:8px; min-height:60px; border-bottom:1px solid var(--rule);
  padding:env(safe-area-inset-top) max(10px, env(safe-area-inset-right)) 0 max(14px, env(safe-area-inset-left))}
.jam-mark{width:28px; height:28px; border-radius:50%; flex:none; display:grid; place-items:center; margin-right:2px;
  background:var(--accent); color:var(--accent-ink); font:12px/1 var(--f-num); box-shadow:inset 0 0 0 1px var(--accent-edge)}
.jam-mark:empty{display:none}
.jam-logo{height:34px; width:auto; max-width:96px; object-fit:contain; flex:none; margin-right:2px; display:block}
.jam-logo + .jam-mark{display:none}
.who{flex:1; min-width:0; display:flex; align-items:baseline; gap:0 .35em; font-size:13.5px; line-height:1.3;
  white-space:nowrap; overflow:hidden}
.who > *{min-width:0; overflow:hidden; text-overflow:ellipsis; flex:0 1 auto}
.who > .dot{flex:none; color:var(--muted)}
.who b{font-weight:700}
/* dil: görünen yüz "TR"; üstünde saydam yerel <select> → dokununca telefonun kendi dil listesi açılır */
.lang,.iconbtn{position:relative; flex:none; width:44px; height:44px; display:grid; place-items:center; padding:0;
  border:0; border-radius:var(--r); background:var(--sheet); box-shadow:inset 0 0 0 1px var(--rule); color:var(--ink)}
.lang-code{font:700 13px/1 var(--f-ui); letter-spacing:.06em}
.lang-sel{-webkit-appearance:none; appearance:none; position:absolute; inset:0; width:100%; height:100%; margin:0; padding:0;
  border:0; opacity:0; font-size:16px; cursor:pointer}
.lang-sel option{background:var(--sheet); color:var(--ink)}
.lang:focus-within{outline:2px solid var(--stamp); outline-offset:2px}
.iconbtn .ic{width:18px; height:18px}

/* düğmeler: birincil = vurgu dolgusu, ikincil = kâğıt + ince çizgi */
.btn{-webkit-appearance:none; appearance:none; display:flex; align-items:center; justify-content:center; gap:10px;
  min-height:54px; padding:6px 16px; border:1px solid var(--rule); border-radius:var(--r); background:var(--sheet);
  color:var(--ink); font-size:16px; font-weight:500; line-height:1.2; text-decoration:none; min-width:0; text-align:center;
  transition:background-color .12s, border-color .12s, color .12s}
.btn:active{transform:translateY(1px)}
.btn[hidden]{display:none}
.btn.primary{background:var(--accent); border-color:var(--accent-edge); color:var(--accent-ink); font-weight:700; font-size:17px}
.btn:disabled{cursor:not-allowed; transform:none}
.btn .ic{width:20px; height:20px}
.b-t{min-width:0; display:flex; flex-direction:column; align-items:center; gap:1px}
.b-t small{font-size:12.5px; font-weight:500; opacity:.85}
.btn.go{justify-content:space-between; text-align:left; padding:6px 16px 6px 18px}
.btn.go .b-t{align-items:flex-start}
.pict-s{display:grid; place-items:center; flex:none}
.pict-s .ic{width:22px; height:22px}

/* bildirim: düz şerit */
.toast{position:fixed; left:12px; right:12px; top:calc(8px + env(safe-area-inset-top)); z-index:50; max-width:456px;
  margin:0 auto; padding:13px 16px; border-radius:var(--r); background:var(--ink); color:var(--sheet);
  font-size:15px; font-weight:600; line-height:1.35;
  transform:translateY(-140%); opacity:0; visibility:hidden; transition:transform .28s var(--ease), opacity .2s, visibility .2s}
.toast.show{transform:none; opacity:1; visibility:visible}
.toast.warn{background:var(--accent); color:var(--accent-ink); box-shadow:inset 0 0 0 1px var(--accent-edge)}
.jd-sig{padding:24px 16px calc(20px + env(safe-area-inset-bottom)); font-size:12.5px; color:var(--muted); text-align:center; margin-top:auto}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important; transition:none!important}}
"""

# Runs in <head> before first paint: stored light/dark choice + everything derived
# from the accent, as plain hex (no color-mix() on old phones).
#  --accent-ink: white or #141414, whichever contrasts more with the accent; for
#    mid-tones where neither reaches 4.5:1, white or pure black (one always clears 4.58:1).
#  --stamp: the accent as text/line colour (game number, seal ring, pips, focus);
#    darkened on light paper (more for pale accents like ayaz/limon), then pushed
#    toward the ink until it reads at 4.5:1 on the sheet.
#  --accent-edge: border for accent fills that sit too close to the sheet (pale on
#    white, navy on carbon), so the button / picked score keeps a visible edge.
_HEAD_JS = r"""<script>
(function(){
var R=document.documentElement;
try{ if(localStorage.getItem('jamdeck_voter_mode')==='light') R.classList.add('light'); }catch(e){}
function rgb(c){ var m=/^#([0-9a-f]{3,8})$/i.exec((c||'').trim()); if(!m) return null; var h=m[1];
  if(h.length<6) h=h.replace(/./g,'$&$&'); return [0,2,4].map(function(i){ return parseInt(h.substr(i,2),16)/255; }); }
function lum(c){ var v=c.map(function(x){ return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4); });
  return .2126*v[0]+.7152*v[1]+.0722*v[2]; }
function cr(a,b){ return (Math.max(a,b)+.05)/(Math.min(a,b)+.05); }
function mix(a,b,t){ return a.map(function(x,i){ return x*t+b[i]*(1-t); }); }
function hex(c){ return '#'+c.map(function(x){ return ('0'+Math.round(Math.max(0,Math.min(1,x))*255).toString(16)).slice(-2); }).join(''); }
window.jdInk=function(){
  var cs=getComputedStyle(R), a=rgb(cs.getPropertyValue('--accent'));
  if(!a) return; var la=lum(a), dk=lum([20/255,20/255,20/255]);
  var cw=cr(la,1), cd=cr(la,dk), cb=cr(la,0);
  R.style.setProperty('--accent-ink', (cw>=4.5&&cw>=cd) ? '#ffffff' : (cd>=4.5 ? '#141414' : (cw>=cb ? '#ffffff' : '#000000')));
  var light=R.classList.contains('light'), pale=cw<2.2;
  var sheet=light?[1,1,1]:rgb('#1b1d24'), ink=light?rgb('#17181c'):rgb('#eceef2'), ls=lum(sheet);
  var st=light?(pale?mix(a,rgb('#1a1d26'),.45):mix(a,[0,0,0],.88)):a.slice();
  for(var k=0;k<24&&cr(lum(st),ls)<4.5;k++) st=mix(st,ink,.85);
  var P=function(n,v){ R.style.setProperty(n,v); };
  P('--stamp',hex(st));
  P('--rule',hex(mix(a,light?rgb('#c9ccd3'):rgb('#3a3d47'),light?.22:.26)));
  P('--rule-soft',hex(mix(a,light?rgb('#e3e5ea'):rgb('#2a2c34'),light?.10:.12)));
  P('--tint',hex(mix(a,sheet,light?.09:.14)));
  P('--accent-edge',cr(la,ls)<1.6?hex(st):'var(--accent)');
};
jdInk();
})();
</script>"""

_ICONS = r"""<svg class="jd-sprite" width="0" height="0" aria-hidden="true">
  <symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/></symbol>
  <symbol id="i-moon" viewBox="0 0 24 24"><path d="M19 14.5A7.5 7.5 0 0 1 9.5 5 7.5 7.5 0 1 0 19 14.5z"/></symbol>
  <symbol id="i-lock" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="1.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></symbol>
  <symbol id="i-ticket" viewBox="0 0 24 24"><path d="M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4z"/><path d="M14.5 8v1.5M14.5 11.25v1.5M14.5 14.5V16"/></symbol>
  <symbol id="i-ban" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M6.5 6.5l11 11"/></symbol>
  <symbol id="i-users" viewBox="0 0 24 24"><circle cx="9" cy="9" r="3"/><path d="M3.5 19c.8-3 3-4.5 5.5-4.5s4.7 1.5 5.5 4.5"/><path d="M15.5 6.2a3 3 0 0 1 0 5.6M17 14.8c1.7.5 2.9 1.9 3.5 4.2"/></symbol>
  <symbol id="i-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/></symbol>
  <symbol id="i-check" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></symbol>
  <symbol id="i-edit" viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/></symbol>
  <symbol id="i-left" viewBox="0 0 24 24"><path d="M19.5 12h-15M10.5 5.5L4 12l6.5 6.5"/></symbol>
  <symbol id="i-right" viewBox="0 0 24 24"><path d="M4.5 12h15M13.5 5.5L20 12l-6.5 6.5"/></symbol>
  <symbol id="i-chev" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></symbol>
  <symbol id="i-alert" viewBox="0 0 24 24"><path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/></symbol>
</svg>"""

_HEAD = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
         '<meta name="theme-color" id="metaTheme" content="#1b1d24"><title>__LABEL__</title>'
         '<link rel="icon" type="image/png" href="' + _FAVICON + '">'
         '<link rel="preload" href="/fonts/sora-var.woff2" as="font" type="font/woff2" crossorigin>'
         '<link rel="preload" href="/fonts/alfaslab-400.woff2" as="font" type="font/woff2" crossorigin>'
         '<style>' + FONT_FACE_CSS + _BASE_CSS)

# Telefon sayfasının yeni metinleri (Pusula v2). Önce gömülü I18N (frontend/i18n.js "voter")
# okunur; anahtar orada yoksa buradaki 7 dilli yedek kullanılır — i18n.js'e eklenince o geçerli olur.
_VX_JS = r"""
var VX={
 tr:{receipt_title:"Senin pusulan",on_stage_now:"Sahnede artık {no}",go_there:"Ona geç",language:"Dil"},
 en:{receipt_title:"Your ballot",on_stage_now:"Now on stage: {no}",go_there:"Switch",language:"Language"},
 fr:{receipt_title:"Ton bulletin",on_stage_now:"Sur scène : {no}",go_there:"Y aller",language:"Langue"},
 de:{receipt_title:"Dein Stimmzettel",on_stage_now:"Jetzt auf der Bühne: {no}",go_there:"Wechseln",language:"Sprache"},
 es:{receipt_title:"Tu papeleta",on_stage_now:"Ahora en escena: {no}",go_there:"Ir",language:"Idioma"},
 pt:{receipt_title:"Sua cédula",on_stage_now:"Agora no palco: {no}",go_there:"Ir",language:"Idioma"},
 ja:{receipt_title:"あなたの投票用紙",on_stage_now:"今のステージ：{no}",go_there:"移動",language:"言語"}
};
function tx(k){var v=(typeof S!=='undefined'&&S)?S[k]:null; if(v) return v; var d=VX[LANG]||VX.en; return d[k]||VX.en[k]||'';}
function syncLangBtn(){var c=document.getElementById('langCode'),s=document.getElementById('voterLang');
  if(c) c.textContent=String(LANG||'').toUpperCase(); if(s){ s.setAttribute('aria-label',tx('language')); s.title=tx('language'); }}
"""

VOTER_PAGE = _HEAD + r"""
/* ─── oyun koçanı: numara (mühür mürekkebi) + sahnedeki oyunun adı, sayfanın en büyük yazısı ─── */
.game{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:2px 12px;
  padding:14px 16px 16px; border-bottom:2px solid var(--ink)}
.g-no{font:52px/.9 var(--f-num); color:var(--stamp); letter-spacing:-.01em}
.g-meta{display:flex; flex-wrap:wrap; align-items:center; gap:2px 12px; font-size:13px; color:var(--muted); min-width:0}
.live-badge{display:inline-flex; align-items:center; gap:7px; color:var(--ink); font-weight:600}
.live-badge i{width:9px; height:9px; border-radius:50%; background:var(--stamp)}
.live-badge[hidden]{display:none}
.g-name{grid-column:1 / -1; margin-top:8px; font:700 clamp(28px,8vw,34px)/1.1 var(--f-ui); letter-spacing:-.02em; hyphens:manual}
.g-team{grid-column:1 / -1; font-size:14.5px; color:var(--muted); overflow-wrap:anywhere}
.g-team[hidden]{display:none}
.game.flash .g-name,.game.flash .g-no{animation:nameIn .45s var(--ease) both}
.game.flash .g-name{animation-delay:.05s}
@keyframes nameIn{from{opacity:0; transform:translateY(8px)}}

/* ilerleme: n/t + çubuklar */
.prog{display:flex; align-items:center; gap:12px; padding:11px 16px; font-size:13.5px; color:var(--muted)}
.progress{white-space:nowrap}
.progress b{color:var(--ink); font-weight:700}
.steps{display:flex; gap:4px; flex:1; min-width:0}
.steps[hidden]{display:none}
.steps i{flex:1; height:4px; border-radius:2px; background:var(--rule-soft)}
.steps i.ok{background:var(--stamp)}
.steps i.cur{box-shadow:0 0 0 1.5px var(--stamp)}

/* ─── pusula listesi: puanlanan satır mühürlenir, sıradaki açık, kalanlar boş daire ─── */
.pusula{list-style:none}
.pusula > li{border-top:1px solid var(--rule-soft)}
.pusula > li:last-child{border-bottom:1px solid var(--rule-soft)}
.s-row{-webkit-appearance:none; appearance:none; width:100%; min-height:58px; display:flex; align-items:center;
  justify-content:space-between; gap:12px; padding:6px 16px; border:0; background:transparent; font-size:16px; text-align:left}
.s-row:focus-visible{outline-offset:-3px}
.s-name{min-width:0; overflow-wrap:anywhere}
li.bos .s-name{color:var(--muted)}
.picked{--s:42px; width:var(--s); height:var(--s); flex:none; border-radius:50%; border:2.5px solid var(--stamp); color:var(--stamp);
  display:grid; place-items:center; position:relative; transform:rotate(-8deg); font:18px/1 var(--f-num); font-weight:400}
.picked::before{content:""; position:absolute; inset:3px; border-radius:50%; border:1px solid var(--stamp)}
.picked:empty{display:none}
.picked small{position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%)}
.picked.new{animation:basil .32s cubic-bezier(.2,.8,.2,1) both}
@keyframes basil{0%{transform:rotate(-8deg) scale(1.5); opacity:0} 60%{transform:rotate(-8deg) scale(.94); opacity:1} 100%{transform:rotate(-8deg) scale(1)}}
.pend{width:42px; height:42px; flex:none; border-radius:50%; border:1.5px dashed var(--rule); font-size:0; color:transparent; overflow:hidden}
.picked:not(:empty) + .pend{display:none}
/* açık kategori */
.cat-block{display:none}
.pusula > li.cur{background:var(--tint); border-top:2px solid var(--stamp)}
.pusula > li.cur > .s-row{display:none}
.pusula > li.cur > .cat-block{display:block}
.cat-block{padding:14px 16px 16px}
.cat-block.in{animation:catIn .24s var(--ease) both}
@keyframes catIn{from{opacity:0; transform:translateY(var(--dir,8px))}}
.cat-name{font-size:22px; line-height:1.15; min-width:0}
.cat-hint{font-size:13.5px; color:var(--muted); margin:3px 0 12px}
.rating{display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px}
.rating button{-webkit-appearance:none; appearance:none; height:58px; padding:0; display:grid; place-items:center;
  border:1px solid var(--rule); border-radius:var(--r); background:var(--sheet); color:var(--ink);
  font:23px/1 var(--f-num); transition:background-color .12s, border-color .12s, color .12s}
.rating.s5 button{height:66px; font-size:26px}
.rating button:active{transform:translateY(1px)}
/* verilen puana KADAR bütün kutular dolu (yıldız puanlama gibi); .peak = verilen puanın kendisi */
.rating button.selected,.rating button.peak{background:var(--accent); border-color:var(--accent-edge); color:var(--accent-ink)}

/* gönderildi: mühür + tek teşekkür cümlesi, delikli kenarlı "Senin pusulan" makbuzu, bekleyiş.
   Puanlar makbuzda; liste ve ilerleme gizlenir ("Puanlarımı değiştir" listeyi geri açar). */
.done{display:none; padding:20px 16px 18px}
body.is-done .done{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:16px}
body.is-done .prog,body.is-done #sumList{display:none}
body.is-done .status.ok{display:none}
.receipt{grid-column:1 / -1; display:grid; grid-template-columns:minmax(0,1fr) 12px minmax(88px,auto); border:1px solid var(--rule);
  border-radius:var(--r); background:var(--sheet); overflow:hidden}
.rc-l{padding:12px 14px 8px; min-width:0}
.rc-h{font-size:13px; font-weight:600; color:var(--muted); margin-bottom:2px}
.rc-list{list-style:none}
.rc-list li{display:flex; align-items:center; justify-content:space-between; gap:12px; min-height:34px; padding:4px 0;
  border-top:1px dashed var(--rule-soft); font-size:14.5px; line-height:1.25}
.rc-list li:first-child{border-top:0}
.rc-list li span{min-width:0; overflow-wrap:anywhere}
.rc-list b{flex:none; font:20px/1 var(--f-num); font-weight:400}
.rc-list small{font-size:11px; color:var(--muted)}
.perf{background-color:var(--rule-soft); background-image:radial-gradient(circle, var(--sheet) 3px, transparent 3.6px);
  background-size:12px 12px; background-position:center 6px}
.rc-r{background:var(--rule-soft); display:flex; flex-direction:column; align-items:center; justify-content:center; gap:8px; padding:10px 12px; text-align:center}
.rc-no{font:30px/1 var(--f-num)}
.rc-time{font:600 13px/1 var(--f-code); color:var(--muted); white-space:nowrap}   /* 12 saatli dillerde "09:47 PM" kenara yapışmasın */
.rc-time:empty{display:none}
.seal{--s:64px; width:var(--s); height:var(--s); border-radius:50%; display:grid; place-items:center; position:relative;
  transform:rotate(-8deg); background:var(--accent); color:var(--accent-ink); box-shadow:inset 0 0 0 2px var(--accent-edge)}
.seal::before{content:""; position:absolute; inset:5px; border-radius:50%; border:1.5px solid currentColor; opacity:.55}
.seal .ic{width:30px; height:30px; stroke-width:2.6}
body.is-done .seal{animation:basil .32s cubic-bezier(.2,.8,.2,1) both}
.done h2{font-size:24px; line-height:1.15}
.wait{grid-column:1 / -1; display:flex; gap:10px; align-items:flex-start; font-size:14.5px; color:var(--muted); max-width:40ch}
.pulse{width:8px; height:8px; margin-top:7px; border-radius:50%; flex:none; background:var(--stamp); animation:nab 1.6s ease-in-out infinite}
@keyframes nab{50%{opacity:.25}}

/* oyun seçici (birden çok oyun sunulduysa) ve sahnedekine dönüş */
.nav{flex-direction:column; gap:8px; padding:16px 16px 20px}
.nav[hidden]{display:none!important}
.nav-row{display:grid; grid-template-columns:48px minmax(0,1fr) 48px; gap:6px}
.nav-step{-webkit-appearance:none; appearance:none; height:48px; padding:0; display:grid; place-items:center;
  border:1px solid var(--rule); border-radius:var(--r); background:var(--sheet)}
.nav-step:disabled{color:var(--rule); cursor:not-allowed}
.nav-picker{position:relative; min-width:0}
.nav-select{width:100%; height:48px; -webkit-appearance:none; appearance:none; padding:0 38px 0 12px;
  border:1px solid var(--rule); border-radius:var(--r); background:var(--sheet); font-size:14.5px;
  text-overflow:ellipsis; cursor:pointer}
.nav-select option{background:var(--sheet); color:var(--ink)}
.nav-picker .ic{position:absolute; right:12px; top:14px; pointer-events:none; color:var(--muted)}
/* eski oyuna bakarken: nötr bilgi şeridi (vurgu yok; vurgu yalnız alttaki ana düğmede) */
.nav-live{-webkit-appearance:none; appearance:none; display:none; width:calc(100% - 32px); margin:12px 16px 0; align-items:center;
  justify-content:space-between; gap:12px; min-height:48px; padding:6px 12px 6px 14px; border:1px solid var(--rule);
  border-radius:var(--r); background:var(--paper); color:var(--ink); font-size:14.5px; text-align:left}
.nl-t{flex:1; min-width:0; color:var(--muted); overflow-wrap:anywhere}
.nl-go{flex:none; display:flex; align-items:center; gap:4px; font-weight:650; white-space:nowrap}
.nl-go .ic{width:18px; height:18px}
body[data-state="vote"] .nav-live:not([hidden]){display:flex}

/* alt eylem şeridi: başparmağın altında, tek birincil düğme */
.actionbar{position:sticky; bottom:0; z-index:5; margin-top:auto; background:var(--sheet); border-top:1px solid var(--rule);
  padding:12px max(16px, env(safe-area-inset-right)) calc(12px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left))}
.ab-row{display:flex; align-items:center; gap:12px}
.ab-row > .btn{flex:1 1 0}
/* geri: yalnız ikon, 44×44; ana düğmeden 12 px uzakta (yanlış dokunma olmasın) */
.ab-row > #prevCatBtn{flex:0 0 44px; width:44px; height:44px; min-height:44px; padding:0}
#prevCatBtn:disabled{opacity:.4}
#submitBtn{justify-content:center}
#submitBtn:disabled:not(.voted){background:var(--rule-soft); color:var(--ink); border:1px dashed var(--rule); font-weight:700}
#submitBtn.voted{background:var(--sheet); color:var(--ok); border-color:var(--ok); cursor:default}
.status{font-size:13.5px; font-weight:600; margin:-2px 0 10px; color:var(--muted); text-align:center}
.status:empty{display:none}
.status.ok{color:var(--ok)}
.status.err{color:var(--bad)}

/* kaydırınca: üstte ince koçan (numara + ad + ilerleme) */
.mini{position:fixed; left:0; right:0; top:0; z-index:20; display:flex; align-items:center; gap:12px; max-width:480px; margin:0 auto;
  padding:calc(8px + env(safe-area-inset-top)) 16px 8px; background:var(--sheet); border-bottom:2px solid var(--ink);
  transform:translateY(-105%); transition:transform .24s var(--ease)}
.mini .m-no{font:24px/1 var(--f-num); color:var(--stamp)}
.mini .m-name{flex:1; min-width:0; font-size:16px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.mini .m-prog{font-size:14px; font-weight:700}
body.scrolled[data-state="vote"] .mini{transform:none}

/* ─── kapı + durum ekranları: sade not; başlık, açıklama, tek eylem ─── */
.note{padding:32px 20px 24px; display:flex; flex-direction:column; align-items:flex-start; gap:14px}
.note h1{font-size:26px; line-height:1.15}
.note p.sub{font-size:15.5px; color:var(--muted); max-width:40ch; margin-top:-6px}
.big-ic{width:64px; height:64px; border-radius:50%; display:grid; place-items:center; background:var(--rule-soft); color:var(--muted)}
.big-ic .ic{width:30px; height:30px}
#gate .big-ic{display:none}
.panel{display:flex; flex-direction:column; gap:14px; width:100%}
.gate-input{width:100%; height:60px; padding:0 14px; border:1.5px solid var(--rule); border-radius:var(--r);
  background:var(--sheet); font:700 30px/1 var(--f-code); letter-spacing:.18em; text-align:center; text-transform:uppercase;
  caret-color:var(--stamp); transition:border-color .12s}
.gate-input.is-name{font:400 19px/1.2 var(--f-ui); letter-spacing:-.005em; text-transform:none; text-align:left}
.gate-input::placeholder{color:var(--muted); opacity:1}
.gate-input:focus{outline:none; border-color:var(--ink); box-shadow:0 0 0 3px var(--tint), inset 0 -3px 0 var(--stamp)}
.gate-err{display:flex; align-items:flex-start; gap:8px; color:var(--bad); font-size:14.5px; font-weight:500}
.gate-err:empty{display:none}
.gate-err::before{content:""; flex:none; width:18px; height:18px; margin-top:1px; background:currentColor;
  -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2' stroke-linejoin='round'%3E%3Cpath d='M12 4l9 16H3z'/%3E%3Cpath d='M12 10v4M12 17v.5'/%3E%3C/svg%3E") center/contain no-repeat;
  mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2' stroke-linejoin='round'%3E%3Cpath d='M12 4l9 16H3z'/%3E%3Cpath d='M12 10v4M12 17v.5'/%3E%3C/svg%3E") center/contain no-repeat}
.gate-input[aria-invalid="true"]{border-color:var(--bad)}
#gateBtn{justify-content:center}
#gateBtn:disabled{opacity:.6}
.note .wait{margin-top:2px}

.dbg{text-align:center; font-size:11px; color:var(--muted); padding:8px 16px; word-break:break-all; display:none}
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
body[data-state="waiting"] #waitMsg{display:flex}
@media (max-height:700px){.done{padding-top:16px; gap:12px 16px} .rc-list li{min-height:30px; padding:3px 0}}
@media (max-width:350px){.rating{gap:6px} .g-no{font-size:44px} .btn{font-size:15px}}
:lang(ja) .g-name{font-size:clamp(26px,7.4vw,31px); letter-spacing:0}
:lang(ja) .note h1{font-size:23px}
</style>""" + _HEAD_JS + r"""</head><body data-state="waiting">
""" + _ICONS + r"""
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<div class="mini" id="mini" aria-hidden="true"><span class="m-no" id="miniNo"></span><span class="m-name" id="miniName"></span><span class="m-prog" id="miniProg"></span></div>

<div class="wrap">
  <header class="top">
    __LOGO__<span class="jam-mark" id="jamMark" aria-hidden="true"></span>
    <span class="who"><b id="jamName">__JAM__</b><span class="dot" aria-hidden="true">·</span><span id="grpLabel">__LABEL__</span><span class="sr" id="vWord"></span></span>
    <label class="lang"><span class="lang-code" id="langCode" aria-hidden="true"></span><select class="lang-sel" id="voterLang" aria-label="Language"></select></label>
    <button class="iconbtn" id="modeBtn" type="button"><svg class="ic"><use id="modeIc" href="#i-sun"/></svg></button>
  </header>

  <section class="note" id="gate">
    <span class="big-ic" aria-hidden="true"><svg class="ic"><use id="gateIc" href="#i-lock"/></svg></span>
    <h1 id="gateTitle"></h1>
    <p class="sub" id="gateSub"></p>
    <div class="panel">
      <input class="gate-input" id="gateInput" type="text" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" enterkeyhint="go" aria-describedby="gateSub gateErr">
      <p class="gate-err" id="gateErr" role="alert"></p>
      <button class="btn primary" id="gateBtn" type="button"><span class="b-t"><span id="gateBtnTxt"></span></span></button>
    </div>
  </section>

  <section class="note" id="disabledMsg">
    <span class="big-ic" aria-hidden="true"><svg class="ic"><use id="disabledIc" href="#i-lock"/></svg></span>
    <h1 id="disabledTitle"></h1>
    <p class="sub" id="disabledSub"></p>
  </section>

  <section class="note" id="waitMsg">
    <span class="big-ic" aria-hidden="true"><svg class="ic"><use href="#i-clock"/></svg></span>
    <h1 id="waitTitle"></h1>
    <p class="wait"><span class="pulse" aria-hidden="true"></span><span id="waitSub"></span></p>
  </section>

  <section class="game" id="hero">
    <span class="g-no" id="gNo" aria-hidden="true"></span>
    <p class="g-meta"><span class="live-badge" id="liveBadge" hidden><i></i><span id="liveTxt"></span></span></p>
    <h1 class="g-name" id="gName"></h1>
    <p class="g-team" id="gTeam" hidden></p>
  </section>

  <button class="nav-live" id="nextBtn" type="button" hidden><span class="nl-t" id="nlTxt"></span><span class="nl-go"><span id="nlGo"></span><svg class="ic"><use href="#i-right"/></svg></span></button>

  <main id="ratingArea">
    <div class="prog"><span class="progress" id="heroProg"></span><span class="steps" id="steps" aria-hidden="true"></span></div>
    <div class="done" id="doneView">
      <span class="seal" aria-hidden="true"><svg class="ic"><use href="#i-check"/></svg></span>
      <h2 id="doneTitle"></h2>
      <div class="receipt" id="receipt">
        <div class="rc-l"><p class="rc-h" id="rcTitle"></p><ol class="rc-list" id="rcList"></ol></div>
        <span class="perf" aria-hidden="true"></span>
        <p class="rc-r" id="rcStub"><span class="rc-no" id="rcNo"></span><span class="rc-time" id="rcTime"></span></p>
      </div>
      <p class="wait"><span class="pulse" aria-hidden="true"></span><span id="doneSub"></span></p>
    </div>
    <ol class="pusula" id="sumList"></ol>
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
      <button class="btn" id="prevCatBtn" type="button"><svg class="ic"><use href="#i-left"/></svg></button>
      <button class="btn primary go" id="nextCatBtn" type="button"><span class="b-t"><small id="nextCatSmall"></small><span id="nextCatName"></span></span><span class="pict-s"><svg class="ic"><use href="#i-right"/></svg></span></button>
      <button class="btn primary" id="submitBtn" type="button" disabled></button>
      <button class="btn" id="editBtn" type="button" hidden></button>
    </div>
  </div>
</div>
<script>
/*__I18N__*/
""" + _VX_JS + r"""
if(location.search.indexOf('debug')>=0) document.body.classList.add('debug');
/* tarayıcı çubuğu rengi = zemin */
function syncMetaTheme(){
  var m=document.getElementById('metaTheme');if(!m)return;
  var bg=getComputedStyle(document.documentElement).getPropertyValue('--ground').trim();
  if(bg)m.content=bg;
}
function txt(s){return String(s==null?'':s);}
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
// cihaz kimliği oy/erişim yetkisini taşır: tahmin edilemez olmalı (Math.random değil)
function newVoterId(){try{const b=new Uint8Array(12);crypto.getRandomValues(b);
  return 'v_'+Array.from(b,x=>('0'+x.toString(16)).slice(-2)).join('');}
  catch(e){return 'v_'+Math.random().toString(36).slice(2,11)+Date.now().toString(36);}}
if(!voterId||!/^[A-Za-z0-9_.:-]{1,128}$/.test(voterId)){voterId=newVoterId();localStorage.setItem('jamdeck_voter',voterId);}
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
/* oyun numarası: sunucu Sunum programındaki sıra numarasını (no) gönderir; yoksa açılış sırası */
function gno(g,i){return pad2(g&&g.no?g.no:i+1);}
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
  const pcb=document.getElementById('prevCatBtn'); pcb.setAttribute('aria-label',S.back); pcb.title=S.back;
  document.getElementById('rcTitle').textContent=tx('receipt_title');
  syncLangBtn();
  document.getElementById('doneTitle').textContent=S.thanks;
  document.getElementById('doneSub').textContent=S.wait_next;
  document.getElementById('sumList').setAttribute('aria-label',S.your_scores);
  const hint=(S.scale_hint||'').replace('{max}',SCALE);
  document.querySelectorAll('#sumList .cat-hint').forEach(function(p){p.textContent=hint;});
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
  btn.disabled=true;err.textContent='';inp.removeAttribute('aria-invalid');
  try{
    const body={t:TOKEN,voter:voterId};
    if(access==='pin')body.pin=val;else if(access==='names')body.name=val;else body.code=val;
    // geçici kopmada (zaman aşımı / 502) seçmene hata göstermeden yeniden dene: istek idempotent
    // (aynı cihaz aynı kodu/ismi yeniden gönderirse sunucu yine "ok" der)
    let data=null;
    for(let n=0;n<3&&!data;n++){
      try{
        const resp=await tfetch('/api/access',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)},NET_T);
        if(resp.status>=500) throw new Error('http '+resp.status);
        data=await resp.json();
      }catch(e){ if(n===2) throw e; await new Promise(function(r){setTimeout(r,[600,1500][n]*(0.8+Math.random()*0.4));}); }
    }
    if(data.ok){authed=true;document.getElementById('gate').dataset.mode='';renderGame();fetchCurrent();}
    else{err.textContent=accessErr(data.error);inp.setAttribute('aria-invalid','true');}
  }catch(e){err.textContent=S.err_conn;}
  btn.disabled=false;
}
function catsKey(list){return list.map(c=>c.id).join(',');}
function allSelected(){return cats.length>0&&cats.every(c=>selected[c.id]!=null);}
function showToast(msg,kind){
  const t=document.getElementById('toast');
  t.textContent=txt(msg);t.className='toast'+(kind?(' '+kind):'');
  void t.offsetWidth;t.classList.add('show');
  if(toastTimer)clearTimeout(toastTimer);
  toastTimer=setTimeout(function(){t.classList.remove('show');},3400);
}
function flashCard(){const h=document.getElementById('hero');h.classList.remove('flash');void h.offsetWidth;h.classList.add('flash');}
function fillBtn(b,small,main,icon){
  b.innerHTML='<svg class="ic"><use href="#i-'+icon+'"/></svg><span class="b-t"><span></span>'+(small?'<small></small>':'')+'</span>';
  if(small) b.querySelector('small').textContent=small;
  b.querySelector('.b-t > span').textContent=main;
}
function updateSubmit(){
  const b=document.getElementById('submitBtn');
  if(submitted){b.disabled=true;b.classList.add('voted');fillBtn(b,'',txt(S.submitted),'check');}
  else{b.classList.remove('voted');b.disabled=!allSelected();
    const g=displayed(), again=!!(g&&votedScores[g.id]);
    fillBtn(b,allSelected()?S.all_rated:ratedText(),again?S.update:S.submit,'check');}
  layoutVote();
}
/* pusula listesi: açık kategori (li.cur), mühürlü / boş satırlar, adım çubuğu, alt düğmeler */
function layoutVote(){
  const n=cats.length, done=submitted&&!editing;
  document.body.classList.toggle('is-done',done);
  if(curCat>=n) curCat=Math.max(0,n-1);
  document.querySelectorAll('#sumList .cat-block').forEach(function(b,i){b.classList.toggle('cur',i===curCat);});
  const st=document.getElementById('steps'); if(!st) return;
  st.hidden=(n<=1);
  st.innerHTML=cats.map(function(c,i){return '<i class="'+(selected[c.id]!=null?'ok':'')+(!done&&i===curCat?' cur':'')+'"></i>';}).join('');
  document.querySelectorAll('#sumList li').forEach(function(li,i){ const c=cats[i]; if(!c) return;
    li.classList.toggle('cur',!done&&i===curCat); li.classList.toggle('bos',selected[c.id]==null); });
  const pv=document.getElementById('prevCatBtn'),nx=document.getElementById('nextCatBtn');
  const sb=document.getElementById('submitBtn'),ed=document.getElementById('editBtn');
  const missing=cats.findIndex(function(c){return selected[c.id]==null;});
  pv.hidden=done||n<=1; pv.disabled=(curCat<=0);
  if(done) fillReceipt();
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
/* "Senin pusulan" makbuzu: her kategori + puan; koçanda oyun no + oy saati */
function fillReceipt(){
  const g=displayed(), ol=document.getElementById('rcList'); if(!ol) return;
  ol.innerHTML='';
  cats.forEach(function(c){ if(selected[c.id]==null) return;
    const li=document.createElement('li'), nm=document.createElement('span'), v=document.createElement('b');
    nm.textContent=catName(c); v.textContent=selected[c.id];
    const sm=document.createElement('small'); sm.className='sr'; sm.textContent='/'+SCALE; v.appendChild(sm);
    li.appendChild(nm); li.appendChild(v); ol.appendChild(li); });
  const no=document.getElementById('rcNo'), tm=document.getElementById('rcTime');
  no.textContent=gno(games[idx],idx); no.setAttribute('title',(S.game_word||'')+' '+gno(games[idx],idx));
  let t=''; const ts=g&&votedAt[g.id];
  if(ts){ try{ t=new Date(ts).toLocaleTimeString(LANG,{hour:'2-digit',minute:'2-digit'}); }catch(e){
    const d=new Date(ts); t=pad2(d.getHours())+':'+pad2(d.getMinutes()); } }
  tm.textContent=t;
}
function goCat(i){
  if(i<0||i>=cats.length) return;
  const dir=i>curCat?'8px':'-8px'; curCat=i; layoutVote();
  const blk=document.querySelectorAll('#sumList .cat-block')[i];
  if(blk){ blk.style.setProperty('--dir',dir); blk.classList.remove('in'); void blk.offsetWidth; blk.classList.add('in'); }
  // açık kategori ekranda kalsın: üstte ince koçanın, altta eylem şeridinin arkasına düşmesin
  const li=blk&&blk.parentNode, bar=document.querySelector('.actionbar');
  if(li){ const r=li.getBoundingClientRect(), bottom=window.innerHeight-(bar?bar.offsetHeight:0);
    if(r.top<56) window.scrollTo({top:window.scrollY+r.top-64});
    else if(r.bottom>bottom) window.scrollTo({top:window.scrollY+Math.min(r.top-64,r.bottom-bottom+8)}); }
}
function resetSelection(){
  submitted=false;selected={};curCat=0;editing=false;
  document.querySelectorAll('#sumList .rating button').forEach(function(b){b.classList.remove('selected','peak');b.setAttribute('aria-pressed','false');});
  document.querySelectorAll('#sumList .picked').forEach(function(p){p.textContent='';p.classList.remove('new');});
  updateSubmit();updateProgress();
}
function displayed(){return (idx>=0&&idx<games.length)?games[idx]:null;}
function showPicked(cid,v,stampIt){
  const p=document.querySelector('#sumList li[data-cid="'+cid+'"] .picked'); if(!p) return;
  p.innerHTML=''; p.appendChild(document.createTextNode(v));
  const sm=document.createElement('small'); sm.textContent='/'+SCALE; p.appendChild(sm);
  // mühür basılır: satır görününce (sıradaki kategoriye geçince) bir kez oynar
  p.classList.remove('new'); if(stampIt){ void p.offsetWidth; p.classList.add('new'); }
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
  const sum=document.getElementById('sumList');sum.innerHTML='';
  const hint=(S.scale_hint||'').replace('{max}',SCALE);
  list.forEach(function(c,ci){
    const nm=catName(c);
    const block=document.createElement('div');block.className='cat-block';block.dataset.cid=c.id;
    // "3 / 5" yazılmaz: ilerleme çubukları zaten söylüyor
    const name=document.createElement('h2');name.className='cat-name';name.textContent=nm;
    const hp=document.createElement('p');hp.className='cat-hint';hp.textContent=hint;
    const row=document.createElement('div');row.className='rating'+(SCALE<=5?' s5':'');row.setAttribute('role','group');row.setAttribute('aria-label',nm);
    for(let i=1;i<=SCALE;i++){
      const btn=document.createElement('button');btn.type='button';btn.textContent=i;btn.dataset.score=i;
      btn.setAttribute('aria-pressed','false');
      btn.addEventListener('click',function(){
        const v=parseInt(this.dataset.score);
        markRow(row,v);
        selected[c.id]=v;
        showPicked(c.id,v,true);
        if(submitted)submitted=false;updateSubmit();updateProgress();
      });
      row.appendChild(btn);
    }
    block.appendChild(name);block.appendChild(hp);block.appendChild(row);
    // pusula satırı: kapalıyken ad + mühür (ya da boş daire); açıkken yerine kategori bloğu
    const li=document.createElement('li');li.dataset.cid=c.id;li.className='bos';
    const sb=document.createElement('button');sb.type='button';sb.className='s-row';
    const sn=document.createElement('span');sn.className='s-name';sn.textContent=nm;
    const pk=document.createElement('b');pk.className='picked';
    const pe=document.createElement('span');pe.className='pend';pe.textContent=S.pending;
    sb.appendChild(sn);sb.appendChild(pk);sb.appendChild(pe);
    sb.addEventListener('click',function(){ if(submitted&&!editing){editing=true;} goCat(ci); });
    li.appendChild(sb);li.appendChild(block);sum.appendChild(li);
  });
  updateSubmit();updateProgress();
}
const VOTED_KEY='jamdeck_voted_'+TOKEN;
let votedScores={};
try{ votedScores=JSON.parse(localStorage.getItem(VOTED_KEY)||'{}')||{}; }catch(e){ votedScores={}; }
const VOTED_TS_KEY='jamdeck_voted_ts_'+TOKEN;
let votedAt={};
try{ votedAt=JSON.parse(localStorage.getItem(VOTED_TS_KEY)||'{}')||{}; }catch(e){ votedAt={}; }
function persistVoted(){
  try{ localStorage.setItem(VOTED_KEY,JSON.stringify(votedScores)); localStorage.setItem(VOTED_TS_KEY,JSON.stringify(votedAt)); }catch(e){}
}
function saveVoted(gid,scores){
  votedScores[gid]=Object.assign({},scores);
  votedAt[gid]=Date.now();
  persistVoted();
}
/* sunucunun KABUL ettiği son puanlar (oyun → puanlar). Kuyruktaki oy kalıcı olarak reddedilirse
   (bağlantı koptu, bu arada oylama kapandı vb.) yerel kayıt buna geri döner: telefon sayılmayan oyu
   "kaydedildi" diye göstermez. */
const ACKED_KEY='jamdeck_acked_'+TOKEN;
let ackedScores={};
try{ ackedScores=JSON.parse(localStorage.getItem(ACKED_KEY)||'{}')||{}; }catch(e){ ackedScores={}; }
function saveAcked(gid,scores){ ackedScores[gid]=Object.assign({},scores); try{ localStorage.setItem(ACKED_KEY,JSON.stringify(ackedScores)); }catch(e){} }
function revertVoted(gid){
  if(ackedScores[gid]) votedScores[gid]=Object.assign({},ackedScores[gid]);
  else { delete votedScores[gid]; delete votedAt[gid]; }
  persistVoted();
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
      const mark=(votedScores[g.id]?(' · '+(S.submitted||'')):'')+liveTag;
      opt.textContent=gno(g,i)+' · '+g.name+mark;
      if(i===idx) opt.selected=true;
      sel.appendChild(opt);
    });
  }
  const showNext=(idx>=0&&idx<games.length-1);
  if(nx){nx.hidden=!showNext;
    if(showNext){
      document.getElementById('nlTxt').textContent=tx('on_stage_now').replace('{no}',gno(games[games.length-1],games.length-1));
      document.getElementById('nlGo').textContent=tx('go_there');
      nx.setAttribute('aria-label',tx('on_stage_now').replace('{no}',gno(games[games.length-1],games.length-1)+' · '+(games[games.length-1].name||''))+' · '+tx('go_there'));
    }}
}
function setDisabledMsg(title,sub,icon){
  document.getElementById('disabledTitle').textContent=title;
  document.getElementById('disabledSub').textContent=sub;
  document.getElementById('disabledIc').setAttribute('href',icon||'#i-ban');
}
function renderGame(){
  const gate=document.getElementById('gate');
  if(groupId){ const gl=localGrpLabel(groupId,groupLabel); if(gl) document.getElementById('grpLabel').textContent=gl; }
  if(!enabled){setState('closed');setDisabledMsg(S.closed_title,S.closed_sub,'#i-lock');return;}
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
    const no=gno(g,idx);
    document.getElementById('gNo').textContent=no;
    document.getElementById('gName').textContent=g.name;
    const tm=document.getElementById('gTeam'); tm.textContent=g.team?String(g.team):''; tm.hidden=!g.team;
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
  // jam işareti: adın ilk iki kelimesinin baş harfleri
  var jm=document.getElementById('jamMark'), jn=(document.getElementById('jamName').textContent||'').trim();
  if(jm&&jn){ jm.textContent=jn.split(/\s+/).filter(function(x){return x&&!/^[-–—·|&:,.!?()"']/.test(x);}).slice(0,2)
    .map(function(x){return x.charAt(0);}).join('').toLocaleUpperCase(LANG); }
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
// ===== AĞ DAYANIKLILIĞI =====
// Salon Wi-Fi'si / mobil veri / tünel ara sıra bir isteği YUTAR: yanıt ne gelir ne hata verir.
// Zaman aşımı olmadan o istek tarayıcının kendi sınırına (30-120 sn) kadar asılı kalır ve bu sürede
// ne oy gönderilir ne ekran güncellenir → seçmen "bağlantı koptu" sanır. NET_T sonra istek iptal
// edilir ve yeniden denenir (oy ve erişim istekleri idempotent: yeniden göndermek güvenli).
let NET_T=8000;
function tfetch(url,opts,ms){
  opts=opts||{};
  if(typeof AbortController==='undefined') return fetch(url,opts);
  const ac=new AbortController();
  setTimeout(function(){ try{ac.abort();}catch(e){} },ms);   // gövde okunurken de geçerli; biten istekte etkisiz
  opts.signal=ac.signal;
  return fetch(url,opts);
}
const OUTBOX_KEY='jamdeck_outbox_'+TOKEN;
let outbox={};
try{ outbox=JSON.parse(localStorage.getItem(OUTBOX_KEY)||'{}')||{}; }catch(e){ outbox={}; }
function saveOutbox(){ try{ localStorage.setItem(OUTBOX_KEY,JSON.stringify(outbox)); }catch(e){} }
function pendingCount(){ return Object.keys(outbox).length; }
function setStatus(msg,cls){ const st=document.getElementById('status'); if(st){ st.textContent=txt(msg); st.className='status'+(cls?(' '+cls):''); } }
let _lostVote=false;   // son kuyruk turunda kalıcı olarak reddedilen oy var mı
function reflectDelivery(){
  if(_lostVote){ setStatus(S.vote_lost||S.err_generic,'err'); return; }
  if(pendingCount()>0){ setStatus(S.vote_sending||'gönderiliyor…',''); }
  else { setStatus(S.vote_saved,'ok'); setTimeout(function(){ if(pendingCount()===0) setStatus('',''); },3000); }
}
function enqueueVote(game_id,scores){
  saveVoted(game_id,scores);
  outbox[game_id]={scores:scores,ts:Date.now()};
  saveOutbox(); _lostVote=false; _quick=0;
  updateNav();
  setStatus(S.vote_sending||'gönderiliyor…','');
  flushOutbox();   // hemen dene
}
let _flushing=false, _quick=0, _quickT=null;
async function flushOutbox(){
  if(_flushing||pendingCount()===0) return; _flushing=true;
  try{
    for(const gid of Object.keys(outbox)){
      const item=outbox[gid];
      try{
        const resp=await tfetch('/api/vote',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({t:TOKEN,game_id:gid,scores:item.scores,voter:voterId})},NET_T);
        if(resp.status===200){ saveAcked(gid,item.scores); delete outbox[gid]; saveOutbox(); continue; }
        // KALICI ret (full/need_access/unknown_game…) → kuyruktan düş; sonsuz denenmesin
        let err=''; try{ err=(await resp.json()).error||''; }catch(e){}
        if(['closed','full','need_access','unknown_game','group disabled','invalid token','missing token','invalid score','no valid scores','missing fields','invalid json','bad_voter'].indexOf(err)>=0){
          delete outbox[gid]; saveOutbox();
          // sayılmadı: "Oy kaydedildi" deme, pusulayı sunucunun kabul ettiği son hâle döndür
          revertVoted(gid); _lostVote=true;
          const g=displayed();
          if(g&&g.id===gid){ editing=false; submitted=!!votedScores[gid]; applySelectionFor(g); updateSubmit(); updateProgress(); }
          updateNav();
        }
        // 429/5xx/diğer GEÇİCİ → bırak, sonraki turda yeniden denenir
      }catch(e){ /* ağ hatası / 502 → bırak, yeniden denenir */ }
    }
  } finally { _flushing=false; reflectDelivery();
    // ilk iki başarısızlıkta 3 sn'lik turu beklemeden hemen yeniden dene (kısa kopmalar fark edilmesin);
    // sonrası 3 sn'lik arka plan turuna kalır → sunucu zorlanırken istek yağdırılmaz
    if(pendingCount()===0){ _quick=0; }
    else if(_quick<2){ clearTimeout(_quickT); _quickT=setTimeout(flushOutbox,[700,1500][_quick++]*(0.8+Math.random()*0.4)); }
  }
}
// arka plan: bekleyen oy varsa başarılı olana dek her 3 sn'de bir yeniden dene
setInterval(function(){ flushOutbox(); },3000);
window.addEventListener('online',flushOutbox);   // ağ geri gelince hemen dene
let _curEtag=null, _pollMs=__POLL_MS__, _polling=false, _pollAgain=false, _pollFail=0;
// tek uçuş: aynı anda iki yoklama yanıtı ekranı yarıştırmasın; uçuş sırasında gelen istek, biten
// yoklamanın hemen ardından bir kez daha çalıştırılır (ör. kod girildikten sonraki tazeleme)
async function fetchCurrent(){
  if(_polling){ _pollAgain=true; return; }
  _polling=true;
  try{ await fetchCurrentOnce(); }
  finally{ _polling=false; if(_pollAgain){ _pollAgain=false; fetchCurrent(); } }
}
async function fetchCurrentOnce(){
  const dbg=document.getElementById('dbg');
  try{
    const resp=await tfetch('/api/current?t='+TOKEN+'&voter='+encodeURIComponent(voterId),
      {cache:'no-store', headers:_curEtag?{'If-None-Match':_curEtag}:{}},NET_T);
    if(resp.status>=500||resp.status===429) throw new Error('http '+resp.status);
    _pollFail=0;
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
    enabled=data.enabled&&!data.closed;   /* sonuçlandırıldı → oylama kapalı ekranı */
    groupLabel=data.label||'';groupId=data.group||'';currentId=data.current!=null?data.current:null;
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
  }catch(e){_pollFail++;if(dbg)dbg.textContent=S.status_label+': '+S.err_conn+' — '+e;}
}
// DİNAMİK poll: sabit aralık yerine her seferinde sunucunun önerdiği (X-Poll-Ms) süre
// kadar bekleyip tekrar sor. Az kişi → hızlı, çok kişi → seyrek (funnel yükü sabit kalır).
// ±%20 rastgele: yüzlerce telefon aynı anda sunucuya yığılmasın (dalgalar dağılır)
// Başarısız yoklamadan sonra YALNIZ ilk deneme hızlıdır (~1,2 sn): tek kayıp istek sıradaki oyunun
// telefona geç düşmesine yol açmaz. Üst üste hatada normal aralığa dönülür (zorlanan sunucuya yük binmez).
function pollDelay(){ const d=_pollMs*(0.8+Math.random()*0.4); return _pollFail===1?Math.min(d,1200*(0.8+Math.random()*0.4)):d; }
(function loopPoll(){ fetchCurrent().finally(function(){ setTimeout(loopPoll, pollDelay()); }); })();
// Telefon kilitlenince / başka uygulamaya geçilince tarayıcı zamanlayıcıları dondurur. Geri dönüldüğünde
// bir sonraki tur beklenmez: hemen yoklanır ve bekleyen oy gönderilir.
let _lastWake=0;
function wake(){ const n=Date.now(); if(n-_lastWake<1500) return; _lastWake=n; _quick=0; fetchCurrent(); flushOutbox(); }
document.addEventListener('visibilitychange',function(){ if(!document.hidden) wake(); });
window.addEventListener('pageshow',function(e){ if(e.persisted) wake(); });
window.addEventListener('online',wake);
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
document.getElementById('sumList').addEventListener('animationend',function(e){if(e.target.classList.contains('picked'))e.target.classList.remove('new');});
</script></body></html>
"""


# ─────────────────────────────────────────────────────────────────────────────
# KOD PANOSU (/k/<token>): gruba tek link paylaşılır; herkes panodan boş bir
# kod seçer. Kullanılan kod poll ile HERKESTE anında "kullanıldı"ya düşer →
# "hangi kod boş?" karmaşası biter. Oy sayfasıyla aynı Pusula dili.
# Placeholder'lar: __LABEL__ / __JAM__ / __POLL_MS__ / /*__THEME__*/ (f-string DEĞİL).
# ─────────────────────────────────────────────────────────────────────────────

CODES_PAGE = _HEAD + r"""
.c-band{display:flex; align-items:flex-end; justify-content:space-between; gap:16px; padding:24px 16px 16px; border-bottom:2px solid var(--ink)}
.c-band h1{font-size:26px; line-height:1.12; min-width:0}
.free{text-align:right; white-space:nowrap; font-size:13.5px; color:var(--muted)}
.free b{display:block; font:52px/.9 var(--f-num); color:var(--stamp); font-weight:400}
.c-body{padding:16px 16px 8px; display:flex; flex-direction:column; gap:14px}
.hint{font-size:15px; color:var(--muted); max-width:42ch}
.hint b{color:var(--ink); font-weight:650}
.meter{font-size:14px; color:var(--muted); padding-bottom:10px; border-bottom:1px solid var(--rule-soft)}
.meter b{font:20px/1 var(--f-num); color:var(--ink); font-weight:400}
.grid{display:grid; grid-template-columns:repeat(auto-fill,minmax(130px,1fr)); gap:8px}
.code{-webkit-appearance:none; appearance:none; min-height:84px; padding:10px 8px; display:flex; flex-direction:column;
  align-items:center; justify-content:center; gap:6px; border:1px solid var(--rule); border-radius:var(--r);
  background:var(--sheet); text-align:center; user-select:none; -webkit-user-select:none; transition:border-color .12s}
.code:active{transform:translateY(1px); border-color:var(--stamp)}
.code .cv{font:700 30px/.95 var(--f-code); letter-spacing:.06em}
.code .st{font-size:12.5px; color:var(--muted)}
.code.used{background:var(--rule-soft); border-style:dashed; color:var(--muted); cursor:default}
.code.used .cv{text-decoration:line-through; text-decoration-thickness:2px}
.empty{grid-column:1 / -1; padding:18px 0; color:var(--muted); font-size:15px}
.c-foot{position:sticky; bottom:0; margin-top:auto; background:var(--sheet); border-top:1px solid var(--rule);
  padding:12px max(16px, env(safe-area-inset-right)) calc(12px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left))}
.c-foot .btn{width:100%}
</style>""" + _HEAD_JS + r"""</head><body>
""" + _ICONS + r"""
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<div class="wrap">
  <header class="top">
    <span class="who" id="grpName"><b>__JAM__</b><span class="dot" aria-hidden="true">·</span><span id="grpLabel">__LABEL__</span><span class="dot" aria-hidden="true">·</span><span id="codesWord"></span></span>
    <label class="lang"><span class="lang-code" id="langCode" aria-hidden="true"></span><select class="lang-sel" id="voterLang" aria-label="Language"></select></label>
  </header>
  <section class="c-band">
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
""" + _VX_JS + r"""
(function(){var m=document.getElementById('metaTheme'),bg=getComputedStyle(document.documentElement).getPropertyValue('--ground').trim();if(m&&bg)m.content=bg;})();
var TOKEN=location.pathname.split('/k/')[1]||'';   // pano token'ı (yalnız /api/codes)
document.getElementById('goVote').href='/v/__VTOKEN__';   // seçmen bağlantısı (sunucu yerleştirir)
var lastSig='', lastData=null;
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function freeHtml(n){return '<b>'+n+'</b>'+esc(S.free);}
function applyStaticI18n(){
  document.getElementById('codesWord').textContent=S.codes_word;
  document.title=document.getElementById('grpLabel').textContent+' '+S.codes_page_title;
  document.getElementById('codesH1').textContent=S.codes_h1;
  document.getElementById('codesHint').innerHTML=esc(S.codes_hint_a)+'<b>'+esc(S.codes_hint_b)+'</b>'+esc(S.codes_hint_c);
  document.getElementById('goVoteTxt').textContent=S.go_vote;
  syncLangBtn();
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
# aynı Pusula dilinde kısa bir sayfa (HTTP 404). Placeholder'lar: __JAM__ / /*__THEME__*/ / /*__I18N__*/.
INVALID_PAGE = _HEAD + r"""
.note{padding:32px 20px 24px; display:flex; flex-direction:column; align-items:flex-start; gap:14px}
.note h1{font-size:26px; line-height:1.15}
.note p{font-size:15.5px; color:var(--muted); max-width:40ch; margin-top:-6px}
.big-ic{width:64px; height:64px; border-radius:50%; display:grid; place-items:center; background:var(--rule-soft); color:var(--muted)}
.big-ic .ic{width:30px; height:30px}
</style>""" + _HEAD_JS + r"""</head><body>
""" + _ICONS + r"""
<div class="wrap">
  <header class="top"><span class="who"><b>__JAM__</b></span></header>
  <section class="note"><span class="big-ic" aria-hidden="true"><svg class="ic"><use href="#i-ban"/></svg></span><h1 id="t"></h1><p id="s"></p></section>
  <footer class="jd-sig">JamDeck</footer>
</div>
<script>
/*__I18N__*/
document.documentElement.setAttribute('lang',LANG);
document.title=S.token_invalid_title;
document.getElementById('t').textContent=S.token_invalid_title;
document.getElementById('s').textContent=S.token_invalid_sub;
</script></body></html>"""


# Tek QR'ın açtığı rol menüsü (/j/<token>): açık gruplar numaralı satırlar halinde; dokununca
# o grubun oy sayfası (/v/<token>) açılır. Placeholder'lar: __JAM__ / __LABEL__ / __LOGO__ /
# __GROUPS__ (JSON) / /*__THEME__*/ / /*__THEME_LIGHT__*/ / /*__I18N__*/.
HUB_PAGE = _HEAD + r"""
.hub{padding:26px 18px 8px; display:flex; flex-direction:column; gap:18px}
.hub .jam-logo{height:auto; max-height:120px; width:auto; max-width:70%; align-self:flex-start; margin:0}
.hub h1{font-size:28px; line-height:1.12; letter-spacing:-.015em; text-wrap:balance}
.hub p{font-size:15.5px; color:var(--muted); margin-top:-10px; max-width:36ch}
.roles{display:flex; flex-direction:column; border-top:2px solid var(--ink)}
.role{display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:4px 14px; min-height:84px;
  padding:14px 4px; border-bottom:1px solid var(--rule); color:var(--ink); text-decoration:none; -webkit-tap-highlight-color:transparent}
.role:active{background:var(--tint)}
.role:focus-visible{outline:3px solid var(--stamp); outline-offset:-3px}
.role .no{font:44px/.9 var(--f-num); color:var(--stamp); min-width:1.1em}
.role b{display:block; font-size:22px; font-weight:700; line-height:1.15; overflow-wrap:anywhere}
.role small{display:flex; align-items:center; gap:6px; font-size:13.5px; color:var(--muted); margin-top:4px}
.role small:empty{display:none}
.role small .ic{width:15px; height:15px}
.role > .ic{width:24px; height:24px; color:var(--muted)}
.role.in small{color:var(--ink); font-weight:600}
.role.in small .ic{color:var(--stamp)}
</style>""" + _HEAD_JS + r"""</head><body>
""" + _ICONS + r"""
<div class="wrap">
  <header class="top"><span class="who"><b>__JAM__</b></span></header>
  <main class="hub">
    __LOGO__
    <h1 id="t"></h1><p id="s"></p>
    <nav class="roles" id="roles"></nav>
  </main>
  <footer class="jd-sig">JamDeck</footer>
</div>
<script>
/*__I18N__*/
var HX={
 tr:{t:"Kim olarak oy vereceksin?",s:"Sana uyanı seç, oy sayfan açılsın.",codes:"Giriş kodu gerekir",pin:"PIN gerekir",names:"Adını listeden seçersin",inn:"Bu telefonla giriş yapıldı"},
 en:{t:"Who are you voting as?",s:"Pick the one that fits you and your ballot opens.",codes:"Access code needed",pin:"PIN needed",names:"You pick your name from a list",inn:"Already signed in on this phone"},
 fr:{t:"Tu votes en tant que ?",s:"Choisis ce qui te correspond, ton bulletin s’ouvre.",codes:"Code d’accès requis",pin:"PIN requis",names:"Tu choisis ton nom dans une liste",inn:"Déjà connecté sur ce téléphone"},
 de:{t:"Als wer stimmst du ab?",s:"Wähle, was zu dir passt – dein Stimmzettel öffnet sich.",codes:"Zugangscode nötig",pin:"PIN nötig",names:"Du wählst deinen Namen aus einer Liste",inn:"Auf diesem Handy schon angemeldet"},
 es:{t:"¿Como quién vas a votar?",s:"Elige lo que te corresponde y se abre tu papeleta.",codes:"Hace falta un código",pin:"Hace falta un PIN",names:"Eliges tu nombre en una lista",inn:"Ya has entrado con este teléfono"},
 pt:{t:"Você vota como quem?",s:"Escolha o que combina com você e sua cédula abre.",codes:"Precisa de código",pin:"Precisa de PIN",names:"Você escolhe seu nome numa lista",inn:"Já entrou com este celular"},
 ja:{t:"どの立場で投票しますか？",s:"当てはまるものを選ぶと投票用紙が開きます。",codes:"アクセスコードが必要",pin:"PINが必要",names:"リストから名前を選びます",inn:"この端末はログイン済み"}
};
var G=__GROUPS__;
(function(){
  var H=HX[LANG]||HX.en, NS='http://www.w3.org/2000/svg';
  document.documentElement.setAttribute('lang',LANG);
  document.title=H.t;
  document.getElementById('t').textContent=H.t;
  document.getElementById('s').textContent=H.s;
  function ic(id){ var s=document.createElementNS(NS,'svg'), u=document.createElementNS(NS,'use');
    s.setAttribute('class','ic'); s.setAttribute('aria-hidden','true'); u.setAttribute('href','#'+id); s.appendChild(u); return s; }
  var box=document.getElementById('roles');
  G.forEach(function(g,i){
    var a=document.createElement('a'); a.className='role'; a.href='/v/'+encodeURIComponent(g.tok); a.setAttribute('data-g',g.id);
    var no=document.createElement('span'); no.className='no'; no.setAttribute('aria-hidden','true'); no.textContent=String(i+1);
    var d=document.createElement('span'), b=document.createElement('b'), sm=document.createElement('small');
    b.textContent=localGrpLabel(g.id,g.label);
    var hint=H[g.access]||'';
    if(hint){ sm.appendChild(ic('i-lock')); sm.appendChild(document.createTextNode(hint)); }
    d.appendChild(b); d.appendChild(sm);
    a.appendChild(no); a.appendChild(d); a.appendChild(ic('i-right'));
    box.appendChild(a);
  });
  /* bu telefon kapılı bir gruba daha önce girdiyse kilit yerine "giriş yapıldı" (kod yeniden sorulmaz) */
  var vid=null; try{ vid=localStorage.getItem('jamdeck_voter'); }catch(e){}
  if(vid && /^[A-Za-z0-9_.:-]{1,128}$/.test(vid) && window.fetch){
    var tok=decodeURIComponent(location.pathname.replace(/^\/j\//,''));
    fetch('/api/hub?t='+encodeURIComponent(tok)+'&voter='+encodeURIComponent(vid),{cache:'no-store'})
      .then(function(r){ return r.ok?r.json():null; })
      .then(function(j){ if(!j||!j.ok||!j.signed_in) return;
        j.signed_in.forEach(function(id){ var a=null, all=box.querySelectorAll('.role');
          for(var i=0;i<all.length;i++) if(all[i].getAttribute('data-g')===id) a=all[i];
          if(!a) return; var sm=a.querySelector('small'); if(!sm) return;
          while(sm.firstChild) sm.removeChild(sm.firstChild);
          sm.appendChild(ic('i-check')); sm.appendChild(document.createTextNode(H.inn));
          a.classList.add('in'); }); })
      .catch(function(){});
  }
})();
</script></body></html>"""
