"""Aynı geliştiricinin birden çok oyunu (itch-dl: <geliştirici>/<oyun>/metadata.json).
Uçtan uca testte bulundu: iki oyun tek oyun sayılıyor, ikincisi sunum/oylamadan kayboluyordu.
Çalıştır: python tests/multi_game_test.py"""
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_multi_")
sys.path.insert(0, ".")
import backend.api as A  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


root = tempfile.mkdtemp(prefix="jd_twogames_")
dev = os.path.join(root, "ayni_gelistirici")
for slug, title in [("ilk-oyun", "Birinci Oyun"), ("ikinci-oyun", "İkinci Oyun")]:
    g = os.path.join(dev, slug)
    os.makedirs(os.path.join(g, "files"))
    json.dump({"title": title, "author": "Aynı Geliştirici"}, open(os.path.join(g, "metadata.json"), "w", encoding="utf-8"))
    open(os.path.join(g, "site.html"), "w").write("x")
    with zipfile.ZipFile(os.path.join(g, "files", slug + ".zip"), "w") as z:
        z.writestr(f"{slug}/index.html", "<html>" + title + "</html>")
tek = os.path.join(root, "tek_dev", "oyun")
os.makedirs(os.path.join(tek, "files"))
json.dump({"title": "Tek Oyun", "author": "Tek"}, open(os.path.join(tek, "metadata.json"), "w", encoding="utf-8"))
with zipfile.ZipFile(os.path.join(tek, "files", "t.zip"), "w") as z:
    z.writestr("Game.exe", "MZ")

api = A.JamDeckAPI()
api._load_config = lambda: {"paths": {"gamesDir": root}}
ev = []
api._emit = lambda e, p: ev.append((e, p))
api.organizeFiles()
for _ in range(200):
    if any(e == "organize:done" for e, _ in ev):
        break
    time.sleep(0.05)
games = api.scanGames()
by = {g["game"]: g for g in games}
chk("3 oyun bulundu (iki oyunlu geliştirici + tek oyunlu)", len(games) == 3, str([g["id"] for g in games]))
chk("Birinci Oyun ayrı, web", "Birinci Oyun" in by and by["Birinci Oyun"]["is_web"])
chk("İkinci Oyun ayrı, web", "İkinci Oyun" in by and by["İkinci Oyun"]["is_web"])
chk("çok oyunlu id benzersiz (geliştirici/oyun)", by.get("Birinci Oyun", {}).get("id") == "ayni_gelistirici/ilk-oyun")
chk("tek oyunlu klasör eskisi gibi (id = klasör)", by.get("Tek Oyun", {}).get("id") == "tek_dev" and by["Tek Oyun"]["exes"])
chk("hiçbiri oynanamaz değil", not any(g["is_broken"] for g in games))
left = [f for dp, _, fs in os.walk(root) for f in fs if f == "site.html"]
chk("itch sayfa kopyası (site.html) temizlendi", not left, str(left))
# çok oyunlu oyun başlatılabilir mi (web sunucu + tarayıcı yerine yalnız kayıt kontrolü)
chk("_games kaydı başlatma için hazır", "ayni_gelistirici/ilk-oyun" in api._games and api._games["ayni_gelistirici/ilk-oyun"]["web"])
shutil.rmtree(root, ignore_errors=True)
print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
