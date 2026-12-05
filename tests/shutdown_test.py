"""Uygulama kapanışı: bekleyen oylar diske yazılır, Funnel kapatılır, oyun durdurulur.
Uçtan uca testte bulundu: kapanışta hiçbir şey kapatılmıyordu (son ~1.5 sn'nin oyları
kaybolabiliyordu). Çalıştır: python tests/shutdown_test.py"""
import json
import os
import sys
import tempfile
import urllib.request

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_shutdown_")
sys.path.insert(0, ".")
import backend.api as A  # noqa: E402
import backend.voting_server as VS  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


api = A.JamDeckAPI()
api._emit = lambda e, p: None
cfg = api._load_config()
cfg["voting"]["port"] = 8851
cfg["voting"]["groups"]["audience"]["access"] = "open"
cfg["voting"]["rateLimit"] = {"enabled": False}
api.saveConfig(cfg)
r = api.startVoting()
chk("oylama başladı", r.get("ok") is True)
api._voting.set_current({"id": "g1", "name": "Oyun"})
tok = r["group_tokens"]["audience"]
body = json.dumps({"t": tok, "game_id": "g1", "voter": "v1", "scores": {"overall": 9}}).encode()
req = urllib.request.Request(f"http://127.0.0.1:{r['port']}/api/vote", data=body, headers={"Content-Type": "application/json"})
chk("oy kabul edildi", urllib.request.urlopen(req).status == 200)
# oy HENÜZ diske yazılmadı (flush 1.5 sn'de bir) — hemen kapat
on_disk_before = json.load(open(VS.VOTES_FILE, encoding="utf-8")) if os.path.exists(VS.VOTES_FILE) else []

# Funnel açıkmış gibi davran: funnel_stop çağrısını yakala (gerçek tailscale yok)
calls = []
api._tunnel = True
api._tun = lambda: type("T", (), {"funnel_stop": staticmethod(lambda port=None: calls.append(port))})

steps = api.shutdown()
on_disk = json.load(open(VS.VOTES_FILE, encoding="utf-8"))
chk("kapanışta bekleyen oy diske yazıldı", len(on_disk) == 1 and on_disk[0]["voter"] == "v1",
    f"önce={len(on_disk_before)} sonra={len(on_disk)}")
chk("oylama sunucusu durdu", not api._voting.is_running)
chk("Funnel kendi portuyla kapatıldı (senkron)", calls == [8851], str(calls))
chk("tüm kapanış adımları çalıştı", steps == ["game", "voting", "tunnel", "countdown"], str(steps))
chk("ikinci kez kapatmak güvenli", isinstance(api.shutdown(), list))
print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
