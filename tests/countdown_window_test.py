# -*- coding: utf-8 -*-
"""Ayrı sayaç penceresi: sayfadan gelen pencere eylemleri (/win/…) yalnız doğru anahtarla çalışır;
F11 pencereyi tam ekrana alır/çıkarır, Esc yalnız tam ekrandayken çıkarır.
Çalıştır: python tests/countdown_window_test.py   (gerçek pencere açmaz)
"""
import os
import sys
import tempfile
import urllib.request
import urllib.error

TMP = tempfile.mkdtemp(prefix="jd_cdwin_")
os.environ["LOCALAPPDATA"] = TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backend.api as API  # noqa: E402
from backend import countdown_page as CD  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:300]) if (extra != "" and not ok) else ""))


class FakeWin:
    def __init__(self):
        self.toggles = 0

    def toggle_fullscreen(self):
        self.toggles += 1


api = API.JamDeckAPI()
r = api.startCountdownServer()
chk("sayaç sunucusu açıldı", r.get("ok"), r)
base = f"http://127.0.0.1:{api._cd_port}"


def post(path):
    try:
        return urllib.request.urlopen(urllib.request.Request(base + path, data=b"", method="POST"), timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code


chk("pencere yokken eylem reddedilir", post("/win/fullscreen?k=x") == 403)
w = FakeWin()
api._cd_window, api._cd_win_token, api._cd_win_fs = w, "dogru-anahtar", False
chk("yanlış anahtar reddedilir", post("/win/fullscreen?k=yanlis") == 403 and w.toggles == 0)
chk("anahtarsız reddedilir", post("/win/fullscreen") == 403 and w.toggles == 0)
chk("Esc tam ekranda değilken pencereye dokunmaz", post("/win/exitfullscreen?k=dogru-anahtar") == 204 and w.toggles == 0)
chk("F11: tam ekrana alır", post("/win/fullscreen?k=dogru-anahtar") == 204 and w.toggles == 1 and api._cd_win_fs is True)
chk("Esc: tam ekrandan çıkarır", post("/win/exitfullscreen?k=dogru-anahtar") == 204 and w.toggles == 2 and api._cd_win_fs is False)
chk("F11 iki kez: aç/kapat", post("/win/fullscreen?k=dogru-anahtar") == 204 and post("/win/fullscreen?k=dogru-anahtar") == 204
    and w.toggles == 4 and api._cd_win_fs is False)
chk("bilinmeyen eylem reddedilir", post("/win/kapat?k=dogru-anahtar") == 403 and w.toggles == 4)
chk("başka yol reddedilir", post("/config.json?k=dogru-anahtar") == 403)
api._cd_win_closed()
chk("pencere kapanınca anahtar geçersiz", post("/win/fullscreen?k=dogru-anahtar") == 403 and w.toggles == 4)
html = urllib.request.urlopen(base + "/?win=abc", timeout=5)
body = html.read().decode("utf-8")
csp = html.headers.get("Content-Security-Policy", "")
chk("sayfada tam ekran düğmesi ve F11 kodu var", 'id="fsBtn"' in body and '"F11"' in body and "/win/" in body)
chk("CSP aynı kökene bağlantıya izin verir", "connect-src 'self'" in csp, csp)
chk("GET ile eylem çalışmaz", urllib.request.urlopen(base + "/config.json", timeout=5).status == 200)
api.stopCountdownServer()
print(f"\n{P} passed, {F} failed")
sys.exit(1 if F else 0)
