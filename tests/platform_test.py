"""Build/platform desteği: sınıflandırma (sahte klasörlerle her tür), arayüz sözleşmesi alanları,
jam eşleşmesi (foreign) + kalıntı klasörler, getGamesDirInfo, özel başlatıcı, jar/love çalışma
zamanı yokken neden, ELLE SUNUM akışı (oyun süreci açılmadan süre/olaylar).
Gerçek oyun/pencere açılmaz (Popen sahte). Çalıştır: python tests/platform_test.py"""
import json
import os
import sys
import tempfile
import time

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_platform_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backend.api as A                 # noqa: E402
from backend import organize as ORG     # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
        print(f"PASS  {name}" + (f" — {extra}" if extra else ""))
    else:
        F += 1
        print(f"FAIL  {name}" + (f" — {extra}" if extra else ""))


def w(path, data="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(data, bytes) else "w", encoding=None if isinstance(data, bytes) else "utf-8") as f:
        f.write(data)


JAM = "https://itch.io/jam/ayazjam-2026"


def meta(title, platforms=None, jams=None, tags=None):
    extra = {"platforms": platforms or []}
    if jams is not None:
        extra["jams"] = jams
    if tags is not None:
        extra["tags"] = tags
    return json.dumps({"title": title, "author": "Dev", "extra": extra})


MINE = {"AYAZJAM 2026": "https://itch.io/jam/ayazjam-2026/rate/1"}
OTHER = {"Eski Jam": "https://itch.io/jam/baska-jam-2025/rate/9"}

G = tempfile.mkdtemp(prefix="jd_platform_games_")
# windows
w(os.path.join(G, "win", "metadata.json"), meta("Win", ["Windows"], MINE))
w(os.path.join(G, "win", "Win.exe"), "MZ")
w(os.path.join(G, "win", "UnityCrashHandler64.exe"), "MZ")
# vr (dll izi) ve vr (etiket)
w(os.path.join(G, "vrdll", "metadata.json"), meta("VR1", ["Windows"], MINE))
w(os.path.join(G, "vrdll", "VR1.exe"), "MZ")
w(os.path.join(G, "vrdll", "VR1_Data", "Plugins", "x86_64", "openvr_api.dll"), "D")
w(os.path.join(G, "vrtag", "metadata.json"), meta("VR2", ["Windows"], MINE, {"Virtual Reality (VR)": "u"}))
w(os.path.join(G, "vrtag", "VR2.exe"), "MZ")
# web tam / eksik
w(os.path.join(G, "web", "metadata.json"), meta("Web", ["HTML5"], MINE))
w(os.path.join(G, "web", "index.html"), '<script src="Build/loader.js"></script>')
w(os.path.join(G, "web", "Build", "loader.js"), "js")
w(os.path.join(G, "webbad", "metadata.json"), meta("WebBad", ["HTML5"], MINE))
w(os.path.join(G, "webbad", "index.html"), '<script type="module" src="/assets/i.js"></script>')
# jar / love
w(os.path.join(G, "jar", "metadata.json"), meta("Jar", ["Windows"], MINE))
w(os.path.join(G, "jar", "Oyun.jar"), "PK")
w(os.path.join(G, "love", "metadata.json"), meta("Love", ["Windows"], MINE))
w(os.path.join(G, "love", "oyun.love"), "PK")
# linux (.x86_64 ve uzantısız ELF), mac (.app), android
w(os.path.join(G, "linux", "metadata.json"), meta("Lin", ["Linux"], MINE))
w(os.path.join(G, "linux", "Game.x86_64"), b"\x7fELF....")
w(os.path.join(G, "elf", "metadata.json"), meta("Elf", ["Linux"], MINE))
w(os.path.join(G, "elf", "oyun"), b"\x7fELF\x02\x01")
w(os.path.join(G, "mac", "metadata.json"), meta("Mac", ["macOS"], MINE))
w(os.path.join(G, "mac", "Oyun.app", "Contents", "MacOS", "Oyun"), b"\xcf\xfa\xed\xfe")
w(os.path.join(G, "android", "metadata.json"), meta("And", ["Android"], MINE))
w(os.path.join(G, "android", "oyun.apk"), "PK")
# none: boş (yalnız metadata+kapak — eski hatada içeriği silinen achronia), exe yok, çıkarılamadı
w(os.path.join(G, "achronia", "metadata.json"), meta("UnBunny", ["Windows"], MINE))
w(os.path.join(G, "achronia", "cover.png"), "img")
w(os.path.join(G, "achronia", ".broken"), "no_exe")
w(os.path.join(G, "noexe", "metadata.json"), meta("NoExe", ["Windows"], MINE))
w(os.path.join(G, "noexe", "readme.txt"), "hi")
w(os.path.join(G, "badzip", "metadata.json"), meta("BadZip", ["Windows"], MINE))
w(os.path.join(G, "badzip", "files", "x.zip"), b"PK\x03\x04bozuk")
# çok platformlu (elagoht benzeri): exe + web + .app + linux → windows kazanır
w(os.path.join(G, "multi", "metadata.json"), meta("Multi", ["Windows", "Linux", "macOS", "HTML5"], MINE))
w(os.path.join(G, "multi", "Pixa.exe"), "MZ")
w(os.path.join(G, "multi", "index.html"), "<html></html>")
w(os.path.join(G, "multi", "Pixa.app", "Contents", "Info.plist"), "p")
w(os.path.join(G, "multi", "files", "Pixa.x86_64"), b"\x7fELF")
# yabancı jam / jam bilgisi yok / metadata yok
w(os.path.join(G, "eskijam", "metadata.json"), meta("Eski", ["Windows"], OTHER))
w(os.path.join(G, "eskijam", "Eski.exe"), "MZ")
w(os.path.join(G, "jamyok", "metadata.json"), meta("JamYok", ["Windows"]))
w(os.path.join(G, "jamyok", "J.exe"), "MZ")
w(os.path.join(G, "elle", "Elle.exe"), "MZ")               # metadata'sız elle bırakılmış
# kalıntılar
w(os.path.join(G, "ardkil", ".broken"), "no_exe")
os.makedirs(os.path.join(G, "devevo"))
w(os.path.join(G, "yalnizkapak", "cover.png"), "img")

NORT = {"java": None, "love": None}
infos, stale = ORG.scan_games(G, JAM, runtimes=NORT)
by = {g["id"]: g for g in infos}


def pr(gid):
    g = by.get(gid, {})
    return (g.get("platform"), g.get("problem"), g.get("runnable"))


chk("windows", pr("win") == ("windows", None, True), str(pr("win")))
chk("windows: yardımcı exe aday değil", [os.path.basename(c) for c in by["win"]["candidates"]] == ["Win.exe"])
chk("vr (openvr_api.dll izi)", pr("vrdll") == ("vr", None, True) and by["vrdll"]["vr"], str(pr("vrdll")))
chk("vr (itch etiketi)", pr("vrtag") == ("vr", None, True), str(pr("vrtag")))
chk("web tam", pr("web") == ("web", None, True), str(pr("web")))
chk("web eksik → web_incomplete", pr("webbad") == ("web", "web_incomplete", False), str(pr("webbad")))
chk("jar, Java yok → runtime_missing", pr("jar") == ("jar", "runtime_missing", False)
    and by["jar"]["detail"] == {"runtime": "java"}, str(pr("jar")))
chk("love, LÖVE yok → runtime_missing", pr("love") == ("love", "runtime_missing", False)
    and by["love"]["detail"] == {"runtime": "love"}, str(pr("love")))
chk("linux (.x86_64) → unsupported", pr("linux") == ("linux", "unsupported_platform", False), str(pr("linux")))
chk("linux (uzantısız ELF) → unsupported", pr("elf") == ("linux", "unsupported_platform", False), str(pr("elf")))
chk("mac (.app) → unsupported", pr("mac") == ("mac", "unsupported_platform", False), str(pr("mac")))
chk("android (.apk) → unsupported", pr("android") == ("android", "unsupported_platform", False), str(pr("android")))
chk("boş (içerik yok) → empty", pr("achronia") == ("none", "empty", False), str(pr("achronia")))
chk("exe yok → no_exe", pr("noexe") == ("none", "no_exe", False), str(pr("noexe")))
chk("açılamamış arşiv → extract_failed", pr("badzip") == ("none", "extract_failed", False), str(pr("badzip")))
chk("çok platformlu → windows", pr("multi") == ("windows", None, True), str(pr("multi")))
chk("metadata platformları iletilir", by["multi"]["declaredPlatforms"] == ["Windows", "Linux", "macOS", "HTML5"])

# jar/love: çalışma zamanı VARSA başlatılabilir
infos2, _ = ORG.scan_games(G, JAM, runtimes={"java": r"C:\j\javaw.exe", "love": r"C:\l\love.exe"})
by2 = {g["id"]: g for g in infos2}
chk("jar, Java var → oynanır", (by2["jar"]["platform"], by2["jar"]["runnable"]) == ("jar", True))
chk("love, LÖVE var → oynanır", (by2["love"]["platform"], by2["love"]["runnable"]) == ("love", True))
chk("launch_command jar → javaw -jar", ORG.launch_command("C:/x/O.jar", {"java": "javaw"}) == ["javaw", "-jar", "C:/x/O.jar"])
chk("launch_command love", ORG.launch_command("o.love", {"love": "love"}) == ["love", "o.love"])
try:
    ORG.launch_command("o.jar", {"java": None})
    chk("launch_command: Java yok → RuntimeMissing", False)
except ORG.RuntimeMissing as e:
    chk("launch_command: Java yok → RuntimeMissing", e.runtime == "java")
chk("launch_command bat → cmd /c", ORG.launch_command("a.bat", {})[-2:] == ["/c", "a.bat"])

# foreign + kalıntı
chk("geçerli jam → foreign=False", by["win"]["foreign"] is False)
chk("başka jam → foreign=True", by["eskijam"]["foreign"] is True)
chk("jam bilgisi yok → foreign=False (emin değil)", by["jamyok"]["foreign"] is False)
chk("metadata yok → foreign=False", by["elle"]["foreign"] is False)
infos3, _ = ORG.scan_games(G, "", runtimes=NORT)
chk("jam URL'si ayarlı değil → hiçbiri foreign", not any(g["foreign"] for g in infos3))
chk("jam slug çözümü", ORG.jam_slug("https://itch.io/jam/AyazJam-2026/entries") == "ayazjam-2026")
chk("kalıntılar oyun sayılmaz", {"ardkil", "devevo", "yalnizkapak"} == set(stale)
    and not ({"ardkil", "devevo", "yalnizkapak"} & set(by)), str(stale))
chk("tarama salt okur: kalıntılar yerinde", os.path.exists(os.path.join(G, "ardkil", ".broken")))

# ---------------------------------------------------------------- api: scanGames sözleşmesi
calls = []


class FakeProc:
    n = 0

    def __init__(self):
        FakeProc.n += 1
        self.pid = 9000 + FakeProc.n
        self.alive = True

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.alive = False


def fake_popen(*a, **k):
    calls.append(a[0] if a else k.get("args"))
    return FakeProc()


A.subprocess.Popen = fake_popen
api = A.JamDeckAPI()
events = []
api._emit = lambda e, p: events.append((e, p))
api._wait_for_window = lambda proc, timeout=60, stop_ev=None: True
api._kill_pid = lambda pid: None
cfg = api._load_config()
cfg["paths"]["gamesDir"] = G
cfg["itch"]["jamUrl"] = JAM
cfg["launcher"].update(onTimeUp="kill", killDelay=0, timerOverlay=True, kioskLock=False)
api.saveConfig(cfg)

ORG.find_runtimes = lambda: dict(NORT)     # bu makinede Java/LÖVE olsa da test belirleyici
lst = api.scanGames()
gm = {g["id"]: g for g in lst}
need = {"id", "team", "game", "cover", "hasCover", "exes", "is_broken", "is_web", "currentExe",
        "engine", "platform", "problem", "runnable", "foreign", "vr", "problemDetail",
        "declaredPlatforms", "customLauncher"}
chk("her oyunda sözleşme alanları", all(need <= set(g) for g in lst),
    str([sorted(need - set(g)) for g in lst if not need <= set(g)][:1]))
chk("platform değerleri sözleşmede", all(g["platform"] in ORG.PLATFORMS for g in lst))
chk("problem değerleri sözleşmede", all(g["problem"] in (None,) + ORG.PROBLEMS for g in lst))
chk("is_broken = not runnable", all(g["is_broken"] == (not g["runnable"]) for g in lst))
chk("is_web yalnız web", gm["web"]["is_web"] and not gm["win"]["is_web"])
chk("eski davranış: bozuk oyun da listede (gizlenmez)", "noexe" in gm and "achronia" in gm)
chk("kalıntı listede yok", "ardkil" not in gm and "devevo" not in gm)
chk("exes '/' ayraçlı", all("\\" not in e for g in lst for e in g["exes"]))

info = api.getGamesDirInfo()
chk("getGamesDirInfo: yol/var", info["path"] == G and info["exists"] is True, str(info))
chk("getGamesDirInfo: foreign = başka jam (1) + kalıntı (3)", info["foreign"] == 4 and info["stale"] == 3, str(info))
chk("getGamesDirInfo: games = jam'in oyunları", info["games"] == len(lst) - 1, str(info))
chk("openGamesDir yöntemi var", callable(getattr(api, "openGamesDir", None)))

# ---------------------------------------------------------------- özel başlatıcı
outside = tempfile.mkdtemp(prefix="jd_custom_")
cexe = os.path.join(outside, "Baslat.exe")
w(cexe, "MZ")
r = api.setCustomLauncher("mac", cexe)
chk("setCustomLauncher ok", r.get("ok") is True and r.get("path") == cexe, str(r))
chk("setCustomLauncher: geçersiz tür reddedilir",
    api.setCustomLauncher("mac", os.path.join(G, "noexe", "readme.txt")).get("error") == "unsupported_type")
chk("setCustomLauncher: olmayan dosya reddedilir",
    api.setCustomLauncher("mac", os.path.join(outside, "yok.exe")).get("error") == "not_found")
ov = json.load(open(api.OVERRIDES_FILE, encoding="utf-8"))
chk("özel başlatıcı kalıcı (game_overrides.json)", ov.get("mac", {}).get("launcher") == cexe, str(ov))
gm = {g["id"]: g for g in api.scanGames()}
chk("tarama: özel başlatıcı ilk aday, oynanır",
    gm["mac"]["customLauncher"] == cexe and gm["mac"]["runnable"] and gm["mac"]["platform"] == "windows"
    and gm["mac"]["exes"][0] == cexe.replace("\\", "/"), str({k: gm["mac"][k] for k in ("platform", "exes", "runnable")}))
calls.clear()
r = api.launchGame("mac", 0, 5)
game_calls = [c for c in calls if "--overlay" not in c]     # kapı (overlay) oyundan önce başlatılır
chk("özel başlatıcı ile başlatma", r.get("ok") is True and game_calls and game_calls[0] == [cexe], str(game_calls[:1]))
api.stopGame()
time.sleep(0.3)
chk("clearCustomLauncher", api.clearCustomLauncher("mac").get("ok") is True)
gm = {g["id"]: g for g in api.scanGames()}
chk("temizlenince eski sınıflandırma", gm["mac"]["platform"] == "mac" and not gm["mac"]["runnable"]
    and gm["mac"]["customLauncher"] is None)
# jar başlatıcı, Java yok → başlatma okunur hatayla reddedilir (süreç açılmaz)
ORG.find_java = lambda: None
calls.clear()
r = api.launchGame("jar", 0, 5)
chk("jar + Java yok: launchGame ok:false runtime_missing",
    r.get("ok") is False and r.get("error") == "runtime_missing" and r.get("runtime") == "java"
    and not calls, str(r))
# ad/takım geçersiz kılması ile özel başlatıcı birbirini silmez
api.setGameInfo("win", "Yeni Ad", "")
api.setCustomLauncher("win", cexe)
api.clearCustomLauncher("win")
ov = json.load(open(api.OVERRIDES_FILE, encoding="utf-8"))
chk("başlatıcı temizliği ad düzeltmesini korur", ov.get("win") == {"game": "Yeni Ad"}, str(ov.get("win")))

# ---------------------------------------------------------------- şeride "Sıradaki" metni
api.scanGames()


def overlay_args():
    return next((a for a in calls if isinstance(a, list) and "--overlay" in a), None) or []


calls.clear()
api.launchGame("win", 0, 5, {"number": 7, "next": "Sıradaki: 08 · Dash"})
time.sleep(0.4)
chk("launchGame opts.next → --next bayrağı", "--next=Sıradaki: 08 · Dash" in overlay_args(), str(overlay_args()))
api.stopGame()
time.sleep(0.3)
calls.clear()
api.launchGame("win", 0, 5, {"number": 7, "next": "  "})
time.sleep(0.4)
chk("boş opts.next → bayrak yok", overlay_args() and not any(a.startswith("--next") for a in overlay_args()),
    str(overlay_args()))
api.stopGame()
time.sleep(0.3)

# ---------------------------------------------------------------- ELLE SUNUM
api.scanGames()


class FakeVoting:
    is_running = True

    def __init__(self):
        self.cur = None

    def set_current(self, g):
        self.cur = g


api._voting = FakeVoting()
calls.clear()
events.clear()
kiosk_calls = []
api._kiosk_engage = lambda: kiosk_calls.append(1)
r = api.launchManual("mac", 1 / 60, {"next": "Sıradaki: 03 · Lin"})
chk("launchManual ok", r.get("ok") is True, str(r))
time.sleep(0.4)
names = [e for e, _ in events]
chk("elle: hiçbir süreç/pencere açılmadı (oyun yok, kapı/şerit yok)", calls == [], str(calls))
chk("elle: timer:waiting yayınlandı, süre basılmadan başlamadı",
    "timer:waiting" in names and "timer:started" not in names, str(names))
chk("elle: oylamada 'şu an sunulan' ayarlandı", (api._voting.cur or {}).get("id") == "mac", str(api._voting.cur))
chk("elle: aktif oyun kimliği", api._active_game_id == "mac")
r = api.startTimer()
chk("elle: 'Süreyi başlat' (startTimer) kapıyı açar", r.get("ok") is True, str(r))
end = time.time() + 4
while time.time() < end and "game:closed" not in [e for e, _ in events]:
    time.sleep(0.05)
names = [e for e, _ in events]
tu = [p for e, p in events if e == "timer:timesup"]
chk("elle: started → tick → timesup → game:closed",
    names.index("timer:started") < names.index("timer:timesup") < names.index("game:closed")
    and "timer:tick" in names, str(names))
chk("elle: timesup modu + manual bayrağı + sıradaki", tu and tu[0]["mode"] == "kill" and tu[0]["manual"] is True and tu[0].get("next") == "Sıradaki: 03 · Lin", str(tu))
chk("elle: kiosk uygulanmadı", kiosk_calls == [])
chk("elle: kapı temizlendi", api._gate is None)
# beklerken Durdur → süre başlamaz
events.clear()
api.launchManual("linux", 5)
time.sleep(0.2)
api.stopGame()
time.sleep(0.3)
names = [e for e, _ in events]
chk("elle: beklerken durdur → süre başlamaz, game:closed", "timer:started" not in names and "game:closed" in names, str(names))
chk("elle: durdurunca kapı yok", api._gate is None and api.startTimer().get("ok") is False)
# her oyun için çağrılabilir (runnable olsa da) + launchGame opts.manual yolu
events.clear()
calls.clear()
r = api.launchGame("win", 0, 5, {"manual": True, "number": 3})
time.sleep(0.2)
chk("launchGame(opts.manual) → elle sunum, süreç yok", r.get("manual") is True and calls == [], str(r))
api.stopGame()
time.sleep(0.2)
chk("bilinmeyen oyun → ok:false", api.launchManual("yok", 5).get("ok") is False)
# elle sunum çalışan bir oyunu kapatır (önceki sunum sahipsiz kalmaz)
api._games["win"]["candidates"] = [os.path.join(G, "win", "Win.exe")]
killed = []
api._kill_pid = lambda pid: killed.append(pid)
api.launchGame("win", 0, 5)
time.sleep(0.3)
running = api._active_process
api.launchManual("mac", 5)
time.sleep(0.2)
chk("elle sunum önceki oyunu kapatır", running is not None and running.pid in killed, str(killed))
api.stopGame()
time.sleep(0.3)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
