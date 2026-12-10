"""Oyun zamanlayıcısı: "Süre bitince" modları + art arda başlatma.
Süreçler sahte (gerçek oyun/overlay açılmaz). Çalıştır: python tests/launch_timer_test.py"""
import os
import sys
import tempfile
import time

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_timer_")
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


class FakeProc:
    n = 0

    def __init__(self, *a, **k):
        FakeProc.n += 1
        self.pid = FakeProc.n
        self.alive = True

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.alive = False


procs, killed, events, popen_args = [], [], [], []


def fake_popen(*a, **k):
    p = FakeProc()
    procs.append(p)
    popen_args.append(a[0] if a else k.get("args"))
    return p


A.subprocess.Popen = fake_popen
api = A.JamDeckAPI()
api._emit = lambda e, p: events.append((e, p))
api._wait_for_window = lambda proc, timeout=60, stop_ev=None: True


def fake_kill(pid):
    killed.append(pid)
    for p in procs:
        if p.pid == pid:
            p.terminate()


api._kill_pid = fake_kill
api._games = {"g": {"folder": ".", "candidates": ["game.exe"], "name": "G", "web": False}}


def press(timeout=3):
    """Arayüzden "Süreyi başlat" (kapı açılana dek bekle)."""
    end = time.time() + timeout
    while time.time() < end:
        if api._gate is not None:
            return api.startTimer()
        time.sleep(0.02)
    return {"ok": False, "error": "kapı açılmadı"}


def run(mode, delay, minutes, wait, opts=None, theme=None, gate=True):
    cfg = api._load_config()
    cfg["launcher"].update(onTimeUp=mode, killDelay=delay, timerOverlay=True, kioskLock=False)
    if theme is not None:
        cfg["theme"] = theme
    api.saveConfig(cfg)
    procs.clear(); killed.clear(); events.clear(); popen_args.clear()
    if opts is None:
        api.launchGame("g", 0, minutes)          # eski 3 argümanlı çağrı
    else:
        api.launchGame("g", 0, minutes, opts)
    if gate:
        press()
    time.sleep(wait)


def overlay_flags():
    """Son başlatmanın overlay komut satırı → {bayrak: değer} (yalnız --overlay sonrası)."""
    args = next((a for a in popen_args if isinstance(a, list) and "--overlay" in a), None)
    if args is None:
        return None
    rest = args[args.index("--overlay") + 1:]
    return dict(x[2:].split("=", 1) for x in rest)


def names():
    return [e for e, _ in events]


# kill: süre + gecikme sonunda oyun kapanır, overlay kapanır, mod/gecikme olayda
run("kill", 1, 1 / 60, 3.5)
game, ov = procs[0], procs[1]
chk("kill: oyun kapatıldı", game.pid in killed)
chk("kill: overlay kapandı", not ov.alive)
tu = [p for e, p in events if e == "timer:timesup"]
chk("kill: timesup mod+gecikme taşır", tu == [{"mode": "kill", "delay": 1}], str(tu))

# warn: oyun AÇIK kalır
run("warn", 1, 1 / 60, 2.5)
chk("warn: oyun kapatılmadı", procs[0].alive and procs[0].pid not in killed)
api.stopGame(); time.sleep(1.2)

# return: oyun açık kalır
run("return", 1, 1 / 60, 2.5)
chk("return: oyun kapatılmadı", procs[0].alive and procs[0].pid not in killed)
api.stopGame(); time.sleep(1.2)

# art arda başlatma: eski oyunun ölümü YENİ oyunun overlay'ini kapatmamalı
run("kill", 5, 5, 0.5)
api.launchGame("g", 0, 5)
time.sleep(2.5)
chk("yeniden başlatma: eski oyun kapatıldı", procs[0].pid in killed)
chk("yeniden başlatma: yeni overlay AÇIK", procs[3].alive)
api.stopGame()

# kiosk kilidi: oyun sırasında açık, oyun bitince kalkar
if sys.platform == "win32":
    cfg = api._load_config()
    cfg["launcher"].update(onTimeUp="kill", killDelay=1, timerOverlay=False, kioskLock=True)
    api.saveConfig(cfg)
    procs.clear(); killed.clear()
    api.launchGame("g", 0, 1 / 60)
    time.sleep(0.6)
    chk("kiosk: kapı beklerken de kilit açık", api._kiosk is not None and api._kiosk.active)
    press()
    chk("kiosk: oyun sırasında kilit açık", api._kiosk is not None and api._kiosk.active)
    time.sleep(3)
    chk("kiosk: oyun kapanınca kilit kalktı", api._kiosk is None)

# oyun üstü şerit: sıra numarası + arayüz modu adlı bayraklarla iletilir
run("warn", 1, 5, 0.6, opts={"number": 3, "mode": "light"})
fl = overlay_flags()
chk("overlay: numara iletildi (iki hane)", fl and fl.get("number") == "03", str(fl))
chk("overlay: mod iletildi", fl and fl.get("mode") == "light", str(fl))
chk("overlay: süre/vurgu/pid/bitti metni adlı", fl and {"minutes", "accent", "parent", "done"} <= set(fl), str(fl))
chk("overlay: süre doğru", fl and abs(float(fl["minutes"]) - 5) < 1e-6, str(fl))
api.stopGame(); time.sleep(1.2)

# eski çağrı (opts yok): numara yok, mod config'ten çözülür (uiMode > preset modu > zemin)
run("warn", 1, 5, 0.6, theme={"preset": "daylight", "mode": "light", "colors": {"bg": "#f6f6f6", "accent": "#ff5a1f"}})
fl = overlay_flags()
chk("eski çağrı: numara bayrağı yok", fl is not None and "number" not in fl, str(fl))
chk("eski çağrı: mod ayardan (preset açık)", fl and fl.get("mode") == "light", str(fl))
api.stopGame(); time.sleep(1.2)
run("warn", 1, 5, 0.6, opts={"number": "x"}, theme={"preset": "daylight", "mode": "light", "uiMode": "dark", "colors": {}})
fl = overlay_flags()
chk("uiMode preset modunu ezer", fl and fl.get("mode") == "dark", str(fl))
chk("geçersiz numara yazılmaz", fl and "number" not in fl, str(fl))
api.stopGame(); time.sleep(1.2)

# sayaç durumu (OBS sayfası): gerçek mod + jam teması
st = api._countdown_state()
chk("sayaç durumu theme.mode taşır", st["theme"].get("mode") == "dark", str(st["theme"].get("mode")))
cfg = api._load_config(); cfg["jam"]["tagline"] = "Soğuk Başlangıç"; api.saveConfig(cfg)
chk("sayaç durumu jam temasını taşır", api._countdown_state()["jam"].get("theme") == "Soğuk Başlangıç")
cfg["jam"]["tagline"] = "Game Jam"; api.saveConfig(cfg)
chk("varsayılan slogan → tema boş", api._countdown_state()["jam"].get("theme") == "")

# ---- BAŞLATMA KAPISI ----
cfg = api._load_config()
cfg["launcher"].update(onTimeUp="kill", killDelay=0, timerOverlay=True, kioskLock=False)
cfg["theme"] = {"preset": "studio", "mode": "dark", "colors": {"accent": "#ff5a1f", "bg": "#000000"}}
api.saveConfig(cfg)
# 1) basılmadan süre başlamaz (zaman aşımıyla kendiliğinden başlama yok)
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 1 / 60, {"number": 2})
time.sleep(2.5)
fl = overlay_flags() or {}
chk("kapı: overlay kapı bayraklarıyla açıldı", fl.get("gate") and fl.get("gate-label") and fl.get("gate-title") == "G"
    and fl.get("gate-dur") == "0:01", str(fl))
chk("kapı: timer:waiting yayınlandı", "timer:waiting" in names(), str(names()))
chk("kapı: basılmadan tik/timesup yok", "timer:tick" not in names() and "timer:timesup" not in names(), str(names()))
chk("kapı: oyun hâlâ açık", procs[0].alive)
# 2) overlay'in yazdığı başlama anı → api AYNI andan sayar; toplam süre tam
gdir = fl.get("gate")
t_click = time.time()
with open(os.path.join(gdir, "started.tmp"), "w", encoding="utf-8") as f:
    f.write(repr(t_click))
os.replace(os.path.join(gdir, "started.tmp"), os.path.join(gdir, "started"))
t_end = None
end = time.time() + 6
while time.time() < end:
    if "timer:timesup" in names():
        t_end = time.time()
        break
    time.sleep(0.02)
chk("kapı: başlayınca timer:started", "timer:started" in names())
chk("kapı: süre basıştan itibaren tam (1 sn)", t_end is not None and 0.9 <= t_end - t_click <= 1.4,
    f"{(t_end or 0) - t_click:.2f}s")
time.sleep(0.5)
chk("kapı: süre bitince oyun kapatıldı", procs[0].pid in killed)
chk("kapı: bekleme kapandıktan sonra temiz", api._gate is None)

# 3) kapı beklerken oyun kapanır → game:closed, overlay kapanır, kapı temizlenir
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)
press_wait = time.time() + 3
while api._gate is None and time.time() < press_wait:
    time.sleep(0.02)
gdir = (overlay_flags() or {}).get("gate")
procs[0].alive = False          # oyun çöktü
time.sleep(0.6)
chk("kapı beklerken oyun kapandı: game:closed", "game:closed" in names(), str(names()))
chk("kapı beklerken oyun kapandı: overlay kapandı", not procs[1].alive)
chk("kapı beklerken oyun kapandı: kapı temizlendi", api._gate is None and not os.path.isdir(gdir or "x"))
chk("kapı beklerken oyun kapandı: süre hiç başlamadı", "timer:started" not in names())
chk("kapı yokken startTimer ok:false", api.startTimer().get("ok") is False)

# 4) arayüzden başlatma: start.req (başlama anıyla) yazılır, süre başlar
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)
r = press()
gdir = (overlay_flags() or {}).get("gate")
chk("arayüzden başlat: ok", r.get("ok") is True, str(r))
chk("arayüzden başlat: start.req yazıldı", gdir and os.path.exists(os.path.join(gdir, "start.req")))
time.sleep(1.3)
chk("arayüzden başlat: süre işliyor", "timer:started" in names() and "timer:tick" in names())
# 5) beklerken Durdur → kapı kapanır, süre başlamaz
procs.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)       # önceki oyun kapanır (yeni başlatma)
time.sleep(0.4)
ov2 = procs[1]
api.stopGame(); time.sleep(0.5)
chk("beklerken durdur: overlay kapandı", not ov2.alive)
chk("beklerken durdur: kapı temizlendi", api._gate is None)
chk("beklerken durdur: süre başlamadı", "timer:started" not in names(), str(names()))

# 6) şerit kapalı → kapı yine çıkar (strip=0); startGate=False → eski davranış (anında başlar)
cfg = api._load_config(); cfg["launcher"].update(timerOverlay=False); api.saveConfig(cfg)
procs.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5); time.sleep(0.5)
fl = overlay_flags() or {}
chk("şerit kapalıyken de kapı (strip=0)", fl.get("gate") and fl.get("strip") == "0", str(fl))
api.stopGame(); time.sleep(0.4)
cfg["launcher"].update(timerOverlay=True, startGate=False); api.saveConfig(cfg)
procs.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5); time.sleep(0.5)
fl = overlay_flags() or {}
chk("startGate=False: kapı yok, süre hemen", "gate" not in fl and "timer:started" in names(), str(fl))
api.stopGame(); time.sleep(0.4)
cfg["launcher"].pop("startGate", None); api.saveConfig(cfg)

# geçersiz exe indeksi çökmeden hata döner
r = api.launchGame("g", 7, 5)
chk("geçersiz exe indeksi → ok:false", r.get("ok") is False, str(r))

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
