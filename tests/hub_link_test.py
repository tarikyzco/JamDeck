# -*- coding: utf-8 -*-
"""Tek QR (rol menüsü /j/<token>) ve telefon sayfalarında jam logosu (/brand/logo).
Çalıştır: python tests/hub_link_test.py"""
import os
import sys
import json
import base64
import tempfile
import urllib.error
import urllib.request

_tmp = tempfile.mkdtemp(prefix="jamdeck_hub_")
os.environ["LOCALAPPDATA"] = _tmp          # links.json / oylar gerçek veriye dokunmasın
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import voting_server as vs

_failed = 0


def step(name, ok, extra=""):
    global _failed
    if not ok:
        _failed += 1
    print(("PASS  " if ok else "FAIL  ") + name + ((" -> " + str(extra)) if (extra and not ok) else ""))


PORT = 8793
BASE = "http://127.0.0.1:%d" % PORT


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def get(path):
    try:
        r = urllib.request.build_opener(_NoRedirect).open(BASE + path, timeout=5)
        return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def cfg(jury=True, team=True):
    return {"scale": 10, "categories": [{"id": "overall", "label": "Genel", "weight": 100, "enabled": True}],
            "groups": {"jury": {"enabled": jury, "weight": 60, "label": "Jüri", "access": "codes", "codeCount": 3},
                       "audience": {"enabled": True, "weight": 25, "label": "Seyirci"},
                       "team": {"enabled": team, "weight": 15, "label": 'Ekip </script><img src=x onerror=alert(1)>',
                                "access": "pin", "pin": "1234"}}}


def main():
    step("veri dizini geçici klasörde", vs.DATA_DIR.startswith(_tmp), vs.DATA_DIR)
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
    logo = "data:image/png;base64," + base64.b64encode(png).decode()

    # ---- logo ayrıştırma
    step("PNG data URL ayrışır", (vs.parse_logo(logo) or [None])[0] == "image/png")
    step("SVG (yüzde kodlu) ayrışır", (vs.parse_logo("data:image/svg+xml;charset=utf-8,%3Csvg/%3E") or [0, b""])[1] == b"<svg/>")
    step("resim olmayan tür reddedilir", vs.parse_logo("data:text/html;base64,PGI+") is None)
    step("bozuk base64 reddedilir", vs.parse_logo("data:image/png;base64,@@@") is None)
    step("boş / None / yol reddedilir", all(vs.parse_logo(x) is None for x in ("", None, "assets/logo.png", 5)))
    step("aşırı büyük logo reddedilir", vs.parse_logo("data:image/png;base64," + "A" * (vs.LOGO_MAX_BYTES * 2)) is None)

    s = vs.VotingServer()
    r = s.start(port=PORT, config=cfg(), brand={"jamName": "Deneme Jam", "logo": logo, "language": "tr"})
    try:
        hub = r.get("hub_token") or ""
        step("başlatma yanıtında tek QR token'ı var", bool(vs._LINK_TOKEN_RE.match(hub)), hub)
        step("hub token'ı hiçbir seçmen/pano token'ıyla aynı değil",
             hub not in set(r["group_tokens"].values()) | set(r["board_tokens"].values()))

        st, h, body = get("/j/" + hub)
        page = body.decode("utf-8")
        groups = json.loads(page.split("var G=", 1)[1].split(";\n", 1)[0].replace("<\\/", "</"))
        step("menü açılır (200) ve üç grubu sırayla listeler", st == 200 and [g["id"] for g in groups] == ["jury", "audience", "team"], st)
        step("her satır o grubun oy bağlantısına gider", all(g["tok"] == r["group_tokens"][g["id"]] for g in groups))
        step("erişim türü ipucu için aktarılır", [g["access"] for g in groups] == ["codes", "open", "pin"])
        step("menü pano token'ı ve PIN sızdırmaz", not any(t in page for t in r["board_tokens"].values()) and "1234" not in page)
        step("etiketteki </script> sayfayı kıramaz", page.count("</script>") == page.count("<script>") and "<img src=x" not in page.split("var G=")[0])
        csp = h.get("Content-Security-Policy", "")
        step("menü sıkı CSP + no-referrer ile gelir", "default-src 'none'" in csp and "sha256-" in csp and h.get("Referrer-Policy") == "no-referrer", csp[:80])
        step("menüde logo var", 'class="jam-logo" src="/brand/logo?v=' in page)

        step("yanlış token → 404", get("/j/" + "x" * 22)[0] == 404)
        step("boş token → 404", get("/j/")[0] == 404)
        step("seçmen token'ı menüyü açmaz", get("/j/" + r["group_tokens"]["jury"])[0] == 404)
        step("hub token'ı oy sayfasını / kod panosunu açmaz", get("/v/" + hub)[0] == 404 and get("/k/" + hub)[0] == 404)
        step("hub token'ı ile oy API'si açılmaz", get("/api/current?t=" + hub)[0] in (403, 404))

        # ---- logo uç noktası
        st, h, body = get("/brand/logo?v=abc")
        step("logo servis edilir (doğru tür ve bayt)", st == 200 and h.get("Content-Type") == "image/png" and body == png)
        step("logo kum havuzunda (SVG betiği çalışamaz) ve koklama yok",
             "sandbox" in h.get("Content-Security-Policy", "") and h.get("X-Content-Type-Options") == "nosniff")
        vpage = get("/v/" + r["group_tokens"]["audience"])[2].decode("utf-8")
        step("oy sayfasının üst şeridinde logo var", '<img class="jam-logo" src="/brand/logo?v=' in vpage and "__LOGO__" not in vpage)
        step("oy sayfası logoyu gömmez (sayfa şişmez)", "data:image/png;base64," + base64.b64encode(png).decode() not in vpage)

        # ---- logo yok / değişti
        s.brand = {"jamName": "Deneme Jam", "language": "tr"}
        s._page_cache = {}
        step("logo yokken uç nokta 404", get("/brand/logo")[0] == 404)
        vpage = get("/v/" + r["group_tokens"]["audience"])[2].decode("utf-8")
        step("logo yokken oy sayfasında resim etiketi yok, baş harf işareti kalır", "jam-logo\" src" not in vpage and 'id="jamMark"' in vpage)
        step("logo yokken menüde resim etiketi yok", "jam-logo\" src" not in get("/j/" + hub)[2].decode("utf-8"))

        # ---- kapalı gruplar
        s.set_config(cfg(team=False))
        page = get("/j/" + hub)[2].decode("utf-8")
        groups = json.loads(page.split("var G=", 1)[1].split(";\n", 1)[0].replace("<\\/", "</"))
        step("kapatılan grup menüden düşer", [g["id"] for g in groups] == ["jury", "audience"])
        s.set_config(cfg(jury=False, team=False))
        st, h, _ = get("/j/" + hub)
        step("tek grup açıksa menü yok: doğrudan oy sayfasına yönlenir",
             st == 302 and h.get("Location") == "/v/" + r["group_tokens"]["audience"], (st, h.get("Location")))
        c0 = cfg(jury=False, team=False)
        c0["groups"]["audience"]["enabled"] = False
        s.set_config(c0)
        step("hiç grup açık değilse 404", get("/j/" + hub)[0] == 404)
    finally:
        s.stop()

    # ---- kalıcılık ve sıfırlama
    with open(vs.LINKS_FILE, encoding="utf-8") as f:
        step("links.json tek QR token'ını saklar", json.load(f).get("hub") == hub)
    s2 = vs.VotingServer()
    r2 = s2.start(port=PORT, config=cfg(), brand={})
    try:
        step("yeniden başlatınca tek QR aynı kalır (QR yeniden bastırılmaz)", r2.get("hub_token") == hub)
        s2.reset_votes()
        new = s2.link_info()["hub_token"]
        step("\"Oylamayı sıfırla\" tek QR'ı da yeniler", new and new != hub)
        step("eski tek QR artık 404, yenisi açılır", get("/j/" + hub)[0] == 404 and get("/j/" + new)[0] == 200)
    finally:
        s2.stop()

    # ---- eski links.json (hub alanı yok) → üretilir, grup bağlantıları korunur
    with open(vs.LINKS_FILE, encoding="utf-8") as f:
        old = json.load(f)
    old.pop("hub", None)
    with open(vs.LINKS_FILE, "w", encoding="utf-8") as f:
        json.dump(old, f)
    s3 = vs.VotingServer()
    r3 = s3.start(port=PORT, config=cfg(), brand={})
    try:
        step("eski kayıtta hub yoksa üretilir, grup bağlantıları değişmez",
             bool(r3.get("hub_token")) and r3["group_tokens"] == {g: t for g, t in old["voter"].items()})
    finally:
        s3.stop()

    print("\n%s" % ("ALL PASS" if not _failed else "%d FAILED" % _failed))
    sys.exit(1 if _failed else 0)


if __name__ == "__main__":
    main()
