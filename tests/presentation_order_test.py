# -*- coding: utf-8 -*-
"""Sunum sırası + oylamayı kapatma (Sonuçlandır) — arka uç.

- setPresentationOrder kalıcı (config.presentation.order), yeniden taramada yeni oyun sona,
  silinen düşer (_effective_order)
- /api/current oyunlara SUNUM sıra numarası (no) + takım ekler; sıra değişince numara değişir
- oylar oyun KİMLİĞİNE bağlıdır: sıra değişince oy başka oyuna kaymaz
- finalizeVoting → POST /api/vote 409 "closed"; reopenVoting → yeniden kabul; durum kalıcı
- resetVotes oylamayı yeniden açar
Gerçek veri klasörüne dokunmaz (LOCALAPPDATA geçici dizin). Çalıştır: python tests/presentation_order_test.py
"""
import os
import sys
import json
import tempfile
import urllib.request
import urllib.error

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_order_")
sys.path.insert(0, ".")
import backend.api as A  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
        print(f"PASS  {name}" + (f" — {extra}" if extra else ""))
    else:
        F += 1
        print(f"FAIL  {name}" + (f" — {extra}" if extra else ""))


api = A.JamDeckAPI()
api._emit = lambda e, p: None


def fake_scan(ids):
    api._games = {gid: {"folder": "", "candidates": [], "name": gid.upper(), "cover_path": None,
                        "web": False, "index_dir": None, "platform": "windows",
                        "runnable": True, "custom": None} for gid in ids}


# ---------------------------------------------------------------- sıra kalıcılığı
fake_scan(["a", "b", "c", "d"])
chk("varsayılan sıra = tarama sırası", api._effective_order() == ["a", "b", "c", "d"])
r = api.setPresentationOrder(["c", "a", "d", "b"], {"c": "Team C", "a": "Team A"})
chk("setPresentationOrder ok", isinstance(r, dict) and r.get("ok") is not False, r)
cfg = json.load(open(A.CONFIG_FILE, encoding="utf-8"))
chk("sıra config'e yazıldı", cfg.get("presentation", {}).get("order") == ["c", "a", "d", "b"],
    cfg.get("presentation"))
api2 = A.JamDeckAPI()
api2._games = api._games
chk("yeni süreçte sıra geri gelir", api2._effective_order() == ["c", "a", "d", "b"])
# yeniden tarama: b silindi, e yeni
fake_scan(["a", "c", "d", "e"])
chk("yeniden tarama: silinen düşer, yeni sona", api._effective_order() == ["c", "a", "d", "e"],
    api._effective_order())
chk("bozuk girdi temizlenir", A.JamDeckAPI._clean_order(["x", "x", 3, "", None, "y"]) == ["x", "y"])
api.setPresentationOrder([])
chk("[] = varsayılan sıraya dön", api._effective_order() == ["a", "c", "d", "e"])
chk("export: presentation config'te", "presentation" in api._load_config())

# ---------------------------------------------------------------- canlı sunucu
fake_scan(["g1", "g2", "g3"])
api.saveConfig(dict(api._load_config(), voting=dict(api._load_config()["voting"], port=8813,
                                                    rateLimit={"enabled": False})))
res = api.startVoting()
chk("oylama başladı", res.get("ok") is True, res.get("error"))
vs = api._voting
try:
    base = f"http://127.0.0.1:{vs.port}"
    grp = None
    for tok, g in vs.tokens.items():
        if (vs.config.get("groups", {}).get(g, {}) or {}).get("access") == "open":
            grp, atok = g, tok
            break
    chk("açık erişimli grup bulundu", grp is not None, grp)
    for gid in ["g1", "g2", "g3"]:
        vs.set_current({"id": gid, "name": gid.upper()})
    api.setPresentationOrder(["g3", "g1", "g2"], {"g3": "Studio Three"})

    def current():
        with urllib.request.urlopen(f"{base}/api/current?t={atok}&voter=v1") as resp:
            return json.loads(resp.read().decode())

    def vote(gid, voter="v1", val=7):
        cats = [c["id"] for c in vs.config.get("categories", []) if c.get("enabled", True)]
        body = json.dumps({"t": atok, "game_id": gid, "voter": voter,
                           "scores": {c: val for c in cats}}).encode()
        req = urllib.request.Request(f"{base}/api/vote", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    cur = current()
    nos = {g["id"]: g.get("no") for g in cur.get("games", [])}
    chk("/api/current oyunlarda sunum numarası", nos == {"g3": 1, "g1": 2, "g2": 3}, nos)
    teams = {g["id"]: g.get("team") for g in cur.get("games", [])}
    chk("/api/current takım adı", teams.get("g3") == "Studio Three" and not teams.get("g1"), teams)
    chk("/api/current closed=False", cur.get("closed") is False)

    s1, d1 = vote("g1")
    chk("oy kabul (g1)", s1 == 200 and d1.get("ok"), f"{s1} {d1}")
    # sırayı değiştir → numara değişir, oy kaymaz
    api.setPresentationOrder(["g1", "g2", "g3"])
    nos2 = {g["id"]: g.get("no") for g in current().get("games", [])}
    chk("sıra değişince numara güncellenir", nos2 == {"g1": 1, "g2": 2, "g3": 3}, nos2)
    voted = sorted({v.get("game_id") for v in vs.votes})
    chk("oy kimliğe bağlı, kaymadı", voted == ["g1"], voted)

    # setUpcoming → ara kart / telefon
    api.setUpcoming("g2")
    up = current().get("upcoming")
    chk("upcoming = sıradaki oyun + numara", bool(up) and up.get("id") == "g2" and up.get("no") == 2, up)

    # Sonuçlandır = kapat
    r = api.finalizeVoting()
    chk("finalizeVoting ok", r.get("ok") and r.get("closed") is True, r)
    s2, d2 = vote("g2", voter="v2")
    chk("kapalıyken oy RED 409 closed", s2 == 409 and d2.get("error") == "closed", f"{s2} {d2}")
    chk("getVotingStatus closed", api.getVotingStatus().get("closed") is True)
    chk("getResults closed", api.getResults().get("closed") is True)
    chk("/api/current closed=True (telefon)", current().get("closed") is True)
    chk("kapanış kalıcı (dosya)", api._vs_mod().load_voting_closed() is True)
    r = api.reopenVoting()
    chk("reopenVoting ok", r.get("ok") and r.get("closed") is False, r)
    s3, d3 = vote("g2", voter="v2")
    chk("yeniden açınca oy kabul", s3 == 200 and d3.get("ok"), f"{s3} {d3}")
    # resetVotes kapalı oylamayı açar
    api.finalizeVoting()
    api.resetVotes()
    chk("resetVotes oylamayı yeniden açar", api.getVotingStatus().get("closed") is False)
finally:
    api.stopVoting()

print(f"\n{P}/{P+F} passed")
sys.exit(1 if F else 0)
