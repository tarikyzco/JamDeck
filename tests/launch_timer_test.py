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


procs, killed, events = [], [], []


def fake_popen(*a, **k):
    p = FakeProc()
    procs.append(p)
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


def run(mode, delay, minutes, wait):
    cfg = api._load_config()
    cfg["launcher"].update(onTimeUp=mode, killDelay=delay, timerOverlay=True, kioskLock=False)
    api.saveConfig(cfg)
    procs.clear(); killed.clear(); events.clear()
    api.launchGame("g", 0, minutes)
    time.sleep(wait)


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
    chk("kiosk: oyun sırasında kilit açık", api._kiosk is not None and api._kiosk.active)
    time.sleep(3)
    chk("kiosk: oyun kapanınca kilit kalktı", api._kiosk is None)

# geçersiz exe indeksi çökmeden hata döner
r = api.launchGame("g", 7, 5)
chk("geçersiz exe indeksi → ok:false", r.get("ok") is False, str(r))

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
