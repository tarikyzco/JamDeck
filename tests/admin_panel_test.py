# -*- coding: utf-8 -*-
"""Telefondan yönetim paneli — güvenlik ve sözleşme testleri (gerçek VotingServer + JamDeckAPI).

Masaüstü arayüzü yerine sahte pencere: _emit'in evaluate_js'i olayları kaydeder, "admin:cmd"e
masaüstü gibi adminAck ile yanıt verir. Tünel sahte başlıklarla (X-Forwarded-For/-Proto) sınanır;
hiçbir tailscale komutu çalışmaz. Veri geçici LOCALAPPDATA'da. Sunucu yalnız 127.0.0.1.
Çalıştır: python tests/admin_panel_test.py
"""
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import time

TMP = tempfile.mkdtemp(prefix="jd_admin_")
os.environ["LOCALAPPDATA"] = TMP
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
import api as API  # noqa: E402
import voting_server as VS  # noqa: E402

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
    """evaluate_js'i yakalar; admin:cmd'ye masaüstü gibi (ayrı iş parçacığında) onay verir."""
    def __init__(self):
        self.events = []
        self.reply = {"ok": True}
        self.delay = 0.0
        self.silent = False
        self.api = None

    def evaluate_js(self, js):
        m = EV_RE.match(js)
        ev, payload = json.loads(m.group(1)), json.loads(m.group(2))
        self.events.append((ev, payload))
        if ev == "admin:cmd" and not self.silent:
            def ack():
                time.sleep(self.delay)
                self.api.adminAck(payload["id"], dict(self.reply))
            threading.Thread(target=ack, daemon=True).start()

    def of(self, ev):
        return [p for e, p in self.events if e == ev]


api = API.JamDeckAPI()
win = FakeWindow()
win.api = api
api.set_window(win)
GAMES = ["g%d" % i for i in range(6)]
api._games = {g: {"id": g, "name": "Game " + g} for g in GAMES}
api._games["foreign-x"] = {"id": "foreign-x", "name": "x"}
cfg = api._load_config()
cfg["voting"]["port"] = 18971
cfg["voting"]["rateLimit"] = {"enabled": False}
api.saveConfig(cfg)
res = api.startVoting()
assert res.get("ok"), res
PORT = res["port"]
VOTER_TOKEN = res["group_tokens"]["audience"]
srv = api._voting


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


ORIGIN = "http://127.0.0.1:%d" % PORT


CSRF = {}   # çerez → sayfaya gömülü oturum CSRF değeri (X-JamDeck-Admin başlığı)


def api_h(cookie, origin=ORIGIN, extra=None):
    h = {"X-JamDeck-Admin": CSRF.get(cookie, "1"), "Cookie": "jd_admin=" + cookie}
    if origin:
        h["Origin"] = origin
    h.update(extra or {})
    return h


def open_session(token, ip=None, extra=None):
    h = dict(extra or {})
    if ip:
        h["X-Forwarded-For"] = ip
    st, hd, body, _ = req("GET", "/admin/" + token, headers=h)
    sid = None
    for c in hd["_setcookies"]:
        m = re.match(r"jd_admin=([^;]*)", c)
        if m:
            sid = m.group(1)
    m = re.search(rb'CSRF="([^"]+)"', body or b"")
    if sid and m:
        CSRF[sid] = m.group(1).decode()
    return st, hd, body, sid


def pair(sid, ip="10.0.0.1"):
    """Telefon: bağlanma isteği aç → (durum, json)."""
    st, _, _, j = req("POST", "/admin/api/pair", {}, api_h(sid, extra={"X-Forwarded-For": ip}))
    return st, j


def req_id(code):
    """Masaüstü kartında bu kodun isteği (organizatör kendi telefonundaki kodu bulur)."""
    for r in api.adminInfo()["requests"]:
        if r["code"] == code:
            return r["id"]
    return None


def claim(sid, key, ip="10.0.0.1"):
    """Telefon: onaylanan isteği sahiplen → (durum, json, yeni çerez)."""
    st, hd, _, j = req("POST", "/admin/api/claim", {"key": key}, api_h(sid, extra={"X-Forwarded-For": ip}))
    new = None
    for c in hd["_setcookies"]:
        m = re.match(r"jd_admin=([^;]+)", c)
        if m:
            new = m.group(1)
            CSRF[new] = CSRF.get(sid, "")
    return st, j, new


def login(token, ip="10.0.0.1"):
    st, hd, body, sid = open_session(token, ip)
    st2, j = pair(sid, ip)
    assert st2 == 200 and j["ok"], (st2, j)
    r = api.adminApprove(req_id(j["code"]))
    assert r["result"]["ok"], r
    st3, j3, new = claim(sid, j["key"], ip)
    assert st3 == 200 and j3["ok"] and new, (st3, j3)
    return new


def cmd(sid, action, args=None, ip="10.0.0.1"):
    return req("POST", "/admin/api/cmd", {"action": action, "args": args or {}}, api_h(sid, extra={"X-Forwarded-For": ip}))


# ---------------------------------------------------------------- 1) kapalıyken 404
st_unknown, _, body_unknown, _ = req("GET", "/nonexistent")
for m, p in (("GET", "/admin"), ("GET", "/admin/abcdefghijklmnopqrstuvwxyz0123456789"), ("GET", "/admin/api/state"),
             ("POST", "/admin/api/cmd"), ("POST", "/admin/api/pair"), ("POST", "/admin/api/claim"), ("OPTIONS", "/admin/api/cmd")):
    st, hd, body, _ = req(m, p, body={} if m == "POST" else None)
    chk("kapalı panel: %s %s → 404 (bilinmeyen yolla aynı gövde)" % (m, p), st == 404 and body == body_unknown, st)

# ---------------------------------------------------------------- 2) açılış
info = api.adminSetEnabled(True)
TOKEN = api._admin_p._token
chk("açılınca bilgi: token adminInfo'da AÇIKTA değil (yalnız bağlantı içinde)", "token" not in info and TOKEN in (info.get("localUrl") or ""))
chk("token 256 bit (token_urlsafe(32))", len(TOKEN) >= 43)
chk("masaüstü bilgisi PIN / gizli değer taşımaz", "pin" not in info and "locked" not in info and info["requests"] == [])
aj = json.load(open(os.path.join(TMP, "JamDeck", "data", "admin.json"), encoding="utf-8"))
raw_admin_json = json.dumps(aj)
chk("admin.json yalnız özet tutar (ham token yok)", TOKEN not in raw_admin_json and len(aj["tokenHash"]) == 64)

# ---------------------------------------------------------------- 3) yanlış / eski / seyirci token
for bad in ("x" * 43, TOKEN[:-1] + ("A" if TOKEN[-1] != "A" else "B"), VOTER_TOKEN, TOKEN + "/extra", "../" + TOKEN):
    st, _, body, sid = open_session(bad)
    chk("yanlış token → 404, çerez yok: %r" % bad[:12], st == 404 and sid is None and body == body_unknown, st)
st, _, _, _ = req("GET", "/admin")
chk("çerezsiz /admin → 404", st == 404)

# ---------------------------------------------------------------- 4) doğru token: çerez + başlıklar
st, hd, body, sid = open_session(TOKEN)
page = body.decode("utf-8")
ck = hd["_setcookies"][0] if hd["_setcookies"] else ""
chk("doğru token → 200 + oturum çerezi", st == 200 and sid)
chk("çerez HttpOnly + SameSite=Strict + Path=/admin", "HttpOnly" in ck and "SameSite=Strict" in ck and "Path=/admin" in ck, ck)
chk("düz http'de Secure yok", "Secure" not in ck)
_, hd_s, _, _ = open_session(TOKEN, extra={"X-Forwarded-Proto": "https"})
chk("tünel (X-Forwarded-Proto: https) → Secure", any("Secure" in c for c in hd_s["_setcookies"]), hd_s["_setcookies"])
csp = hd.get("content-security-policy", "")
nonce = re.search(r"'nonce-([^']+)'", csp)
chk("CSP: nonce'lu betik, frame-ancestors 'none', default-src 'none'",
    nonce and "frame-ancestors 'none'" in csp and "default-src 'none'" in csp and "unsafe-eval" not in csp, csp)
chk("başlıklar: no-store, no-referrer, X-Frame-Options DENY, nosniff, CORS yok",
    "no-store" in hd.get("cache-control", "") and hd.get("referrer-policy") == "no-referrer"
    and hd.get("x-frame-options") == "DENY" and hd.get("x-content-type-options") == "nosniff"
    and "access-control-allow-origin" not in hd)
scripts = re.findall(r"<script([^>]*)>", page)
chk("her <script> nonce taşır", scripts and all('nonce="%s"' % nonce.group(1) in s for s in scripts), scripts)
chk("sayfa dış kaynak yüklemez", not re.search(r'(src|href)="(https?:)?//', page) and "@import" not in page)
chk("sayfa token'ı içermez", TOKEN not in page)
chk("satır içi olay özniteliği yok", not re.search(r"\son[a-z]+=\"", page))
chk("adres çubuğu temizleniyor (replaceState)", "history.replaceState" in page)

# ---------------------------------------------------------------- 5) CSRF / başlık / Origin
st, _, _, j = req("GET", "/admin/api/state", headers={"Cookie": "jd_admin=" + sid})
chk("başlıksız GET → 403", st == 403)
st, _, _, j = req("POST", "/admin/api/pair", {}, {"Cookie": "jd_admin=" + sid, "Origin": ORIGIN})
chk("başlıksız POST → 403", st == 403)
st, _, _, j = req("POST", "/admin/api/pair", {}, api_h(sid, origin=None))
chk("Origin'siz POST → 403", st == 403)
for o in ("http://evil.example", "http://127.0.0.1:1", "null", "https://127.0.0.1:%d" % PORT + "/x"):
    st, _, _, j = req("POST", "/admin/api/pair", {}, api_h(sid, origin=o))
    chk("yanlış Origin %s → 403" % o, st == 403, st)
st, _, _, j = req("POST", "/admin/api/pair", {}, api_h(sid, extra={"Sec-Fetch-Site": "cross-site"}))
chk("Sec-Fetch-Site: cross-site → 403", st == 403)
st, _, _, j = req("POST", "/admin/api/pair", {}, api_h("", extra={}))
chk("çerezsiz POST → 404 (oturumsuz API varlığını sızdırmaz)", st == 404)
st, _, _, j = req("POST", "/admin/api/pair", None, api_h(sid, extra={"Content-Type": "text/plain"}), raw=b"{}")
chk("text/plain gövde → 400 (form CSRF yok)", st == 400)
st, _, _, j = req("POST", "/admin/api/pair", None, api_h(sid, extra={"Content-Type": "application/json"}), raw=b"[1,2]")
chk("dizi gövde → 400", st == 400)
st, _, _, j = req("POST", "/admin/api/pair", None, api_h(sid, extra={"Content-Type": "application/json"}), raw=b"{" + b" " * 40000 + b"}")
chk("dev gövde → 400", st == 400)
chk("CSRF reddedilen istekler bağlanma isteği AÇMAZ", api.adminInfo()["requests"] == [])

# ---------------------------------------------------------------- 6) onay öncesi
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("onaysız durum → 401 pair (istek yok)", st == 401 and j["error"] == "pair" and j["status"] == "none", j)
st, _, _, j = cmd(sid, "present.select", {"gameId": GAMES[1]})
chk("onaysız komut → 401", st == 401)
st, _, _, _ = req("POST", "/admin/api/pin", {"pin": "123456"}, api_h(sid))
chk("eski PIN ucu yok → 404", st == 404)

# ---------------------------------------------------------------- 7) eşleştirme: kod telefonda, onay masaüstünde
win.events.clear()
st, j = pair(sid, "10.0.0.5")
code, key = j.get("code"), j.get("key")
chk("bağlanma isteği → 4 haneli kod + anahtar", st == 200 and bool(re.fullmatch(r"\d{4}", code or "")) and len(key or "") >= 24, j)
info = api.adminInfo()
chk("masaüstü kartında bekleyen istek: kod + cihaz özeti", len(info["requests"]) == 1 and info["requests"][0]["code"] == code
    and "key" not in json.dumps(info) and key not in json.dumps(info), info["requests"])
chk("masaüstüne admin:pair olayı", len(win.of("admin:pair")) == 1)
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("durum: bekliyor + kendi kodu", st == 401 and j["status"] == "pending" and j["code"] == code and "key" not in j, j)
st, j2, new = claim(sid, key, "10.0.0.5")
chk("onaysız sahiplenme → bekliyor, çerez yok", st == 409 and j2["error"] == "pending" and new is None, j2)
rid = req_id(code)
chk("onay (yalnız köprü) → ok", api.adminApprove(rid)["result"]["ok"])
chk("aynı isteğe ikinci onay → gone", api.adminApprove(rid)["result"]["error"] == "gone")
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("onaylandı ama sahiplenilmedi: oturum hâlâ yetkisiz", st == 401 and j["status"] == "approved", j)
st, j2, new = claim(sid, "x" * 32, "10.0.0.5")
chk("yanlış anahtarla sahiplenme → yetki yok", st == 409 and new is None, j2)
st, j2, new = claim(sid, key, "10.0.0.5")
chk("doğru anahtar → ok + YENİ çerez", st == 200 and j2["ok"] and new and new != sid, j2)
st, _, _, _ = req("GET", "/admin/api/state", headers=api_h(sid))
chk("eski çerez artık geçersiz", st == 404, st)
sid = new
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("yeni çerez → durum 200", st == 200 and j["ok"])
chk("cihaz listesinde 1 cihaz", api.adminInfo()["devices"] == 1 and len(api.adminInfo()["deviceList"]) == 1)
# ret + bekleme
_, _, _, s2 = open_session(TOKEN, "7.7.7.7")
st, j = pair(s2, "7.7.7.7")
chk("ret: masaüstü reddeder", api.adminReject(req_id(j["code"]))["result"]["ok"])
st, j2, _ = claim(s2, j["key"], "7.7.7.7")
chk("reddedilen telefon net durum alır", j2["error"] == "rejected", j2)
st, j3 = pair(s2, "7.7.7.7")
chk("reddedilen IP bekleme süresinde yeni istek açamaz", st == 429 and j3["error"] == "cooldown" and j3["wait"] > 0, j3)

# ---------------------------------------------------------------- 8) yenile: eski token ve tüm oturumlar ölür
old_token = TOKEN
api.adminRegenerate()
TOKEN = api._admin_p._token
chk("yenile: yeni token", TOKEN != old_token and api.adminInfo()["requests"] == [])
st, _, _, _ = open_session(old_token)
chk("eski token → 404", st == 404)
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("yenileyince eski oturum düşer → 404", st == 404, (st, j))
sid = login(TOKEN)
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("eşleşen cihaz → durum 200", st == 200 and j["ok"])
chk("cihaz sayısı 1", api.adminInfo()["devices"] == 1)
chk("durum yanıtında token yok", TOKEN not in json.dumps(j))

# ---------------------------------------------------------------- 9) yetki ayrımı
st, _, _, j = req("POST", "/admin/api/cmd", {"action": "vote.open", "args": {}, "t": VOTER_TOKEN},
                  {"X-JamDeck-Admin": "1", "Origin": ORIGIN, "Content-Type": "application/json"})
chk("seyirci token'ıyla (çerezsiz) admin API → 404", st == 404)
st, _, _, j = req("GET", "/admin/api/state?t=" + VOTER_TOKEN, headers={"X-JamDeck-Admin": "1"})
chk("seyirci token'ı sorguda: durum → 404", st == 404)
st, _, _, j = req("POST", "/api/vote", {"game_id": "g1", "voter": "v1", "scores": {"overall": 5}}, {"Cookie": "jd_admin=" + sid})
chk("admin çerezi oy yolunda anlam taşımaz (token yok → 400)", st == 400, (st, j))
st, _, _, j = req("GET", "/api/results?t=" + TOKEN)
chk("admin token'ı seyirci/sonuç API'sinde geçersiz → 403", st == 403)

# ---------------------------------------------------------------- 10) parametre doğrulama
desk_report()
bad_cases = [
    ("rm.rf", {}, "unknown_action"), ("present.launch", {"gameId": "g1"}, "unknown_action"),
    ("updateApp", {}, "unknown_action"), ("vote.reset", {}, "unknown_action"),
    ("present.start", {"gameId": "../../Windows/System32/cmd.exe"}, "unknown_game"),
    ("present.start", {"gameId": "C:\\Windows\\notepad.exe"}, "unknown_game"),
    ("present.start", {"gameId": "g1; calc.exe"}, "unknown_game"),
    ("present.start", {"gameId": ["g1"]}, "unknown_game"),
    ("present.start", {"gameId": "nope"}, "unknown_game"),
    ("present.start", {"gameId": "g1", "minutes": 999}, "bad_minutes"),
    ("present.start", {"gameId": "g1", "minutes": "5"}, "bad_minutes"),
    ("present.start", {"gameId": "g1", "minutes": True}, "bad_minutes"),
    ("present.start", {"gameId": "g1", "minutes": 0}, "bad_minutes"),
    ("present.order", {"order": GAMES + [GAMES[0]]}, "bad_order"),
    ("present.order", {"order": GAMES[:-1]}, "bad_order"),
    ("present.order", {"order": GAMES[:-1] + ["foreign-x"]}, "bad_order"),
    ("present.order", {"order": GAMES[:-1] + ["evil"]}, "bad_order"),
    ("present.order", {"order": "g1,g2"}, "bad_order"),
    ("stage.show", {"view": "file:///C:/"}, "bad_view"),
    ("stage.show", {"view": "setup"}, "bad_view"),
    ("stage.show", {"view": "qr", "group": "yok-boyle-grup"}, "bad_group"),
    ("stage.show", {"view": "qr", "group": 7}, "bad_group"),
    ("stage.show", {"view": "present", "group": "audience"}, "bad_group"),
    ("cer.start", {"depth": "3"}, "bad_depth"), ("cer.start", {"depth": 0}, "bad_depth"),
    ("cer.start", {"depth": 101}, "bad_depth"), ("cer.start", {"depth": True}, "bad_depth"),
    ("cd.start", {"hours": 0}, "bad_hours"), ("cd.start", {"hours": 1e9}, "bad_hours"),
    ("cd.start", {"hours": float("nan")}, "bad_hours"),
    ("present.close", {}, "confirm"), ("vote.close", {}, "confirm"), ("cd.stop", {"confirm": "yes"}, "confirm"),
]
n_cmd_before = len(win.of("admin:cmd"))
for action, args, err in bad_cases:
    try:
        st, _, _, j = cmd(sid, action, args)
    except ValueError:
        st, j = None, None
    chk("reddedilir: %s %s → %s" % (action, json.dumps(args, allow_nan=True)[:50], err), st == 400 and j and j.get("error") == err, (st, j))
chk("reddedilen hiçbir komut masaüstüne gitmedi", len(win.of("admin:cmd")) == n_cmd_before)
st, _, _, j = req("POST", "/admin/api/cmd", {"action": "present.select"}, api_h(sid))
chk("args yok → doğrulama (unknown_game)", st == 400 and j["error"] == "unknown_game")
st, _, _, j = req("POST", "/admin/api/cmd", {"action": "present.select", "args": "x"}, api_h(sid))
chk("args nesne değil → 400", st == 400)

# ---------------------------------------------------------------- 11) eylemler masaüstüne olay olarak gider
good = [
    ("present.select", {"gameId": "g2", "path": "C:\\evil", "cmd": "calc"}, {"gameId": "g2"}),
    ("present.start", {"gameId": "g1", "minutes": 4.3}, {"gameId": "g1", "minutes": 4.5}),
    ("timer.start", {}, {}),
    ("present.finish", {}, {}),
    ("present.skip", {"gameId": "g3"}, {"gameId": "g3"}),
    ("present.undefer", {"gameId": "g3"}, {"gameId": "g3"}),
    ("present.order", {"order": list(reversed(GAMES))}, {"order": list(reversed(GAMES))}),
    ("present.close", {"confirm": True}, {}),
    ("stage.show", {"view": "qr"}, {"view": "qr"}),
    ("stage.show", {"view": "qr", "group": "audience"}, {"view": "qr", "group": "audience"}),
    ("results.open", {}, {}),
    ("cer.start", {"depth": 3}, {"depth": 3}),
    ("cer.next", {}, {}), ("cer.prev", {}, {}), ("cer.all", {}, {}), ("cer.exit", {}, {}),
    ("cd.start", {"hours": 24}, {"hours": 24.0}),
    ("cd.stop", {"confirm": True}, {}),
]
for action, args, want in good:
    desk_report()
    before = len(win.of("admin:cmd"))
    st, _, _, j = cmd(sid, action, args)
    sent = win.of("admin:cmd")[before:]
    chk("%s → masaüstüne olay + 200 + yeni durum" % action,
        st == 200 and j["ok"] and "state" in j and len(sent) == 1 and sent[0]["action"] == action and sent[0]["args"] == want,
        (st, j and j.get("error"), sent and sent[0].get("args")))

# masaüstü hata döndürürse iç ayrıntı sızmaz
win.reply = {"ok": False, "error": "Traceback (most recent call last): C:\\secret\\path"}
desk_report()
st, _, _, j = cmd(sid, "cer.next")
chk("masaüstü hatası temizlenir (iç ayrıntı sızmaz)", st == 409 and j["error"] == "failed", j)
win.reply = {"ok": True}
# yanıtsız masaüstü → zaman aşımı
api._admin_p.CMD_TIMEOUT = 0.5
win.silent = True
desk_report()
st, _, _, j = cmd(sid, "cer.next")
chk("masaüstü yanıtsız → timeout", st == 409 and j["error"] == "timeout", j)
win.silent = False
# bayat masaüstü raporu → no_desktop
api._admin_p._desk_ts = time.time() - 60
st, _, _, j = cmd(sid, "cer.next")
chk("masaüstü 15 sn'dir bildirmedi → no_desktop", j["error"] == "no_desktop", j)
api._admin_p.CMD_TIMEOUT = 6.0
# sahnede oyun varken başka sunum başlatılamaz
api.adminReport({"liveId": "g1", "games": [{"id": g} for g in GAMES]})
st, _, _, j = cmd(sid, "present.start", {"gameId": "g2"})
chk("sahnede oyun varken başlat → live", j["error"] == "live", j)
desk_report()
# çift dokunma: ikinci komut meşgul
win.delay = 0.8
out = {}
t1 = threading.Thread(target=lambda: out.setdefault("a", cmd(sid, "cer.next")))
t1.start()
time.sleep(0.2)
st2, _, _, j2 = cmd(sid, "cer.prev")
t1.join()
chk("eşzamanlı ikinci komut → 409 busy", st2 == 409 and j2["error"] == "busy" and out["a"][0] == 200, (st2, j2))
win.delay = 0.0

# ---------------------------------------------------------------- 12) oylama kapat/aç = api durumu
st, _, _, j = cmd(sid, "vote.close", {"confirm": True})
chk("oy yokken kapat → no_votes", j["error"] == "no_votes", j)
srv.set_current({"id": "g1", "name": "Game g1"})
st, _, _, j = req("POST", "/api/vote", {"t": VOTER_TOKEN, "game_id": "g1", "voter": "v1", "scores": {"overall": 7}})
chk("seyirci oyu kabul", st == 200, j)
n_sync = len(win.of("admin:sync"))
st, _, _, j = cmd(sid, "vote.close", {"confirm": True})
chk("vote.close → sunucu kapalı + kalıcı + masaüstüne admin:sync",
    st == 200 and srv.closed and VS.load_voting_closed() and win.of("admin:sync")[n_sync:] == [{"closed": True}], j)
chk("durumda oylama kapalı", j["state"]["voting"]["closed"] is True and j["state"]["voting"]["people"] == 1)
st, _, _, j = req("POST", "/api/vote", {"t": VOTER_TOKEN, "game_id": "g1", "voter": "v2", "scores": {"overall": 7}})
chk("kapalıyken oy → 409", st == 409)
st, _, _, j = cmd(sid, "vote.open")
chk("vote.open → açık", st == 200 and not srv.closed and win.of("admin:sync")[-1] == {"closed": False})
chk("durumda puan/sıralama yok", "weighted" not in json.dumps(j["state"]) and "score" not in json.dumps(j["state"]))

# ---------------------------------------------------------------- 13) denetim kaydı
log = open(os.path.join(TMP, "JamDeck", "data", "app.log"), encoding="utf-8").read()
chk("denetim kaydı: eylem + cihaz + IP", re.search(r"\[admin\] action=cmd\.present\.start device=[0-9a-f]{8} ip=10\.0\.0\.1 result=ok", log) is not None)
chk("denetim kaydı: istek, onay, ret, sahiplenme", all(x in log for x in ("action=pair.request", "action=pair.approve",
                                                                         "action=pair.reject", "action=pair.claim")))
chk("denetim kaydında token / çerez / anahtar / kod yok",
    all(s not in log for s in (TOKEN, old_token, sid, key)) and ("result=" + code) not in log and (" " + code + " ") not in log)

# ---------------------------------------------------------------- 14) hız sınırı
api._admin_p.REQ_PER_MIN_IP = 3
codes = [req("GET", "/admin/" + "k" * 43, headers={"X-Forwarded-For": "8.8.4.4"})[0] for _ in range(5)]
chk("IP başına istek sınırı → 429", codes[-1] == 429 and 404 in codes, codes)
api._admin_p.REQ_PER_MIN_IP = 300
sid_rl = login(TOKEN, "8.8.4.5")
api._admin_p.REQ_PER_MIN_SESSION = 3
codes = [req("GET", "/admin/api/state", headers=api_h(sid_rl, extra={"X-Forwarded-For": "8.8.4.4"}))[0] for _ in range(5)]
chk("yetkili oturum başına istek sınırı → 429", codes[-1] == 429 and 200 in codes, codes)
api._admin_p.REQ_PER_MIN_SESSION = 600

# ---------------------------------------------------------------- 15) sunucu yeniden başlasa da panel durur; kapatınca hepsi 404
api.stopVoting()
res = api.startVoting()
PORT = res["port"]
ORIGIN = "http://127.0.0.1:%d" % PORT
st, _, _, j = req("GET", "/admin/api/state", headers=api_h(sid))
chk("oylama sunucusu yeniden başladı: oturum geçerli", st == 200, st)
api.adminSetEnabled(False)
st, _, _, _ = req("GET", "/admin/api/state", headers=api_h(sid))
st2, _, _, _ = open_session(TOKEN)
chk("kapatınca oturum ve token → 404", st == 404 and st2 == 404)
api.adminSetEnabled(True)
st, _, _, _ = open_session(TOKEN)
chk("yeniden açınca eski token yine geçersiz", st == 404 and api._admin_p._token != TOKEN)

api.stopVoting()
print("\n%d/%d passed" % (P, P + F))
sys.exit(1 if F else 0)
