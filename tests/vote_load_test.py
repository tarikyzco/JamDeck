"""Oylama sunucusu kalabalık dayanıklılığı + girdi güvenliği.

- Eşzamanlı bağlantı patlaması (QR'ı aynı anda okutan / oyu aynı anda gönderen
  kalabalık): listen backlog 5 iken bağlantıların çoğu REDDEDİLİYORDU; artık 0 ret.
- Voter sayfası gzip'li ve önbellekli servis edilir.
- Bozuk / dev / liste gövdeler handler'ı çökertmez, 400 döner.
Çalıştır: python tests/vote_load_test.py  (repo kökünden)"""
import gzip
import json
import os
import socket
import sys
import tempfile
import threading
import urllib.error
import urllib.request

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_load_")
sys.path.insert(0, "backend")
from voting_server import VotingServer  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
        print(f"PASS  {name}" + (f" — {extra}" if extra else ""))
    else:
        F += 1
        print(f"FAIL  {name}" + (f" — {extra}" if extra else ""))


vs = VotingServer()
cfg = {
    "scale": 10,
    "categories": [{"id": "overall", "label": "Genel", "weight": 30, "enabled": True}],
    "groups": {"audience": {"enabled": True, "weight": 25, "label": "Seyirci",
                            "access": "open", "limit": 0}},
    "rateLimit": {"enabled": True, "windowSec": 10, "max": 8},
}
r = vs.start(port=8812, config=cfg)
port = r["port"]
base = f"http://127.0.0.1:{port}"
tok = r["group_tokens"]["audience"]
vs.set_current({"id": "g1", "name": "Oyun A"})


def burst(n, make_req):
    """n isteği bir bariyerle AYNI ANDA başlat; (başarılı, hatalar) döndür."""
    barrier = threading.Barrier(n)
    ok, errs = [0], {}
    lock = threading.Lock()

    def one(i):
        req = make_req(i)
        try:
            barrier.wait(timeout=30)
        except threading.BrokenBarrierError:
            pass
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                resp.read()
                good = resp.status == 200
        except urllib.error.HTTPError as e:
            good = False
            key = str(e.code)
        except Exception as e:  # ECONNREFUSED / reset
            good = False
            key = type(e).__name__
        with lock:
            if good:
                ok[0] += 1
            else:
                errs[key] = errs.get(key, 0) + 1

    ths = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    return ok[0], errs


def vote_req(i):
    body = json.dumps({"t": tok, "game_id": "g1", "voter": f"v_burst_{i}",
                       "scores": {"overall": 1 + i % 10}}).encode()
    return urllib.request.Request(f"{base}/api/vote", data=body,
                                  headers={"Content-Type": "application/json"})


try:
    ok, errs = burst(250, lambda i: urllib.request.Request(
        f"{base}/api/current?t={tok}&voter=v_poll_{i}"))
    chk("250 eşzamanlı poll: hepsi başarılı", ok == 250, f"ok={ok} err={errs}")

    ok, errs = burst(250, vote_req)
    chk("250 eşzamanlı oy: hepsi başarılı", ok == 250, f"ok={ok} err={errs}")
    chk("250 oy sunucuda kayıtlı", len(vs.votes) == 250, f"{len(vs.votes)}")

    # canlı yük göstergesi trafiği görür
    import time as _t
    _t.sleep(1.1)   # bursts tamamlanmış saniye kovasına düşsün
    st = vs.get_stats()
    chk("yük göstergesi: aktif kişi sayılır", st["active"] >= 250, str(st))
    chk("yük göstergesi: istek/sn > 0", st["rps"] > 0, str(st))
    chk("yük göstergesi: kabul edilen oy = 250", st["votesAccepted"] == 250, str(st))
    chk("yük göstergesi: hata yok", st["errors60"] == 0, str(st))

    # gzip'li voter sayfası
    req = urllib.request.Request(f"{base}/v/{tok}", headers={"Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req) as resp:
        raw = resp.read()
        enc = resp.headers.get("Content-Encoding")
    page = gzip.decompress(raw).decode("utf-8") if enc == "gzip" else raw.decode("utf-8")
    chk("voter sayfası gzip ile gelir", enc == "gzip", f"enc={enc} bytes={len(raw)}")
    chk("gzip sayfa < 60 KB", len(raw) < 60_000, f"{len(raw)}")
    chk("sayfa yer tutucuları doldurulmuş",
        "__LABEL__" not in page and "__POLL_MS__" not in page and "/*__I18N__*/" not in page)
    with urllib.request.urlopen(f"{base}/v/{tok}") as resp:
        plain = resp.read()
    chk("gzip istemeyen istemciye düz HTML", plain.startswith(b"<!DOCTYPE"), f"{plain[:15]!r}")

    # bozuk girdiler → 400 (handler çökmez, bağlantı yanıtsız kalmaz)
    def post_raw(body, ctype="application/json"):
        req = urllib.request.Request(f"{base}/api/vote", data=body, headers={"Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception as e:
            return type(e).__name__

    chk("liste gövde → 400", post_raw(b"[1,2,3]") == 400)
    chk("bozuk UTF-8 → 400", post_raw(b"\xff\xfe\x00{") == 400)
    # sunucu dev gövdeyi OKUMADAN 400 dönüp kapatır; istemci hâlâ gönderiyorsa yanıtı
    # "bağlantı sıfırlandı" olarak görebilir — ikisi de "reddedildi" demektir.
    big = post_raw(b"{" + b" " * 100_000 + b"}")
    chk("dev gövde (100 KB) → reddedildi", big in (400, "ConnectionResetError",
                                                   "ConnectionAbortedError", "URLError"), str(big))
    chk("çok uzun voter → 400", post_raw(json.dumps({"t": tok, "game_id": "g1", "voter": "x" * 500,
                                                     "scores": {"overall": 5}}).encode()) == 400)

    # Content-Length yalanı: başlık 10, gövde yok → sunucu askıda kalmamalı (timeout'la kapanır)
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.sendall(b"POST /api/vote HTTP/1.0\r\nContent-Length: abc\r\n\r\n")
    data = b""
    while True:   # yanıtın TAMAMINI oku (erken kapatma sunucuda reset gürültüsü yapar)
        chunk = s.recv(4096)
        if not chunk:
            break
        data += chunk
    s.close()
    chk("geçersiz Content-Length → 400", b" 400 " in data, data[:40])

    # sunucu hâlâ ayakta
    with urllib.request.urlopen(f"{base}/api/current?t={tok}&voter=after") as resp:
        chk("hatalardan sonra sunucu yanıt veriyor", resp.status == 200)

    # disk: flush loop oyları yazar (kilit dışı yazım)
    vs._flush_dirty()
    import voting_server
    with open(voting_server.VOTES_FILE, encoding="utf-8") as f:
        on_disk = json.load(f)
    chk("250 oy diske yazıldı", len(on_disk) == 250, f"{len(on_disk)}")
finally:
    vs.stop()

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
