# -*- coding: utf-8 -*-
"""Rol menüsünde "bu telefonla giriş yapıldı" işareti (/api/hub) ve kapıların grup bazında kalması.
Çalıştır: python tests/hub_signed_in_test.py"""
import os
import sys
import json
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request

_REAL_LAD = os.environ.get("JAMDECK_REAL_LAD") or os.environ.get("LOCALAPPDATA", "")
_tmp = tempfile.mkdtemp(prefix="jamdeck_hubin_")
os.environ["LOCALAPPDATA"] = _tmp
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import voting_server as vs

_failed = 0
PORT = 8794
BASE = "http://127.0.0.1:%d" % PORT


def step(name, ok, extra=""):
    global _failed
    if not ok:
        _failed += 1
    print(("PASS  " if ok else "FAIL  ") + name + ((" -> " + str(extra)) if (extra and not ok) else ""))


def req(path, body=None):
    try:
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.urlopen(urllib.request.Request(BASE + path, data=data,
                                   headers={"Content-Type": "application/json"}), timeout=5)
        return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


CFG = {"scale": 10, "categories": [{"id": "overall", "label": "Genel", "weight": 100, "enabled": True}],
       "groups": {"jury": {"enabled": True, "weight": 60, "label": "Jüri", "access": "codes", "codeCount": 3},
                  "audience": {"enabled": True, "weight": 25, "label": "Seyirci", "access": "names",
                               "names": ["Ada Lovelace"]},
                  "team": {"enabled": True, "weight": 15, "label": "Ekip", "access": "pin", "pin": "1234"}}}


def main():
    step("veri dizini geçici klasörde", vs.DATA_DIR.startswith(_tmp), vs.DATA_DIR)
    s = vs.VotingServer()
    r = s.start(port=PORT, config=CFG, brand={})
    try:
        hub, toks = r["hub_token"], r["group_tokens"]
        A, B = "devA_0001", "devB_0002"
        hubq = lambda v: req("/api/hub?t=%s&voter=%s" % (hub, v))

        step("yeni cihaz: hiçbir grupta girişli değil", hubq(A) == (200, {"ok": True, "signed_in": []}), hubq(A))
        step("yanlış menü token'ı reddedilir", req("/api/hub?t=nope&voter=" + A)[0] == 403)
        step("geçersiz cihaz kimliği reddedilir", req("/api/hub?t=%s&voter=%s" % (hub, "a%20b"))[0] == 400)
        step("cihaz kimliği olmadan reddedilir", req("/api/hub?t=" + hub)[0] == 400)

        # seyirci olarak isimle giriş → yalnız seyirci işaretlenir; jüri kapısı KAPALI kalır
        roster = s._roster("audience")
        name = roster[0] if roster else "Ada Lovelace"
        c, j = req("/api/access", {"t": toks["audience"], "voter": A, "name": name})
        step("seyirci isim girişi kabul edilir", c == 200 and j.get("ok"), (c, j))
        step("menü yalnız seyirciyi girişli gösterir", hubq(A)[1].get("signed_in") == ["audience"], hubq(A))
        step("seyirci girişi jüri kapısını AÇMAZ (sunucu)", s._is_authed("jury", A) is False)
        c, j = req("/api/current?t=%s&voter=%s" % (toks["jury"], A))
        step("jüri sayfası kod ister (authed=false)", c == 200 and j.get("authed") is False, (c, j.get("authed")))
        c, j = req("/api/vote", {"t": toks["jury"], "voter": A, "game_id": "g1", "scores": {"overall": 9}})
        step("kodsuz jüri oyu reddedilir (need_access)", c == 403 and j.get("error") == "need_access", (c, j))

        # jüri kodu girilince iki grup da işaretlenir; başka cihaz etkilenmez
        code = s.access["codes"]["jury"][0]["code"]
        c, j = req("/api/access", {"t": toks["jury"], "voter": A, "code": code})
        step("jüri kodu kabul edilir", c == 200 and j.get("ok"), (c, j))
        step("menü jüri + seyirciyi girişli gösterir (ayar sırasıyla)", hubq(A)[1].get("signed_in") == ["jury", "audience"], hubq(A))
        step("başka cihaz hâlâ girişsiz", hubq(B)[1].get("signed_in") == [])
        seats = json.dumps(s.access, sort_keys=True)
        hubq(B); hubq(B)
        step("menü sorgusu yetki/koltuk kaydını değiştirmez", json.dumps(s.access, sort_keys=True) == seats)

        # kodları yenile → jüri işareti düşer
        s.regenerate_codes("jury")
        step("\"Kodları yenile\" sonrası jüri işareti kalkar", hubq(A)[1].get("signed_in") == ["audience"], hubq(A))
        s.access["authorized"].setdefault("jury", []).append(A)   # tarayıcı denemesi için yeniden girişli yap

        # tarayıcı: menüde kilit yerine "giriş yapıldı"; yeni cihazda kilit durur
        node = shutil.which("node")
        js = r"""
const { chromium } = require('playwright');
(async () => {
  const [url, vid] = process.argv.slice(1);
  const b = await chromium.launch();
  const out = {};
  for (const [k, id] of [['known', vid], ['fresh', null]]) {
    const cx = await b.newContext({ viewport: { width: 390, height: 780 }, locale: 'tr-TR' });
    const p = await cx.newPage();
    const errs = []; p.on('pageerror', e => errs.push(e.message));
    if (id) await cx.addInitScript(v => { try { localStorage.setItem('jamdeck_voter', v); } catch (e) {} }, id);
    await p.goto(url); await p.waitForTimeout(700);
    out[k] = await p.evaluate(() => [...document.querySelectorAll('.role')].map(a => ({ g: a.dataset.g, in: a.classList.contains('in'),
      ic: (a.querySelector('small use') || { getAttribute() { return ''; } }).getAttribute('href'), t: a.querySelector('small').textContent })));
    out[k + 'Id'] = await p.evaluate(() => localStorage.getItem('jamdeck_voter'));
    out[k + 'Err'] = errs;
    if (id) await p.screenshot({ path: process.argv[3] });
    await cx.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})();
"""
        shot = os.path.join(ROOT, "scratch", "hub_signed_in.png")
        env = dict(os.environ, LOCALAPPDATA=_REAL_LAD)   # playwright tarayıcıları gerçek profilde durur
        os.makedirs(os.path.dirname(shot), exist_ok=True)
        p = subprocess.run([node, "-e", js, BASE + "/j/" + hub, A, shot], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", timeout=90, env=env)
        try:
            o = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            o = None
        step("tarayıcı denemesi çalıştı", o is not None, (p.stdout[-300:], p.stderr[-300:]))
        if o:
            k = {x["g"]: x for x in o["known"]}
            f = {x["g"]: x for x in o["fresh"]}
            step("girişli cihaz: jüri ve seyircide onay işareti + metin",
                 all(k[g]["in"] and k[g]["ic"] == "#i-check" and "giriş yapıldı" in k[g]["t"] for g in ("jury", "audience")), k)
            step("girişli cihaz: girmediği grupta (ekip) kilit durur", (not k["team"]["in"]) and k["team"]["ic"] == "#i-lock", k["team"])
            step("yeni cihaz: üç grupta da kilit", all((not f[g]["in"]) and f[g]["ic"] == "#i-lock" for g in f), f)
            step("menü cihaz kimliği ÜRETMEZ", o["freshId"] is None, o["freshId"])
            step("sayfa hatası yok", not o["knownErr"] and not o["freshErr"], (o["knownErr"], o["freshErr"]))
    finally:
        s.stop()
    print("\n%s" % ("ALL PASS" if not _failed else "%d FAILED" % _failed))
    sys.exit(1 if _failed else 0)


if __name__ == "__main__":
    main()
