# -*- coding: utf-8 -*-
"""BÜTÜN BİR JAM — baştan sona simülasyon (gerçek JamDeckAPI + gerçek VotingServer + HTTP telefonlar).

Organizatörün göreceği sonuçları doğrular: kurulum → oyun klasörü (tuhaf biçimler) → tarama/düzenleme →
sıra/liste dışı → her oyunun sunumu (başlat, kapı, süre bitti, erken bitir, kendi kapanan, çöken,
başlatılamayan, web, elle sunum, yeniden sunum) → 40+ telefon (açık/limitli, PIN, kod, isim listesi)
→ telefondan yönetim → sonuçlar (ağırlıklar, eşit sıra, liste dışı, ek puan, Excel) → sonuçlandır /
yeniden aç → uygulama çöküp yeniden açılır → sıfırla → sayaç durumu + ayar dışa/içe aktarımı.

EKRANA HİÇBİR PENCERE GELMEZ: overlay/kapı sahte süreçtir; "oyunlar" ve web "tarayıcısı" konsolsuz
(CREATE_NO_WINDOW) python alt süreçleridir; kiosk kilidi, öne getirme, tam ekran zorlaması kapalı.
Ağ yok: sunucular yalnız 127.0.0.1; indirme/tünel/güncelleme çağrılmaz.
Veri klasörü: SIM_LAD ortam değişkeni ya da geçici klasör (gerçek %LOCALAPPDATA%\\JamDeck'e dokunulmaz).
Çalıştır: python tests/jam_simulation_test.py
"""
import base64
import http.client as HC
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_base = os.environ.get("SIM_LAD_ROOT") or tempfile.gettempdir()
os.makedirs(_base, exist_ok=True)
ROOT = tempfile.mkdtemp(prefix="jd_jamsim_", dir=_base)
LAD = os.path.join(ROOT, "lad")
GAMES = os.path.join(ROOT, "games")
os.makedirs(LAD)
os.makedirs(GAMES)
os.environ["LOCALAPPDATA"] = LAD
sys.path.insert(0, REPO)

import backend.api as A  # noqa: E402
import backend.voting_server as VS  # noqa: E402
import backend.countdown_page as CDP  # noqa: E402

assert str(A.data_dir()).startswith(LAD), A.data_dir()
assert VS.DATA_DIR.startswith(LAD), VS.DATA_DIR

RNG = random.Random(20261212)
PORT = 18871   # kullanıcının açık JamDeck'inin 8770/8771'ine dokunma

# ------------------------------------------------------------------ sonuç tablosu
SECTIONS = []        # [(ad, pass, fail)]
_cur = {"name": None, "p": 0, "f": 0}
FAILS = []


def section(name):
    if _cur["name"] is not None:
        SECTIONS.append((_cur["name"], _cur["p"], _cur["f"]))
    _cur.update(name=name, p=0, f=0)
    print(f"\n=== {name}")


def chk(name, ok, extra=""):
    if ok:
        _cur["p"] += 1
    else:
        _cur["f"] += 1
        FAILS.append(f"[{_cur['name']}] {name} — {extra}")
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:400]) if extra != "" and not ok else ""))


# ------------------------------------------------------------------ pencere açmayan süreçler
REAL_POPEN = subprocess.Popen
NOWIN = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
BEHAVIOR = {}          # exe dosya adı (küçük harf) → run | crash | exit | fail
STARTED = []           # (hedef yol, süreç)
OVERLAYS = []
BROWSERS = []          # (url, süreç, çıktı dosyası)
MY_PIDS = set()

GAME_CODE = {
    "run": "import time\ntime.sleep(900)",
    "crash": "import sys\nsys.exit(3)",
    "exit": "import time\ntime.sleep(2.5)",
}
BROWSER_CODE = r"""
import sys, time, urllib.request
url, out = sys.argv[1], sys.argv[2]
try:
    with urllib.request.urlopen(url, timeout=5) as r:
        body = r.read().decode("utf-8", "replace")
        open(out, "w", encoding="utf-8").write(str(r.status) + "\n" + body)
except Exception as e:
    open(out, "w", encoding="utf-8").write("ERR " + repr(e))
time.sleep(900)
"""


class FakeOverlay:
    n = 0

    def __init__(self, args):
        FakeOverlay.n += 1
        self.pid = 700000 + FakeOverlay.n
        self.args = args
        self.alive = "--warmup" not in args

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.alive = False

    kill = terminate

    def wait(self, timeout=None):
        return 0


def _spawn(code, *argv):
    p = REAL_POPEN([sys.executable, "-I", "-c", code, *argv], creationflags=NOWIN,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    MY_PIDS.add(p.pid)
    return p


def sim_popen(args, *a, **k):
    if isinstance(args, (list, tuple)):
        sargs = [str(x) for x in args]
        if "--overlay" in sargs or "--warmup" in sargs:
            p = FakeOverlay(sargs)
            OVERLAYS.append(p)
            return p
        app = next((x for x in sargs if x.startswith("--app=")), None)
        if app:
            out = os.path.join(ROOT, "browser_%d.txt" % len(BROWSERS))
            p = _spawn(BROWSER_CODE, app[len("--app="):], out)
            BROWSERS.append((app[len("--app="):], p, out))
            return p
        target = next((x for x in reversed(sargs) if os.path.normcase(GAMES) in os.path.normcase(x)), None)
        if target:
            beh = BEHAVIOR.get(os.path.basename(target).lower(), "run")
            if beh == "fail":
                raise OSError("simulated: CreateProcess failed (antivirus quarantined the exe)")
            p = _spawn(GAME_CODE[beh])
            STARTED.append((target, p))
            return p
    return REAL_POPEN(args, *a, **k)


A.subprocess.Popen = sim_popen           # aynı modül: subprocess.run da buradan geçer (geçirilir)
A._bring_to_front = lambda *a, **k: None
A._allow_foreground = lambda *a, **k: None
A._find_browser = lambda: r"C:\sim\fake-browser.exe"
A._find_7zip = lambda: None              # yalnız Python zip/tar (7z/WinRAR alt süreci yok)
A._find_winrar = lambda: None
_orig_cd = CDP.start_countdown_server
CDP.start_countdown_server = lambda get_state, port=0, lan=False, on_action=None: _orig_cd(
    get_state, port=0, lan=False, on_action=on_action)

# ------------------------------------------------------------------ masaüstü (sahte pencere)
EV_RE = re.compile(r"^window\.JamDeck\.emit\((.*?), (.*)\)$", re.S)


class Desk:
    """pywebview penceresi yerine: olayları kaydeder, dosya diyaloglarını yanıtlar, telefondan yönetim
    komutlarını masaüstü arayüzü gibi yürütür (sunumu başlat/bitir → gerçek API)."""

    def __init__(self):
        self.events = []
        self.lock = threading.Lock()
        self.api = None
        self.dialog = None
        self.live = None
        self.cmds = []

    def evaluate_js(self, js):
        m = EV_RE.match(js)
        if not m:
            return
        ev, payload = json.loads(m.group(1)), json.loads(m.group(2))
        with self.lock:
            self.events.append((time.time(), ev, payload))
        if ev == "admin:cmd":
            threading.Thread(target=self._admin_cmd, args=(payload,), daemon=True).start()

    def _admin_cmd(self, p):
        act, args = p.get("action"), p.get("args") or {}
        self.cmds.append(act)
        res = {"ok": True}
        if act == "present.start":
            gid = args.get("gameId")
            res = self.api.launchManual(gid, args.get("minutes") or 5, {})
            if res.get("ok"):
                self.live = gid
        elif act == "timer.start":
            res = self.api.startTimer()
        elif act == "present.finish":
            res = self.api.stopGame()
            self.live = None
        self.api.adminAck(p["id"], {"ok": bool(res.get("ok")), **({} if res.get("ok") else {"error": "failed"})})

    def create_file_dialog(self, *a, **k):
        return (self.dialog,) if self.dialog else None

    def __getattr__(self, n):
        return lambda *a, **k: None

    def mark(self):
        with self.lock:
            return len(self.events)

    def since(self, i):
        with self.lock:
            return [(e, p) for _, e, p in self.events[i:]]

    def wait_for(self, i, ev, timeout=8, pred=None):
        end = time.time() + timeout
        while time.time() < end:
            for e, p in self.since(i):
                if e == ev and (pred is None or pred(p)):
                    return p
            time.sleep(0.03)
        return None


def new_api():
    api = A.JamDeckAPI()
    desk = Desk()
    desk.api = api
    api.set_window(desk)
    api._kiosk_engage = lambda *a, **k: None     # klavye kilidi YOK

    def sim_wait(proc, timeout=60, stop_ev=None):
        stop_ev = stop_ev or api._timer_stop
        t = time.time()
        while time.time() - t < 0.5:            # "pencere" yarım saniyede gelir
            if proc.poll() is not None or stop_ev.is_set():
                return False
            time.sleep(0.03)
        return True
    api._wait_for_window = sim_wait
    api._start_fullscreen_enforcer = lambda *a, **k: None
    return api, desk


# ------------------------------------------------------------------ HTTP (telefonlar)
def http(method, path, body=None, headers=None, port=None):
    c = HC.HTTPConnection("127.0.0.1", port or STATE["port"], timeout=20)
    h = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    raw = r.read()
    hd = {k.lower(): v for k, v in r.getheaders()}
    hd["_cookies"] = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
    c.close()
    try:
        j = json.loads(raw.decode("utf-8"))
    except ValueError:
        j = None
    return r.status, j, raw, hd


STATE = {"port": None, "tokens": {}}
ACCEPTED = {}        # (grup, oyun, seçmen) → puanlar (sunucunun kabul ettiği SON oy)
ACC_LOCK = threading.Lock()


class Phone:
    def __init__(self, group, tag):
        self.group = group
        self.voter = "v_%s_%s_%06x" % (group, tag, RNG.getrandbits(24))

    @property
    def tok(self):
        return STATE["tokens"][self.group]

    def current(self):
        st, j, _, _ = http("GET", "/api/current?t=%s&voter=%s" % (self.tok, self.voter))
        return st, j or {}

    def access(self, **kw):
        st, j, _, _ = http("POST", "/api/access", dict({"t": self.tok, "voter": self.voter}, **kw))
        return st, j or {}

    def vote(self, gid, scores, record=True, retry=True):
        end = time.time() + 25
        while True:
            st, j, _, _ = http("POST", "/api/vote", {"t": self.tok, "voter": self.voter,
                                                     "game_id": gid, "scores": scores})
            if st == 429 and retry and time.time() < end:     # telefon gibi: biraz bekle, yeniden dene
                time.sleep(1.2)
                continue
            break
        j = j or {}
        if record and j.get("ok"):
            with ACC_LOCK:
                ACCEPTED[(self.group, gid, self.voter)] = dict(scores)
        return st, j


def rnd_scores(cats, partial=False):
    s = {c: RNG.randint(1, 10) for c in cats}
    if partial:
        for c in list(s)[1:]:
            if RNG.random() < 0.4:
                s.pop(c)
    return s


def reference(vcfg, accepted, excluded=(), bonus=None):
    """Bağımsız sonuç hesabı (kabul edilen son oylardan)."""
    scale = vcfg.get("scale", 10)
    cats = [c for c in vcfg["categories"] if c.get("enabled", True)]
    mult = next((c["id"] for c in cats if c.get("multiplier")), None)
    sumc = [c for c in cats if c["id"] != mult]
    groups = {n: g for n, g in vcfg["groups"].items() if g.get("enabled", True)}
    data = {}
    for (grp, gid, _v), sc in accepted.items():
        if gid in excluded:
            continue
        for c, x in sc.items():
            data.setdefault(gid, {}).setdefault(grp, {}).setdefault(c, []).append(x)
    out = {}
    for gid, by in data.items():
        gs, ga = {}, {}
        for n in groups:
            avg = {c: sum(lst) / len(lst) for c, lst in (by.get(n) or {}).items()}
            ga[n] = avg
            den = sum(c["weight"] for c in sumc if c["id"] in avg)
            if den:
                gs[n] = sum(avg[c["id"]] * c["weight"] for c in sumc if c["id"] in avg) / den
        den = sum(groups[n]["weight"] for n in gs)
        v = sum(gs[n] * groups[n]["weight"] for n in gs) / den if den else 0.0
        if mult:
            parts = [(groups[n]["weight"], ga[n][mult]) for n in groups if mult in ga.get(n, {})]
            ws = sum(w for w, _ in parts)
            if ws:
                v *= sum(w * x for w, x in parts) / ws / scale
        out[gid] = v + ((bonus or {}).get(gid, 0) * scale / 100.0)
    return out


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
EXE = b"MZ" + b"\0" * 62 + b"sim"
ELF = b"\x7fELF" + b"\0" * 60
LONG_TR = "Şeytanın Ğüzel İçli Dışlı Çok Uzun Adlı Oyunu " + "ğüşiöçĞÜŞİÖÇ" * 8


def mk(path, data=b""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def meta(folder, title, author):
    mk(os.path.join(GAMES, folder, "metadata.json"), json.dumps({"title": title, "author": author}, ensure_ascii=False))


def build_games():
    """~18 sahte oyun: organize.py'nin karşılaşacağı biçimler. Yalnız birkaç baytlık dosyalar."""
    G = GAMES
    meta("rootexe", "Kök Exe", "Takım Bir")
    mk(os.path.join(G, "rootexe", "RootRunner.exe"), EXE)
    mk(os.path.join(G, "rootexe", "cover.png"), PNG)
    BEHAVIOR["rootrunner.exe"] = "run"

    meta("nested", "İç İçe", "Derin Ekip")
    mk(os.path.join(G, "nested", "Build", "Windows", "x64", "DeepGame.exe"), EXE)
    mk(os.path.join(G, "nested", "Build", "Windows", "x64", "DeepGame_Data", "level0"), b"lvl")

    meta("zipped", "Paketli Oyun", "Zip Takımı")
    zbuf = os.path.join(G, "zipped", "ZipGame-win.zip")
    os.makedirs(os.path.dirname(zbuf), exist_ok=True)
    with zipfile.ZipFile(zbuf, "w") as z:
        z.writestr("ZipGame/ZipGame.exe", EXE)
        z.writestr("ZipGame/ZipGame_Data/data.bin", b"x" * 100)
    mk(os.path.join(G, "zipped", "cover.jpg"), PNG)

    meta("webgame", "Tarayıcı Oyunu", "Web Ekibi")
    mk(os.path.join(G, "webgame", "index.html"),
       "<!doctype html><title>SIMWEB</title><script src='game.js'></script><body>SIM-WEB-OK</body>")
    mk(os.path.join(G, "webgame", "game.js"), "console.log('sim')")

    meta("jargame", "Kahve Oyunu", "Java Ekibi")
    mk(os.path.join(G, "jargame", "CoffeeGame.jar"), b"PK\x05\x06" + b"\0" * 18)

    meta("lovegame", "Sevgi Oyunu", "Löve Ekibi")
    mk(os.path.join(G, "lovegame", "heart.love"), b"PK\x05\x06" + b"\0" * 18)

    meta("maconly", "Elma Oyunu", "Mac Ekibi")
    mk(os.path.join(G, "maconly", "AppleGame.app", "Contents", "MacOS", "AppleGame"), b"\xcf\xfa\xed\xfe")
    mk(os.path.join(G, "maconly", "AppleGame.app", "Contents", "Info.plist"), "<plist/>")

    meta("linuxonly", "Penguen Oyunu", "Linux Ekibi")
    mk(os.path.join(G, "linuxonly", "penguin.x86_64"), ELF)

    meta("multiexe", "Çok Exe", "Seçim Ekibi")
    mk(os.path.join(G, "multiexe", "Launcher.exe"), EXE)
    mk(os.path.join(G, "multiexe", "MultiGame.exe"), EXE)
    mk(os.path.join(G, "multiexe", "UnityCrashHandler64.exe"), EXE)

    meta("brokenmeta", "Bozuk Oyun", "Eksik Ekip")          # yalnız metadata: içerik yok

    os.makedirs(os.path.join(G, "leftover_empty"))            # metadata'sız boş klasör: listelenmez

    meta("unicode_tr", LONG_TR, "Çağrı & Ilgın Şenöz")
    mk(os.path.join(G, "unicode_tr", "Şeytan Oyunu.exe"), EXE)
    BEHAVIOR["şeytan oyunu.exe"] = "run"

    meta("dup_a", "Aynı Oyun", "Takım A")
    mk(os.path.join(G, "dup_a", "SameA.exe"), EXE)
    mk(os.path.join(G, "dup_a", "cover.png"), PNG)
    meta("dup_b", "Aynı Oyun", "Takım B")
    mk(os.path.join(G, "dup_b", "SameB.exe"), EXE)

    meta("crasher", "Çöken Oyun", "Hata Ekibi")
    mk(os.path.join(G, "crasher", "Crashy.exe"), EXE)
    BEHAVIOR["crashy.exe"] = "crash"

    meta("selfexit", "Kendi Kapanan", "Kısa Ekip")
    mk(os.path.join(G, "selfexit", "Quitter.exe"), EXE)
    BEHAVIOR["quitter.exe"] = "exit"

    meta("blocked", "Açılmayan Oyun", "Antivirüs Kurbanı")
    mk(os.path.join(G, "blocked", "Blocked.exe"), EXE)
    BEHAVIOR["blocked.exe"] = "fail"

    meta("withdrawn", "Çekilen Oyun", "Çekilen Takım")
    mk(os.path.join(G, "withdrawn", "Withdrawn.exe"), EXE)

    meta("emoji", "🎮 Pixel Rüya ✨", "")                      # takımsız, emoji
    mk(os.path.join(G, "emoji", "PixelDream.exe"), EXE)


CATS = ["overall", "fun", "theme", "originality"]
VOTING = {
    "enabled": True, "port": PORT, "mode": "lan", "scale": 10,
    "categories": [
        {"id": "overall", "label": "Genel", "weight": 40, "enabled": True},
        {"id": "fun", "label": "Eğlence", "weight": 35, "enabled": True},
        {"id": "theme", "label": "Tema", "weight": 15, "enabled": True, "multiplier": True},
        {"id": "originality", "label": "Özgünlük", "weight": 25, "enabled": True},
        {"id": "audio", "label": "Ses", "weight": 10, "enabled": False},
    ],
    "groups": {
        "jury": {"enabled": True, "weight": 50, "label": "Jüri", "access": "codes", "pin": "", "limit": 0, "codeCount": 5},
        "audience": {"enabled": True, "weight": 30, "label": "Seyirci", "access": "open", "pin": "", "limit": 30, "codeCount": 0},
        "team": {"enabled": True, "weight": 10, "label": "Ekip", "access": "names", "pin": "", "limit": 0, "codeCount": 0,
                 "names": ["Ali Yılmaz", "Ayşe", "Ali Yılmaz", "İlker Öz", "Zeynep", "Mert", "Ece", "Deniz"]},
        "mentors": {"enabled": True, "weight": 10, "label": "Mentörler", "access": "pin", "pin": "4321", "limit": 3, "codeCount": 0},
    },
    "rateLimit": {"enabled": True, "windowSec": 10, "max": 8},
}


def wait_until(fn, timeout=8, step=0.05):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def alive(p):
    return p.poll() is None


# ======================================================================================
api, desk = new_api()
try:
    # ---------------------------------------------------------------- 1) ilk kurulum + ayar
    section("1 fresh install + setup")
    c0 = api.getConfig()
    chk("fresh install: first-run flag", c0.get("__firstRun") is True)
    chk("fresh install: no votes, results empty", api.getResults().get("games") == [])
    cfg = api._load_config()
    cfg["jam"].update(name="Simülasyon Jam 2026", tagline="Soğuk Başlangıç", language="tr")
    cfg["theme"]["colors"].update(accent="#ff5a1f", bg="#101014")
    cfg["paths"]["gamesDir"] = GAMES
    cfg["update"] = {"auto": False}
    cfg["launcher"].update(defaultMinutes=5, onTimeUp="kill", killDelay=0, timerOverlay=True, kioskLock=False)
    cfg["voting"] = json.loads(json.dumps(VOTING))
    cfg["itch"] = {"jamUrl": "https://itch.io/jam/sim-jam", "apiKey": "SIMKEY-not-real-0000"}
    api.saveConfig(cfg)
    c1 = api.getConfig()
    chk("config saved (no first-run flag after save)", "__firstRun" not in c1)
    chk("config round-trip: jam/theme/groups", c1["jam"]["name"] == "Simülasyon Jam 2026"
        and c1["theme"]["colors"]["accent"] == "#ff5a1f" and set(c1["voting"]["groups"]) == set(VOTING["groups"]))
    chk("config round-trip: names list with Turkish + duplicate", c1["voting"]["groups"]["team"]["names"].count("Ali Yılmaz") == 2)

    # ---------------------------------------------------------------- 2) oyun klasörü: tara + düzenle
    section("2 games folder: scan + organize")
    build_games()
    g0 = {g["id"]: g for g in api.scanGames()}
    chk("pre-organize: zipped game listed but not runnable yet", "zipped" in g0 and not g0["zipped"]["runnable"],
        json.dumps(g0.get("zipped"), ensure_ascii=False)[:300])
    m = desk.mark()
    r = api.organizeFiles()
    done = desk.wait_for(m, "organize:done", timeout=30)
    chk("organize runs and finishes", r.get("ok") and done is not None, str(done))
    chk("organize: zip extracted, no errors", done and done.get("extracted", 0) >= 1 and not done.get("errors"), str(done))
    games = api.scanGames()
    G = {g["id"]: g for g in games}
    print("   scanned:", {k: (v["platform"], v["problem"], v["runnable"], v["exes"]) for k, v in G.items()})
    chk("leftover empty folder not listed", "leftover_empty" not in G)
    chk("all 18 games listed", len(G) == 18, sorted(G))
    chk("root exe runnable", G["rootexe"]["runnable"] and G["rootexe"]["exes"] == ["RootRunner.exe"], str(G["rootexe"]["exes"]))
    chk("nested exe found", G["nested"]["runnable"] and any(e.endswith("DeepGame.exe") for e in G["nested"]["exes"]), str(G["nested"]["exes"]))
    chk("zip extracted + runnable", G["zipped"]["runnable"] and any(e.endswith("ZipGame.exe") for e in G["zipped"]["exes"]),
        str(G["zipped"]))
    chk("zip archive removed after extraction", not any(f.endswith(".zip") for f in os.listdir(os.path.join(GAMES, "zipped"))),
        os.listdir(os.path.join(GAMES, "zipped")))
    chk("web build detected", G["webgame"]["is_web"] and G["webgame"]["runnable"], str(G["webgame"]))
    from backend import organize as ORG
    java, love = ORG.find_java(), ORG.find_love()
    chk("jar: runnable iff Java installed", G["jargame"]["runnable"] == bool(java)
        and (java or G["jargame"]["problem"] == "runtime_missing"), str((java, G["jargame"]["problem"])))
    chk("love: runnable iff LÖVE installed", G["lovegame"]["runnable"] == bool(love)
        and (love or G["lovegame"]["problem"] == "runtime_missing"), str((love, G["lovegame"]["problem"])))
    chk("mac-only: flagged, not runnable", not G["maconly"]["runnable"] and G["maconly"]["problem"], str(G["maconly"]))
    chk("linux-only: flagged, not runnable", not G["linuxonly"]["runnable"] and G["linuxonly"]["problem"], str(G["linuxonly"]))
    chk("multi exe: 2 candidates, crash handler hidden", len(G["multiexe"]["exes"]) == 2
        and not any("CrashHandler" in e for e in G["multiexe"]["exes"]), str(G["multiexe"]["exes"]))
    chk("metadata-only folder: listed as problem", "brokenmeta" in G and not G["brokenmeta"]["runnable"]
        and G["brokenmeta"]["problem"], str(G.get("brokenmeta")))
    chk("unicode long title kept intact", G["unicode_tr"]["game"] == LONG_TR.strip(), G["unicode_tr"]["game"][:60])
    chk("unicode exe runnable", G["unicode_tr"]["runnable"])
    chk("duplicate titles → distinct ids", G["dup_a"]["game"] == G["dup_b"]["game"] == "Aynı Oyun")
    chk("cover detected (png + jpg) / absent", G["rootexe"]["hasCover"] and G["zipped"]["hasCover"] and not G["dup_b"]["hasCover"])
    cv = api.getCover("rootexe")
    chk("getCover → data URL", isinstance(cv, str) and cv.startswith("data:image/"), str(cv)[:40])
    chk("getCover without cover → None", api.getCover("dup_b") is None)
    chk("teamless game: team falls back to folder", G["emoji"]["team"] != "", G["emoji"]["team"])
    chk("scan is stable (same ids twice)", [g["id"] for g in api.scanGames()] == [g["id"] for g in games])

    # ---------------------------------------------------------------- 3) sıra + liste dışı
    section("3 order + exclude/restore")
    scan_order = [g["id"] for g in games]
    order = ["unicode_tr", "rootexe"] + [g for g in scan_order if g not in ("unicode_tr", "rootexe")]
    r = api.setPresentationOrder(order, {g["id"]: g["team"] for g in games})
    chk("custom order saved", r.get("ok") and api._load_config()["presentation"]["order"] == order)
    chk("effective order = saved order", api._effective_order() == order)
    r = api.setGameExcluded("withdrawn", True)
    chk("exclude 'withdrawn' (leave off the list)", r.get("ok") and "withdrawn" not in api._games)
    G2 = {g["id"]: g for g in api.scanGames()}
    chk("excluded game still scanned but flagged excluded", G2["withdrawn"]["excluded"] is True)
    chk("excluded game not in _games after rescan", "withdrawn" not in api._games)
    chk("excluded game not in effective order", "withdrawn" not in api._effective_order())
    api.setGameExcluded("dup_b", True)
    r = api.setGameExcluded("dup_b", False)
    chk("restore 'dup_b': back in list, same id", r.get("ok") and "dup_b" in api._games
        and any(g["id"] == "dup_b" and not g["excluded"] for g in r.get("games", [])))
    chk("restored game keeps its place in saved order", api._effective_order().index("dup_b")
        == [g for g in order if g != "withdrawn"].index("dup_b"))

    # ---------------------------------------------------------------- 4) oylama başlat + 5) sunum
    section("4 voting server start + guards")
    zc = json.loads(json.dumps(VOTING))
    for g in zc["groups"].values():
        g["weight"] = 0
    cfg = api._load_config(); cfg["voting"] = zc; api.saveConfig(cfg)
    r = api.startVoting()
    chk("all-zero weights block starting the vote", r.get("ok") is False and r.get("error") == "zero_weights", str(r))
    chk("server not running after zero-weight refusal", not (api._voting and api._voting.is_running))
    cfg = api._load_config(); cfg["voting"] = json.loads(json.dumps(VOTING)); api.saveConfig(cfg)
    sv = api.startVoting()
    chk("voting server starts", sv.get("ok") is True, str(sv))
    STATE["port"] = sv["port"]
    STATE["tokens"] = dict(sv["group_tokens"])
    LINKS0 = dict(sv["urls"])
    chk("one link per group (4)", set(sv["group_tokens"]) == set(VOTING["groups"]))
    chk("bound to the configured port", sv["port"] == PORT, sv["port"])
    st, j, _, _ = http("GET", "/api/current?t=%s" % STATE["tokens"]["audience"])
    chk("before any presentation: phone sees no game, empty list", st == 200 and j["game"] is None and j["games"] == [], str(j)[:200])
    st, j, _, _ = http("GET", "/api/current?t=WRONGTOKEN")
    chk("invalid token → 403", st == 403)
    st, j, raw, _ = http("GET", "/v/%s" % STATE["tokens"]["jury"])
    chk("voter page served for jury link", st == 200 and b"<html" in raw[:400].lower(), st)
    st, _, _, _ = http("GET", "/v/not-a-token")
    chk("unknown voter link → 404 page", st == 404)
    codes = [c["code"] for c in api.getAccessCodes()["groups"]["jury"]["codes"]]
    chk("5 jury codes minted", len(codes) == 5 and len(set(codes)) == 5, codes)
    st, j, _, _ = http("GET", "/api/codes?t=%s" % api._voting_info["board_tokens"]["jury"])
    chk("code board lists jury codes", st == 200 and len(j["codes"]) == 5)
    st, j, _, _ = http("GET", "/api/codes?t=%s" % STATE["tokens"]["jury"])
    chk("voter token cannot read code board", st == 404)

    # ---- telefonlar: erişim kapıları
    section("5 phones: access gates")
    jury = [Phone("jury", i) for i in range(6)]
    for i, p in enumerate(jury[:5]):
        code = codes[i].lower() if i == 0 else codes[i]
        st, j = p.access(code=code)
        if not j.get("ok"):
            chk(f"jury {i} claims code", False, str(j))
    chk("5 jury phones claim 5 codes (lower-case accepted)", all(p.current()[1].get("authed") for p in jury[:5]))
    st, j = jury[5].access(code=codes[0])
    chk("used code on another phone → code_used", j.get("error") == "code_used", str(j))
    st, j = jury[5].access(code="ZZZZZZ")
    chk("bad code → bad_code", j.get("error") == "bad_code", str(j))
    st, j = jury[0].access(code=codes[0])
    chk("same phone re-claims its code (reconnect) → ok", j.get("ok") is True, str(j))
    team = [Phone("team", i) for i in range(9)]
    names = ["ali yılmaz", "Ayşe", "ALİ YILMAZ", "İlker Öz", "Zeynep", "Mert", "Ece", "Deniz"]
    for p, n in zip(team, names):
        st, j = p.access(name=n)
        if not j.get("ok"):
            chk(f"team name {n}", False, str(j))
    chk("8 team phones enter by name (case-insensitive, duplicate name = 2 seats)",
        all(p.current()[1].get("authed") for p in team[:8]))
    st, j = team[8].access(name="Ali Yılmaz")
    chk("3rd 'Ali Yılmaz' → name_used", j.get("error") == "name_used", str(j))
    st, j = team[8].access(name="Bilinmeyen Kişi")
    chk("name not on the list → bad_name", j.get("error") == "bad_name", str(j))
    mentors = [Phone("mentors", i) for i in range(4)]
    st, j = mentors[0].access(pin="0000")
    chk("wrong PIN → bad_pin", j.get("error") == "bad_pin", str(j))
    for p in mentors[:3]:
        p.access(pin="4321")
    st, j = mentors[3].access(pin="4321")
    chk("PIN seats full (limit 3) → full", j.get("error") == "full", str(j))
    chk("3 mentors authed", all(p.current()[1].get("authed") for p in mentors[:3]))
    st, j = mentors[3].vote("rootexe", {"overall": 5})
    chk("unauthed mentor cannot vote → need_access/full", st == 403 and j.get("error") in ("need_access", "full"), str((st, j)))
    audience = [Phone("audience", i) for i in range(31)]
    early_aud = audience[:12]
    for p in early_aud:
        p.current()

    # ---- sunum
    section("6 presentation of every game")
    FAILED_STATES = []
    eff = api._effective_order()
    num = {gid: i + 1 for i, gid in enumerate(eff)}
    presented = []

    def ui_mark_presented(gid):
        """Arayüzün yaptığı: LL.presented → CONFIG.presentation.presented (kalıcı)."""
        if gid not in presented:
            presented.append(gid)
        c = api._load_config()
        c.setdefault("presentation", {})["presented"] = list(presented)
        api.saveConfig(c)

    def phone_view():
        st, j = early_aud[0].current()
        return j

    def present_exe(gid, minutes=2 / 60, press=True, expect_timesup=True):
        m = desk.mark()
        ui_mark_presented(gid)
        r = api.launchGame(gid, 0, minutes, {"number": num[gid], "mode": "dark"})
        if not r.get("ok"):
            return r, None
        proc = STARTED[-1][1] if STARTED else None
        ok_wait = desk.wait_for(m, "timer:waiting", timeout=5)
        out = {"waiting": ok_wait is not None, "proc": proc}
        if press:
            out["start"] = api.startTimer()
            out["started"] = desk.wait_for(m, "timer:started", timeout=5) is not None
        if expect_timesup:
            out["timesup"] = desk.wait_for(m, "timer:timesup", timeout=8)
            out["closed"] = desk.wait_for(m, "game:closed", timeout=6)
        return r, out

    # (a) sıranın ilk oyunu: Türkçe/uzun adlı exe — tam akış: kapı → Süreyi başlat → süre bitti → kapandı
    first = eff[0]
    chk("first in order is the unicode game", first == "unicode_tr")
    r, o = present_exe(first)
    chk("launch ok", r.get("ok"), str(r))
    chk("gate waits for 'Start timer' (timer:waiting)", o and o["waiting"])
    chk("startTimer → timer:started", o and o.get("start", {}).get("ok") and o["started"], str(o and o.get("start")))
    chk("time-up event carries mode kill", o and o["timesup"] and o["timesup"].get("mode") == "kill", str(o and o.get("timesup")))
    chk("game:closed after time-up", o and o["closed"] is not None)
    chk("game process actually killed", o and wait_until(lambda: not alive(o["proc"]), 5))
    chk("overlay (gate/strip) closed", wait_until(lambda: not OVERLAYS[-1].alive, 3))
    fl = OVERLAYS[-1].args
    chk("overlay got number 01 and game title", "--number=01" in fl and any(a.startswith("--gate-title=" + LONG_TR[:10]) for a in fl),
        [a for a in fl if a.startswith(("--number", "--gate-title"))])
    j = phone_view()
    chk("phone: current game = presented game with number", j["game"] and j["game"]["id"] == first and j["game"].get("no") == 1,
        str(j.get("game")))

    # (b) ikinci: finish early (Durdur)
    gid = eff[1]
    r, o = present_exe(gid, minutes=5, expect_timesup=False)
    time.sleep(0.4)
    m = desk.mark()
    api.stopGame()
    chk("finish early: game process killed", wait_until(lambda: not alive(o["proc"]), 5))
    chk("finish early: no time-up event", desk.wait_for(m, "timer:timesup", timeout=1.2) is None)
    chk("finish early: gate cleared", api._gate is None)

    # (c) çöken oyun: pencere gelmeden kapanır → failed (arayüz "sunuldu" saymaz)
    m = desk.mark()
    r = api.launchGame("crasher", 0, 5, {"number": num["crasher"]})
    closed = desk.wait_for(m, "game:closed", timeout=6)
    chk("crash before window → game:closed failed=True", r.get("ok") and closed == {"failed": True}, str((r, closed)))
    chk("crash: overlay closed, gate cleared", wait_until(lambda: not OVERLAYS[-1].alive and api._gate is None, 3))
    j = phone_view()
    chk("crash: phones no longer show the crashed game as current", j.get("game") is None, str(j.get("game")))
    chk("crash: never-seen crashed game not votable on phones", "crasher" not in [g["id"] for g in j["games"]],
        [g["id"] for g in j["games"]])
    FAILED_STATES.append("crasher")

    # (c2) yüklenirken kapıda Esc (iptal): oyun kapanır, telefonlarda "şimdi sunuluyor" kalmaz
    m = desk.mark()
    r = api.launchGame("nested", 0, 5, {"number": num["nested"]})
    gdir = next((x.split("=", 1)[1] for x in OVERLAYS[-1].args if x.startswith("--gate=")), None)
    open(os.path.join(gdir, "cancel"), "w").close()
    cl = desk.wait_for(m, "game:closed", timeout=5)
    chk("cancel while loading → game:closed cancelled, process killed", cl == {"cancelled": True}
        and wait_until(lambda: not alive(STARTED[-1][1]), 5), str(cl))
    j = phone_view()
    chk("cancel: phones show no current game, cancelled game not votable", j.get("game") is None
        and "nested" not in [g["id"] for g in j["games"]], str(j.get("game")))

    # (d) başlatılamayan oyun: Popen hatası → ok:false, kapı sahipsiz kalmaz
    n_ov = len(OVERLAYS)
    r = api.launchGame("blocked", 0, 5, {"number": num["blocked"]})
    chk("launch failure → ok:false with reason", r.get("ok") is False and "simulated" in str(r.get("error")), str(r))
    chk("launch failure: gate overlay closed", len(OVERLAYS) == n_ov + 1 and not OVERLAYS[-1].alive)

    # (e) oyun sunum sırasında kendi kapanır
    r, o = present_exe("selfexit", minutes=5, expect_timesup=False)
    m = desk.mark()
    closed = desk.wait_for(m, "game:closed", timeout=6)
    chk("game exits on its own mid-presentation → game:closed (not failed)", closed is not None and not closed.get("failed"), str(closed))
    chk("self-exit: overlay closed", wait_until(lambda: not OVERLAYS[-1].alive, 3))

    # (f) web oyunu: yerel sunucu + (sahte, penceresiz) tarayıcı sayfayı gerçekten çeker
    m = desk.mark()
    ui_mark_presented("webgame")
    r = api.launchGame("webgame", 0, 5, {"number": num["webgame"]})
    chk("web game launches", r.get("ok"), str(r))
    ok = wait_until(lambda: BROWSERS and os.path.exists(BROWSERS[-1][2]) and os.path.getsize(BROWSERS[-1][2]) > 0, 8)
    body = open(BROWSERS[-1][2], encoding="utf-8").read() if ok else ""
    chk("web build served over local HTTP (200 + page)", body.startswith("200") and "SIM-WEB-OK" in body, body[:120])
    web_url = BROWSERS[-1][0] if BROWSERS else ""
    desk.wait_for(m, "timer:waiting", timeout=5)
    api.startTimer()
    time.sleep(0.3)
    api.stopGame()
    chk("web: browser process killed on stop", wait_until(lambda: not alive(BROWSERS[-1][1]), 5))

    def web_down():
        try:
            import urllib.request
            urllib.request.urlopen(web_url, timeout=1)
            return False
        except Exception:
            return True
    chk("web: local game server shut down", wait_until(web_down, 5), web_url)

    # (g) çalışma zamanı eksik (.jar/.love) → net hata
    for gid, rt in (("jargame", java), ("lovegame", love)):
        if not rt:
            r = api.launchGame(gid, 0, 5)
            chk(f"{gid}: runtime missing → error runtime_missing", r.get("ok") is False and r.get("error") == "runtime_missing", str(r))

    # (h) elle sunum (Mac yapısı: takım kendi bilgisayarından)
    m = desk.mark()
    ui_mark_presented("maconly")
    r = api.launchGame("maconly", 0, 2 / 60, {"manual": True, "number": num["maconly"]})
    w = desk.wait_for(m, "timer:waiting", timeout=3)
    chk("manual presentation: no process, gate waits (manual)", r.get("manual") and w and w.get("manual"), str((r, w)))
    n_started = len(STARTED)
    api.startTimer()
    tu = desk.wait_for(m, "timer:timesup", timeout=6)
    cl = desk.wait_for(m, "game:closed", timeout=4)
    chk("manual: time-up + closed (manual flag)", tu and tu.get("manual") and cl and cl.get("manual"), str((tu, cl)))
    chk("manual: no game process spawned", len(STARTED) == n_started)
    j = phone_view()
    chk("phone: manual game is current and votable", j["game"]["id"] == "maconly" and "maconly" in [g["id"] for g in j["games"]])

    # (i) kalan oyunlar sırayla; çok exe'li oyunda 2. exe; aynı adlı iki oyun
    for gid in [x for x in eff if x not in presented and x not in ("crasher", "blocked", "jargame", "lovegame",
                                                                       "linuxonly", "brokenmeta", "selfexit")]:
        idx = 1 if gid == "multiexe" else 0
        m = desk.mark()
        ui_mark_presented(gid)
        r = api.launchGame(gid, idx, 1 / 60, {"number": num[gid]})
        if not r.get("ok"):
            chk(f"present {gid}", False, str(r))
            continue
        if gid == "multiexe":
            chk("multi exe: chosen 2nd candidate launched", STARTED[-1][0].endswith(G["multiexe"]["exes"][1].replace("/", os.sep)),
                STARTED[-1][0])
        desk.wait_for(m, "timer:waiting", timeout=5)
        api.startTimer()
        if desk.wait_for(m, "game:closed", timeout=8) is None:
            chk(f"present {gid}: closes after time-up", False, [e for e, _ in desk.since(m) if e != "timer:tick"])
    # selfexit was presented (it ran); linux build presented manually
    ui_mark_presented("selfexit")
    m = desk.mark()
    ui_mark_presented("linuxonly")
    api.launchManual("linuxonly", 5, {})
    desk.wait_for(m, "timer:waiting", timeout=3)
    api.startTimer()
    time.sleep(0.2)
    api.stopGame()
    cl = desk.wait_for(m, "game:closed", timeout=3)
    chk("manual: Stop → game:closed manual", cl is not None, str(cl))
    # (j) ertelenen oyun yeniden sunulur (aynı oyun ikinci kez): telefon listesinde tek kez
    m = desk.mark()
    r = api.launchGame("rootexe", 0, 5, {"number": num["rootexe"]})
    desk.wait_for(m, "timer:waiting", timeout=5)
    time.sleep(0.2)
    m2 = desk.mark()
    r2 = api.launchGame("dup_a", 0, 5, {"number": num["dup_a"]})     # başka oyun başlatılınca öncekisi kapanır
    chk("launching another game kills the previous one", wait_until(lambda: not alive(STARTED[-2][1]), 5))
    api.stopGame()
    time.sleep(0.3)
    j = phone_view()
    ids = [g["id"] for g in j["games"]]
    chk("presented-again game listed once on phones", ids.count("rootexe") == 1 and len(ids) == len(set(ids)), ids)
    chk("phone list numbers match presentation order", all(g.get("no") == num[g["id"]] for g in j["games"]),
        [(g["id"], g.get("no")) for g in j["games"]])
    chk("crashed / failed launches are not marked presented by UI path", "blocked" not in presented)
    live_procs = [p for _, p in STARTED if alive(p)]
    chk("no game process left running after presentations", not live_procs, [p.pid for p in live_procs])
    chk("no overlay left open", not [o for o in OVERLAYS if o.alive])

    # ---------------------------------------------------------------- 7) oylar
    section("7 voting during/after presentation")
    st, j = early_aud[0].current()
    votable = [g["id"] for g in j["games"]]
    print("   votable on phones:", votable)
    chk("every presented game is votable on phones", set(presented) <= set(votable), sorted(set(presented) - set(votable)))
    chk("phone list has nothing that was not presented", set(votable) <= set(presented), sorted(set(votable) - set(presented)))
    # sunulmamış / liste dışı oyuna oy
    st, j = early_aud[1].vote("jargame" if "jargame" not in votable else "brokenmeta", rnd_scores(CATS))
    chk("vote on a not-presented game → 409 unknown_game", st == 409 and j.get("error") == "unknown_game", str((st, j)))
    st, j = early_aud[1].vote("withdrawn", rnd_scores(CATS))
    chk("vote on excluded game → rejected", st == 409, str((st, j)))
    # geçersiz istekler
    st, j, _, _ = http("POST", "/api/vote", {"t": "bad", "voter": "v_x_1", "game_id": first, "scores": {"overall": 5}})
    chk("vote with invalid token → 403", st == 403)
    st, j = early_aud[2].vote(first, {"overall": 0}, record=False)
    chk("score 0 → 400", st == 400)
    st, j = early_aud[2].vote(first, {"overall": 11}, record=False)
    chk("score 11 → 400", st == 400)
    st, j = early_aud[2].vote(first, {"overall": "abc"}, record=False)
    chk("score 'abc' → 400", st == 400)
    st, j = early_aud[2].vote(first, {"audio": 5}, record=False)
    chk("only disabled category → 400 no valid scores", st == 400, str(j))
    st, j, _, _ = http("POST", "/api/vote", {"t": STATE["tokens"]["audience"], "voter": "bad voter id!", "game_id": first,
                                              "scores": {"overall": 5}})
    chk("malformed voter id → 400", st == 400)

    # eşzamanlı kalabalık: her telefon farklı anda, farklı oyun alt kümesi
    errors = []

    def crowd(p, k_games, partial):
        try:
            st, j = p.current()
            if st != 200 or not j.get("authed"):
                errors.append((p.voter, "current", st, j.get("full")))
                return
            lst = [g["id"] for g in j["games"]]
            RNG2 = random.Random(hash(p.voter) & 0xffff)
            for gid in RNG2.sample(lst, min(k_games, len(lst))):
                st, jj = p.vote(gid, rnd_scores(CATS, partial))
                if not jj.get("ok"):
                    errors.append((p.voter, gid, st, jj.get("error")))
        except Exception as e:
            errors.append((p.voter, repr(e)))

    ths = []
    for p in jury[:5]:
        ths.append(threading.Thread(target=crowd, args=(p, len(votable), False)))
    for p in team[:8]:
        ths.append(threading.Thread(target=crowd, args=(p, 6, True)))
    for p in mentors[:3]:
        ths.append(threading.Thread(target=crowd, args=(p, 4, False)))
    for p in audience[:30]:
        ths.append(threading.Thread(target=crowd, args=(p, RNG.randint(1, 5), True)))
    for t in ths:
        t.start()
        time.sleep(0.01)
    for t in ths:
        t.join(120)
    chk(f"{len(ths)} phones vote concurrently without errors", not errors, errors[:5])
    st, j = audience[30].current()
    chk("31st audience phone: seats full (limit 30)", j.get("full") is True and not j.get("authed"), str(j)[:200])
    st, j = audience[30].vote(first, rnd_scores(CATS), record=False)
    chk("31st audience phone cannot vote → full", st == 403 and j.get("error") == "full", str((st, j)))
    # skor değiştirme (upsert)
    p = audience[0]
    st, j = p.vote(first, {"overall": 10, "fun": 10, "theme": 10, "originality": 10})
    st, j = p.vote(first, {"overall": 2, "fun": 3, "theme": 4, "originality": 5})
    mine = [v for v in api._voting.votes if v["voter"] == p.voter and v["game_id"] == first]
    chk("changing a score replaces the vote (1 record, latest scores)", len(mine) == 1 and mine[0]["scores"]["overall"] == 2, mine)
    # çift gönderim (aynı anda 6 kez)
    p = audience[1]
    gid = votable[-1]
    sc = {"overall": 7, "fun": 7, "theme": 7, "originality": 7}
    tt = [threading.Thread(target=p.vote, args=(gid, sc)) for _ in range(6)]
    [t.start() for t in tt]
    [t.join() for t in tt]
    mine = [v for v in api._voting.votes if v["voter"] == p.voter and v["game_id"] == gid]
    chk("double/concurrent submits → single vote", len(mine) == 1, len(mine))
    # güncel olmayan (eski) oyuna oy: kabul
    st, j = audience[2].vote(votable[0], rnd_scores(CATS))
    chk("vote on an earlier (non-current) presented game accepted", j.get("ok") is True, str(j))
    # yeniden bağlanma: aynı voterId → koltuk ve oylar korunur
    p = audience[3]
    before = len([v for v in api._voting.votes if v["voter"] == p.voter])
    st, j = p.current()
    chk("reconnect same voter id: still authed, not full, votes kept", j.get("authed") and not j.get("full")
        and len([v for v in api._voting.votes if v["voter"] == p.voter]) == before)
    # geç katılan seyirci: tüm sunulmuş oyunları görür (koltuk boşsa)
    st, j = jury[0].current()
    chk("late joiner sees the full presented list", [g["id"] for g in j["games"]] == votable)

    # ---------------------------------------------------------------- 8) telefondan yönetim
    section("8 phone remote control (admin)")
    info = api.adminSetEnabled(True)
    chk("admin panel enabled, local URL", info.get("enabled") and info.get("localUrl"), str(info)[:200])
    adm_path = "/" + info["localUrl"].split("/", 3)[3]
    st, _, _, _ = http("GET", "/admin/" + "x" * 30)
    chk("wrong admin token → 404", st == 404)
    st, _, raw, hd = http("GET", adm_path)
    sid = next((re.match(r"jd_admin=([^;]*)", c).group(1) for c in hd["_cookies"] if c.startswith("jd_admin=")), None)
    csrf = (re.search(rb'CSRF="([^"]+)"', raw or b"") or [None, b""])[1].decode()
    chk("admin page + session cookie + CSRF", st == 200 and sid and csrf)
    ORIGIN = "http://127.0.0.1:%d" % STATE["port"]

    def ah(s=None, c=None):
        return {"Cookie": "jd_admin=" + (s or sid), "X-JamDeck-Admin": c or csrf, "Origin": ORIGIN}
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "vote.close", "args": {"confirm": True}}, ah())
    chk("unpaired phone cannot command → 401 pair", st == 401, str((st, j)))
    st, j, _, _ = http("POST", "/admin/api/pair", {}, ah(c="wrong"))
    chk("bad CSRF → 403", st == 403)
    st, j, _, _ = http("POST", "/admin/api/pair", {}, {"Cookie": "jd_admin=nope", "X-JamDeck-Admin": csrf, "Origin": ORIGIN})
    chk("unknown session → 404", st == 404)
    st, pj, _, _ = http("POST", "/admin/api/pair", {}, ah())
    chk("pair request → code + key", st == 200 and pj.get("code") and pj.get("key"), str(pj))
    req = next((r for r in api.adminInfo()["requests"] if r["code"] == pj["code"]), None)
    r = api.adminApprove(req["id"]) if req else {}
    st, cj, _, hd = http("POST", "/admin/api/claim", {"key": pj["key"]}, ah())
    sid2 = next((re.match(r"jd_admin=([^;]*)", c).group(1) for c in hd["_cookies"] if c.startswith("jd_admin=")), None)
    chk("desktop approves → phone claims session", req and st == 200 and cj.get("ok") and sid2, str(cj))
    sid = sid2

    def desk_report(live=None):
        api.adminReport({"screen": "launcher", "liveId": live, "selectedId": eff[0],
                         "games": [{"id": g, "no": i + 1, "name": api._games[g]["name"], "team": "", "st": "queue"}
                                   for i, g in enumerate(eff)]})
    st, j, _, _ = http("GET", "/admin/api/state", None, ah())
    chk("paired phone reads state", st == 200 and j.get("ok") is not False, str(j)[:200])
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "present.start", "args": {"gameId": "rootexe", "minutes": 5}}, ah())
    chk("no desktop report → no_desktop (no blind command)", j.get("error") == "no_desktop", str(j))
    desk_report()
    m = desk.mark()
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "present.start", "args": {"gameId": "rootexe", "minutes": 1}}, ah())
    chk("phone: present.start → desktop starts the game", j.get("ok") is True and desk.wait_for(m, "timer:waiting", 3), str(j))
    desk_report(live="rootexe")
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "present.start", "args": {"gameId": "dup_a"}}, ah())
    chk("phone: start while a game is live → refused 'live'", j.get("error") == "live", str(j))
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "timer.start", "args": {}}, ah())
    chk("phone: timer.start", j.get("ok") is True and desk.wait_for(m, "timer:started", 3), str(j))
    # aynı anda masaüstü de durdurur
    api.stopGame()
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "present.finish", "args": {}}, ah())
    chk("phone finish after desktop already stopped → no crash, ok", st in (200, 409) and isinstance(j, dict), str((st, j)))
    desk_report()
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "present.start", "args": {"gameId": "../../etc"}}, ah())
    chk("phone: unknown game id → 400 unknown_game", st == 400 and j.get("error") == "unknown_game", str(j))
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "vote.close", "args": {}}, ah())
    chk("phone: vote.close without confirm → refused", j.get("error") == "confirm", str(j))
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "rm -rf", "args": {}}, ah())
    chk("phone: unknown action → 400", st == 400)

    # ---------------------------------------------------------------- 9) sonuçlar
    section("9 results")
    time.sleep(0.2)
    res = api.getResults()
    vcfg = api._load_config()["voting"]
    ref = reference(vcfg, ACCEPTED, excluded={"withdrawn"})
    diff = [(g["id"], g["weighted"], ref.get(g["id"])) for g in res["games"] if abs(g["weighted"] - ref.get(g["id"], -1)) > 1e-6]
    chk("results match independent calculation (weights, groups, multiplier)", not diff and len(res["games"]) == len(ref), diff[:3])
    chk("participants = unique phones", res["participants_total"] == len({k[2] for k in ACCEPTED}),
        (res["participants_total"], len({k[2] for k in ACCEPTED})))
    ranks = [g["rank"] for g in res["games"]]
    chk("ranks are competition ranks 1.. (sorted)", ranks[0] == 1 and all(ranks[i] <= ranks[i + 1] for i in range(len(ranks) - 1)), ranks)
    zero = [gid for gid in presented if gid not in {g["id"] for g in res["games"]}]
    print("   presented games with zero votes (absent from results):", zero)
    # eşit puan: iki oyuna aynı oylar → aynı sıra
    # liste dışı: oy almış bir oyunu çıkar → sonuçlarda yok, oyları duruyor; geri al → döner
    victim = res["games"][-1]["id"]
    nv = len([v for v in api._voting.votes if v["game_id"] == victim])
    api.setGameExcluded(victim, True)
    res3 = api.getResults()
    chk("excluded game absent from results", victim not in [g["id"] for g in res3["games"]])
    chk("excluded game's votes kept", len([v for v in api._voting.votes if v["game_id"] == victim]) == nv and nv > 0)
    st, j = jury[0].current()
    chk("excluded game removed from phone list", victim not in [g["id"] for g in j["games"]])
    # ek puanı olan liste dışı oyun da sonuçlara sızmamalı
    api.setBonus(victim, 50, "bonus before exclusion", "x")
    res3b = api.getResults()
    chk("excluded game with bonus points still absent from results", victim not in [g["id"] for g in res3b["games"]],
        [g["id"] for g in res3b["games"]])
    api.resetBonus()
    api.setGameExcluded(victim, False)
    res4 = api.getResults()
    chk("restored game back in results with its votes", victim in [g["id"] for g in res4["games"]])
    st, j = jury[0].current()
    chk("restored (presented) game back on phone list", victim in [g["id"] for g in j["games"]])
    # Excel
    desk.dialog = os.path.join(ROOT, "export", "sonuc.xlsx")
    os.makedirs(os.path.dirname(desk.dialog))
    ex = api.exportResults()
    chk("XLSX export writes a file", ex.get("ok") and os.path.getsize(ex["path"]) > 3000, str(ex))
    try:
        import openpyxl
        wb = openpyxl.load_workbook(ex["path"], read_only=True)
        txt = " ".join(str(c) for ws in wb.worksheets for row in ws.iter_rows(values_only=True) for c in row if c)
        chk("XLSX contains Turkish long title + team names", LONG_TR[:20] in txt and "Takım Bir" in txt)
        chk("XLSX has no voter-private PIN", "4321" not in txt)
    except ImportError:
        chk("openpyxl available", False)
    # sonuç görseli (PNG) arayüzde çizilir; arka uç yalnız kaydeder
    desk.dialog = os.path.join(ROOT, "export", "sonuc")
    r = api.savePng("data:image/png;base64," + base64.b64encode(PNG).decode(), "Sonuclar.png")
    chk("results PNG saved (extension added)", r.get("ok") and r["path"].endswith(".png")
        and open(r["path"], "rb").read() == PNG, str(r))
    desk.dialog = None
    chk("export cancelled → ok:false cancelled", api.exportResults().get("cancelled") is True)

    # ---------------------------------------------------------------- 10) sonuçlandır / yeniden aç
    section("10 finalize / reopen")
    r = api.finalizeVoting()
    st, j = audience[4].vote(first, rnd_scores(CATS), record=False)
    chk("after Sonuçlandır: vote → 409 closed", r.get("ok") and st == 409 and j.get("error") == "closed", str((st, j)))
    st, j = audience[4].current()
    chk("phone sees closed", j.get("closed") is True)
    snapshot = [(g["id"], g["weighted"]) for g in api.getResults()["games"]]
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "vote.open", "args": {}}, ah())
    chk("phone: vote.open reopens", j.get("ok") is True and api.getVotingStatus()["closed"] is False, str(j))
    st, j = audience[4].vote(first, rnd_scores(CATS))
    chk("after reopen: vote accepted", j.get("ok") is True)
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "vote.close", "args": {"confirm": True}}, ah())
    chk("phone: vote.close finalizes", j.get("ok") is True and api.getVotingStatus()["closed"] is True, str(j))
    zc = json.loads(json.dumps(vcfg))
    for g in zc["groups"].values():
        g["weight"] = 0
    api.setVotingConfig(zc)
    cfg = api._load_config(); cfg["voting"] = zc; api.saveConfig(cfg)
    r = api.reopenVoting()
    chk("reopen refused while all weights are 0", r.get("ok") is False and r.get("error") == "zero_weights", str(r))
    st, j, _, _ = http("POST", "/admin/api/cmd", {"action": "vote.open", "args": {}}, ah())
    chk("phone vote.open refused with zero weights", j.get("ok") is False, str(j))
    api.setVotingConfig(vcfg)
    cfg = api._load_config(); cfg["voting"] = vcfg; api.saveConfig(cfg)

    # ---------------------------------------------------------------- 11) çökme / yeniden açılış
    section("11 crash + restart resilience")
    before_res = [(g["id"], round(g["weighted"], 9), g["rank"]) for g in api.getResults()["games"]]
    before_tokens = dict(STATE["tokens"])
    before_boards = dict(api._voting_info["board_tokens"])
    before_codes = api.getAccessCodes()["groups"]
    excluded_before = api._excluded_ids()
    order_before = api._load_config()["presentation"]["order"]
    # "çökme": flush beklemeden süreci kaybet → sunucu thread'i durur ama stop() (son yazım) çağrılmaz
    time.sleep(2.0)       # biriktirilmiş yazım (≤1.5 sn) diske ulaşsın: gerçek çökmede pencere budur
    old = api._voting
    old.running = False
    old.httpd.shutdown()
    old.httpd.server_close()
    del api
    api, desk = new_api()
    games_r = api.scanGames()
    chk("restart: same games, same ids", sorted(g["id"] for g in games_r) == sorted(G))
    chk("restart: exclusion kept", api._excluded_ids() == excluded_before and "withdrawn" not in api._games)
    chk("restart: presentation order kept", api._load_config()["presentation"]["order"] == order_before)
    chk("restart: presented list kept", api._load_config()["presentation"].get("presented") == presented)
    chk("restart: closed state kept", api.getVotingStatus()["closed"] is True)
    chk("restart: results visible before server start", [(g["id"], round(g["weighted"], 9), g["rank"]) for g in api.getResults()["games"]] == before_res)
    sv2 = api.startVoting()
    chk("restart: server starts on same port", sv2.get("ok") and sv2["port"] == PORT, str(sv2)[:200])
    STATE["port"] = sv2["port"]
    chk("restart: voter links unchanged (QR stable)", sv2["group_tokens"] == before_tokens and sv2["urls"] == LINKS0)
    chk("restart: code-board links unchanged", sv2["board_tokens"] == before_boards)
    after_res = [(g["id"], round(g["weighted"], 9), g["rank"]) for g in api.getResults()["games"]]
    chk("restart: votes + ranking identical", after_res == before_res, (before_res[:3], after_res[:3]))
    chk("restart: jury codes + claims kept", api.getAccessCodes()["groups"]["jury"]["codes"] == before_codes["jury"]["codes"])
    st, j = jury[1].current()
    chk("restart: jury phone still authed without re-entering code", j.get("authed") is True)
    st, j = team[2].current()
    chk("restart: name-list phone still authed", j.get("authed") is True)
    st, j = mentors[1].current()
    chk("restart: PIN phone still authed", j.get("authed") is True)
    st, j = audience[5].current()
    chk("restart: audience seat kept", j.get("authed") is True and not j.get("full"))
    st, j = audience[30].current()
    chk("restart: 31st audience phone still full", j.get("full") is True)
    ids = [g["id"] for g in j["games"]]
    chk("restart: phone list = all presented (not excluded) games, in order",
        set(ids) == set(presented) - {"withdrawn"}, (sorted(ids), sorted(presented)))
    chk("restart: no current game until desktop starts one", j.get("game") is None)
    api.reopenVoting()
    st, j = audience[5].vote(presented[0], rnd_scores(CATS))
    chk("restart: voting continues after reopen", j.get("ok") is True, str(j))
    # yeni bir oyunu sun (yeniden açılıştan sonra)
    m = desk.mark()
    r = api.launchGame("emoji", 0, 5, {"number": api._effective_order().index("emoji") + 1})
    desk.wait_for(m, "timer:waiting", 5)
    api.stopGame()
    st, j = audience[5].current()
    chk("restart: presenting after restart updates phones", j["game"] and j["game"]["id"] == "emoji")
    # sonra düzgün kapanış: shutdown son yazımı yapar
    st, j = audience[6].vote("emoji", rnd_scores(CATS))
    api.shutdown()
    with open(VS.VOTES_FILE, encoding="utf-8") as f:
        on_disk = json.load(f)
    chk("clean shutdown flushes last vote to disk", any(v["voter"] == audience[6].voter and v["game_id"] == "emoji" for v in on_disk))
    api, desk = new_api()
    api.scanGames()
    sv3 = api.startVoting()
    STATE["port"] = sv3["port"]
    chk("2nd restart: links still unchanged", sv3["group_tokens"] == before_tokens)

    # ---------------------------------------------------------------- 12) sayaç + ayar dışa/içe aktarım
    section("12 countdown state + settings export/import")
    cfg = api._load_config()
    cfg["countdown"].update(armed=True, startAt="2026-12-13T18:00", durationHours=48)
    api.saveConfig(cfg)
    r = api.startCountdownServer()
    chk("countdown server starts (local only)", r.get("ok") and r["url"].startswith("http://127.0.0.1:"), str(r))
    cport = int(r["url"].rsplit(":", 1)[1].strip("/"))
    st, j, _, _ = http("GET", "/config.json", port=cport)
    chk("countdown /config.json: jam name + theme + start", st == 200 and j["jam"]["name"] == "Simülasyon Jam 2026"
        and j["jam"]["theme"] == "Soğuk Başlangıç" and j["countdown"]["startMs"] and j["countdown"]["durationHours"] == 48, str(j)[:200])
    chk("countdown state has no voting secrets", "4321" not in json.dumps(j) and "SIMKEY" not in json.dumps(j))
    st, _, raw, _ = http("GET", "/", port=cport)
    chk("countdown page served", st == 200 and b"<html" in raw[:500].lower())
    api.stopCountdownServer()
    desk.dialog = os.path.join(ROOT, "export", "jam_config.json")
    r = api.exportConfig()
    txt = open(desk.dialog, encoding="utf-8").read()
    exp = json.loads(txt)
    chk("settings exported", r.get("ok"))
    chk("export: no API key", "SIMKEY" not in txt and exp["itch"]["apiKey"] == "")
    chk("export: no PINs", "4321" not in txt and all("pin" not in g for g in exp["voting"]["groups"].values()))
    chk("export: no people names", "Ayşe" not in txt and "İlker" not in txt and "Ali Yılmaz" not in txt)
    chk("export: no local paths", "paths" not in exp and GAMES.replace("\\", "\\\\") not in txt)
    chk("export: no access codes / tokens", not any(c["code"] in txt for c in before_codes["jury"]["codes"])
        and not any(t in txt for t in before_tokens.values()))
    chk("export keeps categories/weights/groups", exp["voting"]["categories"] == vcfg["categories"]
        and exp["voting"]["groups"]["jury"]["weight"] == 50)
    # başka bilgisayara içe aktarım gibi: yerel PIN/isimler/klasör/anahtar korunur
    exp["jam"]["name"] = "İçe Aktarılan Jam"
    imp = os.path.join(ROOT, "export", "import.json")
    with open(imp, "w", encoding="utf-8") as f:
        json.dump(exp, f, ensure_ascii=False)
    desk.dialog = imp
    after = api.importConfig()
    chk("import: applied", after["jam"]["name"] == "İçe Aktarılan Jam")
    chk("import: local PIN + names + games folder + API key kept", after["voting"]["groups"]["mentors"]["pin"] == "4321"
        and after["voting"]["groups"]["team"]["names"] == VOTING["groups"]["team"]["names"]
        and after["paths"]["gamesDir"] == GAMES and after["itch"]["apiKey"] == "SIMKEY-not-real-0000")

    # ---------------------------------------------------------------- 13) Oylamayı sıfırla
    section("13 reset voting")
    st, j = audience[7].current()
    r = api.resetVotes()
    chk("reset ok", r.get("ok"))
    res = api.getResults()
    chk("reset: results empty", res.get("games") == [], len(res.get("games") or []))
    chk("reset: voting open again", api.getVotingStatus()["closed"] is False)
    new_tokens = dict(api._voting_info["group_tokens"])
    chk("reset: new event → new voter links (old 404)", new_tokens != before_tokens
        and http("GET", "/v/%s" % before_tokens["audience"])[0] == 404)
    STATE["tokens"] = new_tokens
    st, j = Phone("audience", "fresh").current()
    chk("reset: open seats freed (new audience phone gets a seat)", j.get("authed") is True and not j.get("full"), str(j)[:200])
    chk("reset: jury code claims kept (credentials)", any(c["claimed"] for c in api.getAccessCodes()["groups"]["jury"]["codes"]))
    # arayüz sıfırlamada sunumu da baştan alır (llClearPresented): telefon listesi de baştan olmalı
    ui = api._load_config(); ui["presentation"]["presented"] = []; api.saveConfig(ui)
    vis = [g["id"] for g in (j.get("games") or [])]
    chk("reset: phones no longer offer rehearsal games (only the live game, if any)",
        all(g == (api._voting.current_game or {}).get("id") for g in vis), vis)
    # yeni etkinlikte eşit puan: aynı oyları alan iki oyun aynı sırayı paylaşır (1, 2, 2, 4)
    tie_games = ["rootexe", "dup_a", "dup_b", "nested"]
    for gid in tie_games + ["zipped"]:
        m = desk.mark()
        api.launchManual(gid, 5, {})
        desk.wait_for(m, "timer:waiting", 3)
        api.stopGame()
    for gid, x in zip(tie_games, (9, 7, 7, 5)):
        st, j = jury[0].vote(gid, {c: x for c in CATS}, record=False)
    rr = {g["id"]: g["rank"] for g in api.getResults()["games"]}
    chk("tied games share rank (1,2,2,4)", [rr.get(g) for g in tie_games] == [1, 2, 2, 4], rr)
    chk("presented game with zero votes: not ranked (UI lists it under 'no votes')", "zipped" not in rr
        and "zipped" in [g["id"] for g in Phone("audience", "z").current()[1].get("games", [])], rr)
    api.stopVoting()

finally:
    section("cleanup")
    try:
        api.shutdown()
    except Exception:
        pass
    for _, p in STARTED + [(None, b[1]) for b in BROWSERS]:
        if p.poll() is None:
            try:
                p.kill()                      # yalnız bu testin başlattığı süreçler (PID ile)
            except Exception:
                pass
    leaked = [p.pid for _, p in STARTED if p.poll() is None]
    chk("no simulated game process leaked", not leaked, leaked)
    section(None)

print("\n================ SCENARIO SUMMARY ================")
TP = TF = 0
for name, p, f in SECTIONS:
    if name is None:
        continue
    TP += p
    TF += f
    print(f"{'OK ' if not f else 'BAD'}  {name:<45} {p:>3} pass {f:>3} fail")
print(f"\n{TP}/{TP + TF} passed")
for x in FAILS:
    print("  FAIL:", x)
if not os.environ.get("SIM_KEEP"):
    shutil.rmtree(ROOT, ignore_errors=True)
else:
    print("kept:", ROOT)
sys.exit(1 if TF else 0)
