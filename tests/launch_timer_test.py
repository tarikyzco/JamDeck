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


def _is_overlay(args):
    return isinstance(args, list) and "--overlay" in args


def G(i):
    """i. oyun süreci (Popen sırasından bağımsız: kapı artık oyundan ÖNCE başlatılıyor)."""
    return [p for p, a in zip(procs, popen_args) if not _is_overlay(a)][i]


def O(i):
    """i. overlay (kapı/şerit) süreci."""
    return [p for p, a in zip(procs, popen_args) if _is_overlay(a)][i]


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
game, ov = G(0), O(0)
chk("kill: oyun kapatıldı", game.pid in killed)
chk("kill: overlay kapandı", not ov.alive)
tu = [p for e, p in events if e == "timer:timesup"]
chk("kill: timesup mod+gecikme taşır", tu == [{"mode": "kill", "delay": 1}], str(tu))

# warn: oyun AÇIK kalır
run("warn", 1, 1 / 60, 2.5)
chk("warn: oyun kapatılmadı", G(0).alive and G(0).pid not in killed)
api.stopGame(); time.sleep(1.2)

# return: oyun açık kalır
run("return", 1, 1 / 60, 2.5)
chk("return: oyun kapatılmadı", G(0).alive and G(0).pid not in killed)
api.stopGame(); time.sleep(1.2)

# art arda başlatma: eski oyunun ölümü YENİ oyunun overlay'ini kapatmamalı
run("kill", 5, 5, 0.5)
api.launchGame("g", 0, 5)
time.sleep(2.5)
chk("yeniden başlatma: eski oyun kapatıldı", G(0).pid in killed)
chk("yeniden başlatma: yeni overlay AÇIK", O(1).alive)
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
chk("kapı: oyun hâlâ açık", G(0).alive)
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
chk("kapı: süre bitince oyun kapatıldı", G(0).pid in killed)
chk("kapı: bekleme kapandıktan sonra temiz", api._gate is None)

# 3) kapı beklerken oyun kapanır → game:closed, overlay kapanır, kapı temizlenir
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)
press_wait = time.time() + 3
while api._gate is None and time.time() < press_wait:
    time.sleep(0.02)
gdir = (overlay_flags() or {}).get("gate")
G(0).alive = False              # oyun çöktü
time.sleep(0.6)
chk("kapı beklerken oyun kapandı: game:closed", "game:closed" in names(), str(names()))
chk("kapı beklerken oyun kapandı: overlay kapandı", not O(0).alive)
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
ov2 = O(0)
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

# ---- HIZ: kapı oyun yüklenirken açılır ----
cfg = api._load_config(); cfg["launcher"].update(onTimeUp="kill", killDelay=0, timerOverlay=True, kioskLock=False)
api.saveConfig(cfg)
loading = {"release": None}


def slow_wait(proc, timeout=60, stop_ev=None):
    """Oyun yükleniyor: pencere 'release' set edilene ya da bekleme kesilene dek gelmez."""
    ev = threading.Event()
    loading["release"] = ev
    while not ev.is_set():
        if stop_ev is not None and stop_ev.is_set():
            return False
        time.sleep(0.02)
    api._game_hwnd = 4242
    return True


import threading  # noqa: E402
api._wait_for_window = slow_wait
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)
fl = overlay_flags() or {}
gdir = fl.get("gate")
chk("hız: kapı oyundan ÖNCE başlatıldı (yükleniyor metniyle)", _is_overlay(popen_args[0]) and fl.get("gate-wait"),
    str(popen_args[:2]))
time.sleep(0.3)
chk("hız: yüklenirken game:loading var, timer:waiting yok", "game:loading" in names() and "timer:waiting" not in names(),
    str(names()))
chk("hız: yüklenirken startTimer reddedilir (yükleme süreden yemez)", api.startTimer().get("ok") is False)
chk("hız: ready henüz yok", not os.path.exists(os.path.join(gdir, "ready")))
loading["release"].set()
time.sleep(0.3)
rd = open(os.path.join(gdir, "ready"), encoding="utf-8").read() if os.path.exists(os.path.join(gdir, "ready")) else None
chk("hız: pencere gelince ready (pencere tutamacıyla) + timer:waiting", rd == "4242" and "timer:waiting" in names(),
    f"{rd!r} {names()}")
chk("hız: zamanlama aşamaları kaydedildi", [n for n, _ in api._last_launch_timing][:4]
    == ["prev_closed", "overlay_spawned", "game_spawned", "window"], str(api._last_launch_timing))
api.stopGame(); time.sleep(0.4)

# yüklenirken kapıda Esc (cancel) → oyun kapatılır, kapı + kiosk temizlenir
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)
gdir = (overlay_flags() or {}).get("gate")
time.sleep(0.2)
open(os.path.join(gdir, "cancel"), "w").close()
time.sleep(0.6)
closed = [p for e, p in events if e == "game:closed"]
chk("iptal: oyun kapatıldı", G(0).pid in killed)
chk("iptal: game:closed cancelled", closed == [{"cancelled": True}], str(closed))
chk("iptal: overlay kapandı + kapı dizini silindi", not O(0).alive and not os.path.isdir(gdir))
chk("iptal: süre başlamadı", "timer:started" not in names() and api._gate is None)

# yüklenirken Durdur → bekleme kesilir, hiçbir şey sahipsiz kalmaz
procs.clear(); killed.clear(); events.clear(); popen_args.clear()
api.launchGame("g", 0, 5)
gdir = (overlay_flags() or {}).get("gate")
time.sleep(0.2)
api.stopGame(); time.sleep(0.5)
chk("yüklenirken durdur: overlay kapandı + kapı dizini silindi", not O(0).alive and not os.path.isdir(gdir))

# oyun süreci başlatılamazsa önceden açılan kapı sahipsiz kalmaz
real_fake = A.subprocess.Popen


def failing_popen(*a, **k):
    if not _is_overlay(a[0] if a else k.get("args")):
        raise OSError("başlatılamadı")
    return real_fake(*a, **k)


A.subprocess.Popen = failing_popen
procs.clear(); events.clear(); popen_args.clear()
r = api.launchGame("g", 0, 5)
gdir = (overlay_flags() or {}).get("gate")
chk("Popen hatası: ok:false", r.get("ok") is False, str(r))
chk("Popen hatası: kapı kapandı + dizin silindi", procs and not O(0).alive and not os.path.isdir(gdir or "x"))
A.subprocess.Popen = real_fake
api._wait_for_window = lambda proc, timeout=60, stop_ev=None: True

# kapanış sırası: önce süreç (tarayıcı) öldürülür, SONRA web sunucusu/profil silinir — canlı Chromium
# profili silinemiyor (temp'te jamdeck_web_* birikiyordu) ve kapanış 1.5–4 sn gecikiyordu (paket duman testi)
order = []
_sws = api._stop_web_server
api._kill_pid = lambda pid: (order.append("kill"), fake_kill(pid))
api._stop_web_server = lambda server=None: (order.append("web"), _sws(server))[1]
for name, fn in (("stopGame", api.stopGame), ("launchGame", lambda: api.launchGame("g", 0, 5)),
                 ("launchManual", lambda: api.launchManual("g", 5))):
    p_old = FakeProc()
    api._active_process = p_old
    order.clear()
    fn()
    chk(f"kapanış sırası ({name}): süreç önce, web sunucusu sonra", order[:2] == ["kill", "web"], str(order))
    api.stopGame(); time.sleep(0.3)
api._kill_pid = fake_kill
api._stop_web_server = _sws

# profil dizini kilitliyken (canlı tarayıcı) silme yarım kalırsa arka planda tekrar denenir
import tempfile as _tf
pdir = _tf.mkdtemp(prefix="jd_profile_test_")
lock_path = os.path.join(pdir, "Default", "lock.db")
os.makedirs(os.path.dirname(lock_path))
held = open(lock_path, "w")            # Windows: açık dosya silinemez (Chromium kilidi taklidi)
A._remove_dir_eventually(pdir, tries=20, interval=0.1)
still = os.path.isdir(pdir)
held.close()
deadline = time.time() + 3
while os.path.isdir(pdir) and time.time() < deadline:
    time.sleep(0.05)
chk("kilitli profil: ilk denemede kaldı, kilit kalkınca arka planda silindi",
    (still or sys.platform != "win32") and not os.path.isdir(pdir), f"still={still} exists={os.path.isdir(pdir)}")

# geçersiz exe indeksi çökmeden hata döner
r = api.launchGame("g", 7, 5)
chk("geçersiz exe indeksi → ok:false", r.get("ok") is False, str(r))

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
