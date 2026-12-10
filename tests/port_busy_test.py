"""Port meşgulken sunucular BAŞKA porta geçmeli, aynı portu paylaşmamalı.

QA (gece etkinlik simülasyonu) buldu: ThreadingHTTPServer allow_reuse_address=True idi;
Windows'ta SO_REUSEADDR, ZATEN DİNLENEN bir porta ikinci bind'e izin verir. Oylama portu
(8770) başka bir program / ikinci JamDeck tarafından tutuluyorsa JamDeck "başladı" diyor
ama aynı portu paylaşıyordu → telefonların istekleri rastgele diğer sürece gidebilirdi.
Oylama, geri sayım ve web oyun sunucusu için kontrol edilir.
Çalıştır: python tests/port_busy_test.py"""
import os
import socket
import sys
import tempfile

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_portbusy_")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backend.voting_server import VotingServer  # noqa: E402
from backend import countdown_page, web_server  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
    print(("PASS" if ok else "FAIL") + f"  {name}" + (f" — {extra}" if extra else ""))


# 1) yabancı bir program portu tutuyor (düz soket, SO_REUSEADDR yok)
squat = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
squat.bind(("127.0.0.1", 0))
squat.listen(5)
busy = squat.getsockname()[1]
vs = VotingServer()
r = vs.start(port=busy, config={"scale": 10, "categories": [], "groups": {}})
chk("oylama: yabancı süreç portu tutarken başka porta geçer", r.get("ok") and r["port"] != busy,
    f"istenen={busy} alınan={r.get('port')}")
vs.stop()
squat.close()

# 2) ikinci JamDeck oylama sunucusu aynı portu istiyor
a = VotingServer()
ra = a.start(port=8851, config={"scale": 10, "categories": [], "groups": {}})
b = VotingServer()
rb = b.start(port=ra["port"], config={"scale": 10, "categories": [], "groups": {}})
chk("oylama: iki sunucu aynı portu paylaşmaz", rb.get("ok") and rb["port"] != ra["port"],
    f"a={ra.get('port')} b={rb.get('port')}")
b.stop()
a.stop()

# 3) durdur → hemen yeniden başlat aynı portu yine alabilmeli (TIME_WAIT engel olmamalı)
c = VotingServer()
rc = c.start(port=8855, config={"scale": 10, "categories": [], "groups": {}})
c.stop()
c2 = VotingServer()
rc2 = c2.start(port=8855, config={"scale": 10, "categories": [], "groups": {}})
chk("oylama: durdur/başlat aynı portu geri alır", rc2.get("port") == rc.get("port"),
    f"{rc.get('port')} → {rc2.get('port')}")
c2.stop()

# 4) geri sayım sayfası
h1, p1 = countdown_page.start_countdown_server(lambda: {}, port=8861)
h2, p2 = countdown_page.start_countdown_server(lambda: {}, port=p1)
chk("geri sayım: ikinci sunucu aynı portu almaz", p2 != p1, f"{p1} / {p2}")
for h in (h1, h2):
    h.shutdown()
    h.server_close()

# 5) web oyun sunucusu sınıfı da münhasır bağlanır
srv = web_server._ThreadingHTTPServer(("127.0.0.1", 0), web_server._make_handler(tempfile.mkdtemp()))
wp = srv.server_address[1]
try:
    dup = web_server._ThreadingHTTPServer(("127.0.0.1", wp), web_server._make_handler(tempfile.mkdtemp()))
    dup.server_close()
    chk("web sunucusu: aynı porta ikinci bind reddedilir", False)
except OSError:
    chk("web sunucusu: aynı porta ikinci bind reddedilir", True)
srv.server_close()

print(f"\n{P} passed, {F} failed")
sys.exit(1 if F else 0)
