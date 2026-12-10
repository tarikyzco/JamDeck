# -*- coding: utf-8 -*-
"""Telefondan yönetim paneli — saldırgan gözüyle regresyon testleri.

Her blok bir saldırı denemesidir; düzeltmeden önce bu kontrollerin bir kısmı KIRMIZIYDI
(kanıt), düzeltme sonrası yeşil. Gerçek VotingServer + JamDeckAPI, sahte masaüstü penceresi,
geçici LOCALAPPDATA, yalnız 127.0.0.1. Tünel yalnız sahte başlıklarla (X-Forwarded-For/-Proto)
sınanır; hiçbir tailscale/cloudflared komutu çalışmaz.
Çalıştır: python tests/admin_security_test.py
"""
import http.client
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time

TMP = tempfile.mkdtemp(prefix="jd_admin_sec_")
os.environ["LOCALAPPDATA"] = TMP
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
import api as API  # noqa: E402
import admin_panel as AP  # noqa: E402
import admin_page as APG  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)) if extra else ""))


EV_RE = re.compile(r"^window\.JamDeck\.emit\((.*?), (.*)\)$", re.S)


class FakeWindow:
    def __init__(self):
        self.events = []
        self.api = None

    def evaluate_js(self, js):
        m = EV_RE.match(js)
        ev, payload = json.loads(m.group(1)), json.loads(m.group(2))
        self.events.append((ev, payload))
        if ev == "admin:cmd":
            threading.Thread(target=lambda: self.api.adminAck(payload["id"], {"ok": True}), daemon=True).start()

    def of(self, ev):
        return [p for e, p in self.events if e == ev]


api = API.JamDeckAPI()
win = FakeWindow()
win.api = api
api.set_window(win)
GAMES = ["g%d" % i for i in range(4)]
api._games = {g: {"id": g, "name": "Game " + g} for g in GAMES}
cfg = api._load_config()
cfg["voting"]["port"] = 18981
cfg["voting"]["rateLimit"] = {"enabled": False}
api.saveConfig(cfg)
res = api.startVoting()
assert res.get("ok"), res
PORT = res["port"]
ORIGIN = "http://127.0.0.1:%d" % PORT
srv = api._voting
LOG = os.path.join(TMP, "JamDeck", "data", "app.log")


def desk_report():
    api.adminReport({"screen": "launcher", "liveId": None, "selectedId": GAMES[0],
                     "games": [{"id": g, "no": i + 1, "name": "Game " + g, "team": "", "st": "queue"}
                               for i, g in enumerate(GAMES)]})


def req(method, path, body=None, headers=None, raw=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=15)
    h = dict(headers or {})
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    out = r.read()
    hd = {k.lower(): v for k, v in r.getheaders()}
    hd["_setcookies"] = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
    c.close()
    try:
        j = json.loads(out.decode("utf-8"))
    except ValueError:
        j = None
    return r.status, hd, out, j


def cookie_of(hd):
    for c in hd["_setcookies"]:
        m = re.match(r"jd_admin=([^;]*)", c)
        if m and m.group(1):
            return m.group(1)
    return None


CSRF = {}


def api_h(sid, ip="10.0.0.1", extra=None, origin=ORIGIN):
    h = {"X-JamDeck-Admin": CSRF.get(sid, "1"), "Cookie": "jd_admin=" + (sid or ""), "X-Forwarded-For": ip}
    if origin:
        h["Origin"] = origin
    h.update(extra or {})
    return h


def open_session(token, ip="10.0.0.1", cookie=None):
    h = {"X-Forwarded-For": ip}
    if cookie:
        h["Cookie"] = "jd_admin=" + cookie
    st, hd, body, _ = req("GET", "/admin/" + token, headers=h)
    sid = cookie_of(hd) or cookie
    m = re.search(rb'CSRF="([^"]+)"', body or b"")
    if sid and m:
        CSRF[sid] = m.group(1).decode()
    return st, hd, body, cookie_of(hd)


def pair(sid, ip="10.0.0.1", body=None):
    """Telefon: bağlanma isteği → (durum, json)."""
    st, _, _, j = req("POST", "/admin/api/pair", body or {}, api_h(sid, ip))
    return st, j


def claim(sid, key, ip="10.0.0.1"):
    """Telefon: onaylanmış isteği sahiplen → (durum, json, yeni çerez)."""
    st, hd, _, j = req("POST", "/admin/api/claim", {"key": key}, api_h(sid, ip))
    new = cookie_of(hd)
    if new:
        CSRF[new] = CSRF.get(sid, "")
    return st, j, new


def rid_of(code):
    for r in api.adminInfo()["requests"]:
        if r["code"] == code:
            return r["id"]
    return None


def login(ip="10.0.0.1"):
    _, _, _, sid = open_session(api._admin_p._token, ip)
    st, j = pair(sid, ip)
    assert st == 200 and j["ok"], (st, j)
    assert api.adminApprove(rid_of(j["code"]))["result"]["ok"]
    st, j2, new = claim(sid, j["key"], ip)
    assert st == 200 and j2["ok"] and new, (st, j2)
    return new


def state(sid, ip="10.0.0.1"):
    return req("GET", "/admin/api/state", headers=api_h(sid, ip))


st_unknown, _, body_unknown, _ = req("GET", "/nonexistent")
api.adminSetEnabled(True)
p = api._admin_p
TOKEN = p._token

# ------------------------------------------------- A) yol normalleştirme / yöntem
# "//admin/<T>": http.server baştaki // dizisini / yapar (aynı kaynak; token yine şart)
legit = {"/admin/" + TOKEN + "/", "/admin/" + TOKEN + "?x=1", "//admin/" + TOKEN}
for path in ("//admin/" + TOKEN, "/ADMIN/" + TOKEN, "/Admin/" + TOKEN, "/admin//" + TOKEN,
             "/admin/./" + TOKEN, "/admin/%2e%2e/admin/" + TOKEN, "/admin/" + TOKEN + "%00",
             "/admin/" + TOKEN + "/x", "/v/../admin/" + TOKEN, "/admin/" + TOKEN.upper(),
             "/admin/" + TOKEN + "/", "/admin/" + TOKEN + "?x=1"):
    st, hd, _, _ = req("GET", path)
    if path in legit:
        chk("yol: %s → kabul (bilinen biçim)" % path.replace(TOKEN, "<T>"), st == 200, st)
    else:
        chk("yol: %s → çerez yok" % path.replace(TOKEN, "<T>"), st != 200 and not hd["_setcookies"], st)
for m in ("HEAD", "PUT", "DELETE", "PATCH", "TRACE"):
    st, hd, _, _ = req(m, "/admin/" + TOKEN)
    chk("yöntem %s /admin/<T> → çerez yok, 200 değil" % m, st != 200 and not hd["_setcookies"], st)

# ------------------------------------------------- B) varlık sızıntısı: oturumsuz API = 404
for m, path, h in (("GET", "/admin/api/state", {"X-JamDeck-Admin": "1"}),
                   ("GET", "/admin/api/state", {}),
                   ("GET", "/admin/api/state", {"X-JamDeck-Admin": "1", "Cookie": "jd_admin=" + "x" * 43}),
                   ("POST", "/admin/api/pair", {"X-JamDeck-Admin": "1", "Origin": ORIGIN}),
                   ("POST", "/admin/api/claim", {"X-JamDeck-Admin": "1", "Origin": ORIGIN}),
                   ("POST", "/admin/api/cmd", {"X-JamDeck-Admin": "1", "Origin": ORIGIN}),
                   ("POST", "/admin/api/logout", {})):
    st, _, body, _ = req(m, path, body={} if m == "POST" else None, headers=h)
    chk("panel AÇIK, oturumsuz %s %s %s → 404 (kapalıdan ayırt edilemez)" % (m, path, sorted(h)),
        st == 404 and body == body_unknown, st)

# ------------------------------------------------- C) oturum sabitleme (session fixation)
# Saldırgan token'ı biliyor (QR projektörde, sır değil). Kurbanın tarayıcısına kendi çerezini
# yerleştirmiş (aynı ad, başka port/rota). Kurban isteği açar, organizatör KENDİ telefonundaki
# kodu onaylar; çerezi bilen saldırgan yine de oturumu sahiplenememeli.
_, _, _, sid_att = open_session(TOKEN, "66.66.66.66")
st, hd, _, _ = open_session(TOKEN, "10.0.0.1", cookie=sid_att)       # kurban sayfayı açar (yerleşik çerezle)
st, jv = pair(sid_att, "10.0.0.1")                                  # kurbanın sayfası istek açar
chk("sabitleme: kurban kodu alır", st == 200 and jv.get("ok"), jv)
chk("sabitleme: organizatör kurbanın kodunu onaylar", api.adminApprove(rid_of(jv["code"]))["result"]["ok"])
st, ja, newa = claim(sid_att, None, "66.66.66.66")
chk("sabitleme: çerezi bilen saldırgan anahtarsız sahiplenemez", st != 200 and not newa, ja)
st, ja, newa = claim(sid_att, "A" * 32, "66.66.66.66")
chk("sabitleme: tahmin anahtarla sahiplenemez", st != 200 and not newa, ja)
st3, _, _, j3 = state(sid_att, "66.66.66.66")
chk("sabitleme: onaylanmış ama sahiplenilmemiş oturum yetkisiz (401)", st3 == 401, st3)
st, jv2, rot = claim(sid_att, jv["key"], "10.0.0.1")
chk("sabitleme: anahtarı olan kurban sahiplenir → YENİ çerez", st == 200 and rot and rot != sid_att, jv2)
st3, _, _, _ = state(sid_att, "66.66.66.66")
chk("sabitleme: saldırganın önceden bildiği çerez artık geçersiz", st3 == 404, st3)
st4, _, _, j4 = state(rot or "", "10.0.0.1")
chk("sabitleme: kurbanın yeni çerezi çalışır", st4 == 200 and j4 and j4.get("ok"), st4)
chk("sahiplenme yanıt gövdesinde çerez değeri yok", rot is None or rot not in json.dumps(jv2))
victim = rot
# yerleşik çerezle saldırgan kurbanın isteğini kendi isteğiyle DEĞİŞTİRİRSE: eski kod listeden
# kalkar, yeni kod kurbanın telefonundaki kodla uyuşmaz → organizatör onaylamaz
_, _, _, sid_fx = open_session(TOKEN, "66.66.66.68")
_, jk = pair(sid_fx, "10.0.0.2")                                     # kurban
_, ja2 = pair(sid_fx, "66.66.66.68")                                 # saldırgan aynı çerezle
codes_now = [r["code"] for r in api.adminInfo()["requests"]]
chk("aynı çerezle yeni istek eskisinin YERİNE geçer (kurbanın kodu listede kalmaz)",
    jk["code"] not in codes_now and ja2["code"] in codes_now, codes_now)
st, jx, _ = claim(sid_fx, jk["key"], "10.0.0.2")
chk("değiştirilen isteğin anahtarı yeni isteği sahiplenemez", st != 200, jx)
api.adminRejectAll()
p._ip_cool = {}
_, _, _, sid_shadow = open_session(TOKEN, "66.66.66.67")      # saldırganın geçerli (onaysız) oturumu
st, _, _, _ = req("GET", "/admin/api/state", headers=api_h(victim, extra={"Cookie": "jd_admin=%s; jd_admin=%s" % (sid_shadow, victim)}))
chk("çift jd_admin çerezi (gölgeleme) → reddedilir", st == 404, st)

# ------------------------------------------------- C2) kodu bilmek bir şey kazandırmaz
_, _, _, sid_o = open_session(TOKEN, "10.0.1.1")                     # organizatörün telefonu
_, jo = pair(sid_o, "10.0.1.1")
_, _, _, sid_e = open_session(TOKEN, "203.0.113.50")                 # salondaki saldırgan: kodu projektörde gördü
st, je = pair(sid_e, "203.0.113.50", body={"code": jo["code"], "id": rid_of(jo["code"]), "sid": sid_o})
chk("istek gövdesindeki kod/id/sid YOK SAYILIR: saldırgan başka (benzersiz) kod alır",
    st == 200 and je["code"] != jo["code"], (jo["code"], je))
api.adminApprove(rid_of(jo["code"]))
for k in (jo["key"], None, jo["code"]):
    st, jx, newx = claim(sid_e, k, "203.0.113.50")
    chk("başkasının onaylanan isteği saldırganın çereziyle sahiplenilemez (key=%s)" % ("doğru" if k == jo["key"] else k),
        st != 200 and not newx, jx)
st, _, _, _ = state(sid_e, "203.0.113.50")
chk("saldırgan oturumu yetkisiz kalır", st == 401, st)
st, _, newo = claim(sid_o, jo["key"], "10.0.1.1")
chk("organizatör yine sahiplenir", st == 200 and bool(newo), st)
chk("'Çıkar' (yalnız köprü) → ok", api.adminKick(p.session(newo)["dev"])["result"]["ok"])
st, _, _, _ = state(newo, "10.0.1.1")
chk("'Çıkar' denen cihazın eski çerezi → 404", st == 404, st)
log_txt = open(LOG, encoding="utf-8").read()
chk("denetim kaydı: çıkarma yazılır", "action=device.kick" in log_txt)
api.adminRejectAll()
p._ip_cool = {}

# ------------------------------------------------- C3) onaysız oturumla her API ucu
_, _, _, sid_u = open_session(TOKEN, "10.0.2.1")
for m, path, body in (("GET", "/admin/api/state", None), ("POST", "/admin/api/cmd", {"action": "vote.open", "args": {}}),
                      ("POST", "/admin/api/claim", {"key": "x"}), ("POST", "/admin/api/approve", {"id": "x"}),
                      ("POST", "/admin/api/pin", {"pin": "123456"}), ("GET", "/admin/api/devices", None),
                      ("POST", "/admin/api/kick", {"id": "x"})):
    st, _, _, j = req(m, path, body, api_h(sid_u, "10.0.2.1"))
    ok = st in (401, 409) if path in ("/admin/api/state", "/admin/api/cmd", "/admin/api/claim") else st == 404
    chk("onaysız %s %s → %s" % (m, path, st), ok and not (j or {}).get("state"), (st, j))
for path in ("/admin/api/approve", "/admin/api/reject", "/admin/api/kick"):
    st, _, _, _ = req("POST", path, {"id": "x"}, api_h(victim))
    chk("yetkili telefon da HTTP'den onay/ret/çıkar yapamaz: %s → 404" % path, st == 404, st)

# ------------------------------------------------- C4) istek seli: organizatörün isteği düşmez
p._reqs, p._ip_cool = {}, {}
p._pair_times.clear()
_, _, _, sid_org = open_session(TOKEN, "10.9.9.9")
_, jorg = pair(sid_org, "10.9.9.9")
win.events.clear()
acc = rej = 0
for i in range(25):
    _, _, _, sx = open_session(TOKEN, "198.51.100.%d" % (i % 12))
    st, jx = pair(sx, "198.51.100.%d" % (i % 12))
    acc += 1 if st == 200 else 0
    rej += 1 if (jx or {}).get("error") == "busy" else 0
info = api.adminInfo()
chk("sel: toplam bekleyen ≤ MAX_REQ", len(info["requests"]) <= p.MAX_REQ, len(info["requests"]))
chk("sel: sınır dolunca YENİ istek reddedilir (busy)", acc == p.MAX_REQ - 1 and rej == 25 - acc, (acc, rej))
chk("sel: organizatörün isteği listede kalır", jorg["code"] in [r["code"] for r in info["requests"]])
chk("sel: masaüstüne olay yağmuru yok (≤ 2 admin:pair)", len(win.of("admin:pair")) <= 2, len(win.of("admin:pair")))
_, _, _, sx2 = open_session(TOKEN, "10.9.9.9")
st, jx = pair(sx2, "10.9.9.9")
chk("aynı IP'den ikinci oturum → busy (IP başına 1)", st == 429 and jx["error"] == "busy", jx)
st, jre = pair(sid_org, "10.9.9.9")
chk("aynı oturum yeniden isterse kendi isteğinin yerine geçer", st == 200 and len(api.adminInfo()["requests"]) == len(info["requests"]), jre)
chk("kodlar bekleyenler arasında benzersiz", len({r["code"] for r in api.adminInfo()["requests"]}) == len(api.adminInfo()["requests"]))
r = api.adminRejectAll()
chk("'Tümünü reddet' hepsini düşürür", r["result"]["n"] >= 1 and api.adminInfo()["requests"] == [], r["result"])
st, jx = pair(sid_org, "10.9.9.9")
chk("reddedilen IP bekleme süresinde istek açamaz", st == 429 and jx["error"] == "cooldown", jx)
p._ip_cool = {}
# IP başına 1: toplam sınır BOŞKEN de geçerli (sel tek IP'den kuyruğu dolduramaz)
_, _, _, sa = open_session(TOKEN, "192.0.2.77")
_, _, _, sb = open_session(TOKEN, "192.0.2.77")
st_a, _ = pair(sa, "192.0.2.77")
st_b, jb = pair(sb, "192.0.2.77")
chk("boş kuyrukta aynı IP'den ikinci istek → busy", st_a == 200 and st_b == 429 and jb["error"] == "busy"
    and len(api.adminInfo()["requests"]) == 1, (st_a, jb))
api.adminRejectAll()
p._ip_cool = {}
# küçük kod uzayında bile benzersizlik
old_len, old_max, old_ip = AP.CODE_LEN, p.MAX_REQ, p.REQ_PER_IP
AP.CODE_LEN, p.MAX_REQ = 1, 10
p._pair_times.clear()
got = []
for i in range(10):
    _, _, _, sx = open_session(TOKEN, "100.64.0.%d" % i)
    got.append(pair(sx, "100.64.0.%d" % i)[1].get("code"))
chk("1 haneli uzayda 10 bekleyen istek: hepsi farklı kod", None not in got and len(set(got)) == 10, got)
AP.CODE_LEN, p.MAX_REQ = old_len, old_max
api.adminRejectAll()
p._ip_cool = {}
p._pair_times.clear()

# ------------------------------------------------- C5) yarışlar: çift onay, onay + yenile, çift sahiplenme
_, _, _, sid_r = open_session(TOKEN, "10.3.3.3")
_, jr = pair(sid_r, "10.3.3.3")
rid = rid_of(jr["code"])
dev_before = p.device_count()
res = []
bar = threading.Barrier(8)


def appr():
    bar.wait()
    res.append(api.adminApprove(rid)["result"])


ths = [threading.Thread(target=appr) for _ in range(8)]
[t.start() for t in ths]
[t.join() for t in ths]
chk("8 eşzamanlı onay: yalnız biri başarılı", sum(1 for r in res if r.get("ok")) == 1, res)
outs = []
bar2 = threading.Barrier(6)


def clm():
    bar2.wait()
    outs.append(claim(sid_r, jr["key"], "10.3.3.3"))


ths = [threading.Thread(target=clm) for _ in range(6)]
[t.start() for t in ths]
[t.join() for t in ths]
winners = [o for o in outs if o[0] == 200 and o[2]]
chk("6 eşzamanlı sahiplenme: yalnız biri yeni çerez alır", len(winners) == 1, [o[0] for o in outs])
chk("cihaz sayısı yalnız 1 arttı", p.device_count() == dev_before + 1, (dev_before, p.device_count()))
_, _, _, sid_y = open_session(TOKEN, "10.4.4.4")
_, jy = pair(sid_y, "10.4.4.4")
rid_y = rid_of(jy["code"])
bar3 = threading.Barrier(2)
rr = {}
t1 = threading.Thread(target=lambda: (bar3.wait(), rr.__setitem__("a", api.adminApprove(rid_y)["result"])))
t2 = threading.Thread(target=lambda: (bar3.wait(), api.adminRegenerate()))
t1.start(); t2.start(); t1.join(); t2.join()
TOKEN = p._token
st, jz, newz = claim(sid_y, jy["key"], "10.4.4.4")
chk("onay + yenileme yarışı: eski oturum hiçbir sırada yetki almaz", st == 404 and not newz, (rr, st))
victim = login("10.0.0.1")

# ------------------------------------------------- C6) süre dolumu, cihaz sınırı, cihaz özeti
_, _, _, sid_t = open_session(TOKEN, "10.5.5.5", )
_, jt = pair(sid_t, "10.5.5.5")
p._reqs[rid_of(jt["code"])]["created"] -= p.REQ_TTL + 1
st, _, _, js = state(sid_t, "10.5.5.5")
chk("onaylanmayan istek REQ_TTL sonra düşer → expired", st == 401 and js["status"] == "expired" and rid_of(jt["code"]) is None, js)
st, je, _ = claim(sid_t, jt["key"], "10.5.5.5")
chk("süresi dolan istek sahiplenilemez", st == 409 and je["error"] == "expired", je)
old_auth = p.MAX_AUTHED
p.MAX_AUTHED = p.device_count()
_, _, _, sid_m = open_session(TOKEN, "10.6.6.6")
_, jm = pair(sid_m, "10.6.6.6")
chk("cihaz sınırı doluyken onay → too_many", api.adminApprove(rid_of(jm["code"]))["result"].get("error") == "too_many")
p.MAX_AUTHED = old_auth
api.adminRejectAll()
p._ip_cool = {}
evil_ua = '<img src=x onerror=alert(1)> iPhone "Safari/605" ' + "A" * 600
st, hd, _, _ = req("GET", "/admin/" + TOKEN, headers={"X-Forwarded-For": "10.7.7.7", "User-Agent": evil_ua})
sid_ua = cookie_of(hd)
st, _, body_ua, _ = req("GET", "/admin/", headers={"Cookie": "jd_admin=" + sid_ua})
CSRF[sid_ua] = re.search(rb'CSRF="([^"]+)"', body_ua).group(1).decode()
pair(sid_ua, "10.7.7.7")
uas = [r["ua"] for r in api.adminInfo()["requests"]]
chk("cihaz özeti saldırgan metni taşımaz (sabit sözlük)", uas and all(re.fullmatch(r"[A-Za-z?]+ · [A-Za-z?]+", u) for u in uas), uas)
api.adminRejectAll()
p._ip_cool = {}

# ------------------------------------------------- D) genel hız sınırı ile panel DoS'u
old = (p.REQ_PER_MIN_IP, p.REQ_PER_MIN_ALL)
p.REQ_PER_MIN_IP, p.REQ_PER_MIN_ALL = 10, 30
for i in range(45):
    req("GET", "/admin/" + "z" * 43, headers={"X-Forwarded-For": "203.0.113.%d" % (i % 9)})
st, _, _, _ = state(victim)
chk("token'sız sel genel sınırı doldurunca yetkili telefon yine çalışır (DoS yok)", st == 200, st)
st, _, _, _ = req("GET", "/admin/" + "z" * 43, headers={"X-Forwarded-For": "198.51.100.1"})
chk("sel sırasında yabancı istekler yine sınırlanır (429)", st == 429, st)
p.REQ_PER_MIN_IP, p.REQ_PER_MIN_ALL = old
p._req, p._req_all = {}, type(p._req_all)()

# hız tablosu: 5000+ IP ile tabloyu sıfırlatıp kendi sınırından kurtulma
q = AP.AdminPanel(tempfile.mkdtemp(prefix="jd_rt_"))
q.REQ_PER_MIN_IP = 3
q.REQ_PER_MIN_ALL = 10 ** 9          # genel sınır olmasa bile (katmanlı savunmanın ikinci katmanı)
first = [q.rate_ok("attacker") for _ in range(4)]
for i in range(5100):
    q.rate_ok("2001:db8::%x" % i)
chk("hız tablosu: binlerce IP ile tablo sıfırlanıp IP sınırı atlatılamaz",
    first[-1] is False and q.rate_ok("attacker") is False, first)
chk("hız tablosu sınırlı kalır (bellek)", len(q._req) <= 5001, len(q._req))

# ------------------------------------------------- E) masaüstü bilgisi sır taşımaz
info = api.adminInfo()
blob = json.dumps(info)
chk("adminInfo: PIN / kilit / anahtar alanı yok", all(k not in info for k in ("pin", "locked", "armed")) and "key" not in blob)

# ------------------------------------------------- G) sayısal sınırlar
desk_report()
for bad in (10 ** 400, 1e308 * 10, -0.0, "5", True, [5], {"x": 1}):
    st, _, _, j = req("POST", "/admin/api/cmd", {"action": "present.start", "args": {"gameId": GAMES[0], "minutes": bad}},
                      api_h(victim))
    chk("present.start minutes=%r → 400 bad_minutes" % (bad if not isinstance(bad, int) or bad < 10 ** 20 else "10**400"),
        st == 400 and j and j.get("error") == "bad_minutes", (st, j))
for bad in (10 ** 400, "NaN", 0, 169, False):
    st, _, _, j = req("POST", "/admin/api/cmd", {"action": "cd.start", "args": {"hours": bad}}, api_h(victim))
    chk("cd.start hours=%r → 400" % (bad if not isinstance(bad, int) or bad < 10 ** 20 else "10**400"),
        st == 400 and j and j.get("error") == "bad_hours", (st, j))
for gid in ("../g0", "g0/../g1", "ｇ0", "g0\x00", "G0", " g0"):
    st, _, _, j = req("POST", "/admin/api/cmd", {"action": "present.select", "args": {"gameId": gid}}, api_h(victim))
    chk("gameId %r → unknown_game" % gid, st == 400 and j and j.get("error") == "unknown_game", (st, j))
for extra in ({"__proto__": {"x": 1}}, {"path": "C:/Windows/System32/calc.exe"}, {"customLauncher": "calc.exe"}):
    win.events.clear()
    a = dict({"gameId": GAMES[1]}, **extra)
    st, _, _, j = req("POST", "/admin/api/cmd", {"action": "present.select", "args": a}, api_h(victim))
    sent = [pl for ev, pl in win.events if ev == "admin:cmd"]
    chk("bilinmeyen argüman masaüstüne İLETİLMEZ: %s" % list(extra), sent and sent[-1]["args"] == {"gameId": GAMES[1]}, sent)

# ------------------------------------------------- H) /admin/api önekiyle başlayan token
saved = (p._token, p._token_hash)
p._token = "api" + p._token[3:]
p._token_hash = AP._h(p._token)
st, hd, _, _ = req("GET", "/admin/" + p._token, headers={"X-Forwarded-For": "10.0.0.2"})
chk("'api' ile başlayan token da sayfayı açar (yol öneki karışmaz)", st == 200 and bool(cookie_of(hd)), st)
p._token, p._token_hash = saved

# ------------------------------------------------- I) yavaş istemci (slowloris)
H = srv.httpd.RequestHandlerClass
tmo = getattr(H, "timeout", None)
chk("istek işleyicisinde soket zaman aşımı var (≤ 60 sn)", isinstance(tmo, (int, float)) and 0 < tmo <= 60, tmo)
H.timeout = 1
s = socket.create_connection(("127.0.0.1", PORT), timeout=6)
s.sendall(b"GET /admin/x HTTP/1.1\r\nHost: 127.0.0.1\r\n")   # başlık hiç bitmiyor
t0 = time.time()
try:
    closed = s.recv(1024) is not None
except socket.timeout:
    closed = False
except OSError:
    closed = True
chk("başlığı bitirmeyen bağlantı zaman aşımıyla kapanır", closed and time.time() - t0 < 5, round(time.time() - t0, 1))
s.close()
s = socket.create_connection(("127.0.0.1", PORT), timeout=6)
s.sendall(b"POST /admin/api/pin HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 200000\r\n\r\n{")   # gövde damla damla
t0 = time.time()
try:
    data = s.recv(4096)
    closed = True
except socket.timeout:
    closed = False
except OSError:
    closed = True
chk("gövdeyi bitirmeyen POST zaman aşımıyla kapanır", closed and time.time() - t0 < 5, round(time.time() - t0, 1))
s.close()
H.timeout = tmo

# ------------------------------------------------- J) bilgi sızıntısı
st, hd, _, _ = req("GET", "/nonexistent")
chk("Server başlığı Python sürümünü sızdırmaz", "python" not in hd.get("server", "").lower(), hd.get("server"))
st, _, _, j = state(victim)
blob = json.dumps(j)
chk("durum yanıtında IP / token / PIN / çerez yok",
    all(x not in blob for x in (p._token, victim, "10.0.0.1", "127.0.0.1")), blob[:200])

# ------------------------------------------------- K) denetim kaydı şişirme
before = open(LOG, encoding="utf-8").read().count("action=page.token")
for i in range(150):
    req("GET", "/admin/" + "q" * 43, headers={"X-Forwarded-For": "198.18.%d.%d" % (i // 50, i % 50)})
after = open(LOG, encoding="utf-8").read().count("action=page.token")
chk("yanlış token seli denetim kaydını şişirmez (dakikada sınırlı satır)", after - before <= 40, after - before)

# ------------------------------------------------- L) sayfa: innerHTML'e kaçışsız masaüstü alanı yok
body = APG._BODY
chk("admin sayfası: g.no kaçışsız basılmaz", "'+pad2(g.no)+'" not in body)
chk("admin sayfası: satır durumu (st) sınıfa kaçışsız basılmaz", "o-row '+s+" not in body and "stamp '+s+" not in body)
chk("admin sayfası: 404 de 'oturum bitti' sayılır (eşleştirme akışı)",
    all("j._s===404" in body.split("function %s(" % fn)[1].split("\nfunction ")[0] for fn in ("pairNew", "pairPoll")))
chk("admin sayfası: eşleştirme anahtarı kalıcı depoya yazılmaz", "PAIR.key" in body and not re.search(r"(local|session)Storage\.setItem\([^)]*key", body))

# ------------------------------------------------- M) sonuç API'si: admin token sabit zamanlı karşılaştırılır
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend", "voting_server.py"),
           encoding="utf-8").read()
chk("/api/results admin token'ı compare_digest ile", "tokens[0] != server.admin_token" not in src
    and "compare_digest" in src.split('"/api/results"')[1][:600])
st, _, _, j = req("GET", "/api/results?t=" + srv.admin_token)
st2, _, _, _ = req("GET", "/api/results?t=" + srv.admin_token[:-1] + "x")
chk("/api/results: doğru token 200, yanlış 403", st == 200 and st2 == 403, (st, st2))

# ------------------------------------------------- N) aynı kökenden (oy sayfası XSS'i) admin API'si
# SameSite aynı kökende korumaz; çerez Path=/admin olduğundan oy sayfasındaki bir betiğin
# fetch('/admin/api/...') isteği çerezi TAŞIR. Sabit bir başlık ("1") yetmez: başlık değeri
# oturuma özgü ve yalnız üst düzey gezinmeyle açılan sayfada.
st, _, _, _ = req("GET", "/admin/api/state", headers=api_h(victim, extra={"X-JamDeck-Admin": "1"}))
chk("aynı köken betiği: sabit başlık '1' + geçerli çerez → 403", st == 403, st)
st, _, _, _ = req("POST", "/admin/api/cmd", {"action": "vote.open", "args": {}},
                  api_h(victim, extra={"X-JamDeck-Admin": "1", "Sec-Fetch-Site": "same-origin"}))
chk("aynı köken betiği: komut (vote.open) → 403", st == 403, st)
other = login("10.0.0.77")
st, _, _, _ = req("GET", "/admin/api/state", headers=api_h(victim, extra={"X-JamDeck-Admin": CSRF[other]}))
chk("başka oturumun CSRF değeri geçmez", st == 403, st)
for mode, dest in (("cors", "empty"), ("no-cors", "empty"), ("same-origin", "empty"), ("navigate", "iframe"),
                   ("navigate", "object"), ("no-cors", "script")):
    st, _, body, _ = req("GET", "/admin/", headers={"Cookie": "jd_admin=" + victim, "Sec-Fetch-Mode": mode,
                                                    "Sec-Fetch-Dest": dest, "Sec-Fetch-Site": "same-origin"})
    chk("sayfa fetch/iframe ile okunamaz (mode=%s dest=%s) → 404, CSRF yok" % (mode, dest),
        st == 404 and CSRF[victim].encode() not in body, st)
st, _, body, _ = req("GET", "/admin/", headers={"Cookie": "jd_admin=" + victim, "Sec-Fetch-Mode": "navigate",
                                                "Sec-Fetch-Dest": "document", "Sec-Fetch-Site": "none"})
chk("üst düzey gezinme (yenileme) → 200 + oturumun CSRF değeri", st == 200 and CSRF[victim].encode() in body, st)
st, _, body, _ = req("GET", "/admin/" + p._token, headers={"Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty",
                                                           "X-Forwarded-For": "10.0.0.31"})
chk("token bağlantısı da fetch ile oturum açmaz", st == 404, st)

api.stopVoting()
print("\n%d/%d passed" % (P, P + F))
sys.exit(1 if F else 0)
