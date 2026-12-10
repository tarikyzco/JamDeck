"""Oyun penceresi açılmadan kapanırsa (çöktü / eksik DLL / anında çıktı) arayüz bunu bilmeli.

QA buldu: api game:closed {} gönderiyordu — normal "sunum bitti" ile aynı. Arayüz oyunu "sunuldu"
işaretliyor, "Sıradaki" bir sonrakine geçiyor, organizatöre hiçbir şey söylenmiyordu.
Artık game:closed {"failed": True}; kapı/şerit (overlay) kapatılır. Pencere hiç gelmeyen ama
yaşayan oyunda (zaman aşımı) kapı yine etkinleşir (timer:waiting), failed gönderilmez.
Süreçler sahte (gerçek oyun/overlay/kiosk açılmaz). Çalıştır: python tests/launch_crash_test.py"""
import os
import sys
import tempfile
import time

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_crash_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backend.api as A  # noqa: E402

assert str(A.data_dir()).startswith(os.environ["LOCALAPPDATA"])
P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
    print(("PASS" if ok else "FAIL") + f"  {name}" + (f" — {extra}" if extra else ""))


class FakeProc:
    n = 0

    def __init__(self, args, dead=False):
        FakeProc.n += 1
        self.pid = 90000 + FakeProc.n
        self.alive = not dead
        self.args = args

    def poll(self):
        return None if self.alive else 1

    def terminate(self):
        self.alive = False

    def wait(self, timeout=None):
        return 0


procs = []
MODE = {"dead": True}


def fake_popen(args, *a, **k):
    ov = isinstance(args, list) and "--overlay" in args
    p = FakeProc(args, dead=(not ov and MODE["dead"]))
    procs.append(p)
    return p


A.subprocess.Popen = fake_popen
events = []
api = A.JamDeckAPI()
api._emit = lambda e, p: events.append((e, p))
api._kill_pid = lambda pid: [p.terminate() for p in procs if p.pid == pid]
api._kiosk_engage = lambda *a, **k: None
api._proc_pids = lambda proc: [proc.pid] if proc.poll() is None else None
api._games = {"g": {"folder": ".", "candidates": [sys.executable], "name": "G", "web": False}}
cfg = api._load_config()
cfg["launcher"]["kioskLock"] = False
api.saveConfig(cfg)
A.FS.find_main_window = lambda pids, allow_dialog=False: None


def overlays():
    return [p for p in procs if isinstance(p.args, list) and "--overlay" in p.args]


# 1) anında çıkan oyun
MODE["dead"] = True
r = api.launchGame("g", 0, 1)
time.sleep(1.5)
closed = [p for e, p in events if e == "game:closed"]
chk("başlatma çağrısı ok döner (süreç başladı)", r.get("ok") is True, str(r))
chk("pencere gelmeden kapanan oyun: game:closed failed=True", closed == [{"failed": True}], str(events))
chk("kapı/şerit kapatılır", overlays() and not overlays()[-1].alive)

# 2) yaşıyor ama pencere hiç gelmiyor → zaman aşımı sonrası kapı etkin, failed YOK
events.clear()
MODE["dead"] = False
orig = api._wait_for_window
api._wait_for_window = lambda proc, timeout=60, stop_ev=None: orig(proc, timeout=1.5, stop_ev=stop_ev)
api.launchGame("g", 0, 1)
time.sleep(3)
names = [e for e, _ in events]
chk("pencere gelmeyen ama yaşayan oyun: kapı etkin (timer:waiting), failed yok",
    "timer:waiting" in names and not any(p.get("failed") for e, p in events if e == "game:closed"), str(names))
api._timer_stop.set()
for p in procs:
    p.terminate()

print(f"\n{P} passed, {F} failed")
sys.exit(1 if F else 0)
