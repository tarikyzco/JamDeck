# -*- coding: utf-8 -*-
"""Karar 8: itch.io API anahtarı komut satırında DEĞİL. startDownload itch-dl alt sürecini anahtarsız
komut satırıyla başlatır; anahtar yalnız o alt sürecin ortamında (JAMDECK_ITCH_KEY) gider, main.py
"__itch-dl__" girişi onu ortamdan alıp itch-dl'a iletir. Anahtar app.log'a, konsol satırlarına, hata
metnine, traceback'e yazılmaz. AĞ YOK: sahte süreç (tests/itch_listing_test.py deseni) + itch-dl'ın
kendisi yerine sahte cli.run. Gerçek anahtar kullanılmaz; sahte dize.
Çalıştır: python tests/itch_key_env_test.py
"""
import io
import os
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="jd_keyenv_")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "localappdata")
sys.path.insert(0, ROOT)
import backend.api as A  # noqa: E402
from backend.api import JamDeckAPI  # noqa: E402

assert str(A.DATA_DIR).startswith(TMP), A.DATA_DIR
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

P = F = 0
KEY = "DUMMYKEY-zz-not-a-real-itch-key-0123456789"
ENV = getattr(A, "ITCH_KEY_ENV", "JAMDECK_ITCH_KEY")


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:300]) if (extra != "" and not ok) else ""))


class FakeProc:
    def __init__(self, lines, rc=0):
        self._lines, self._rc = lines, rc
        self.returncode = None

    @property
    def stdout(self):
        return iter(self._lines)

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = self._rc
        return self._rc

    def terminate(self):
        self.returncode = -1


games_dir = os.path.join(TMP, "games")
assert games_dir.startswith(tempfile.gettempdir())
spawned = []
real_popen = A.subprocess.Popen


def make_api():
    api = JamDeckAPI()
    api._load_config = lambda: {"paths": {"gamesDir": games_dir}}
    api.organizeFiles = lambda: None
    api._events = []
    api._emit = lambda ev, p: api._events.append((ev, p))
    return api


def wait_done(api, t=5.0):
    end = time.time() + t
    while time.time() < end:
        for ev, p in api._events:
            if ev == "download:done":
                return p
        time.sleep(0.02)
    return None


def use_fake(lines, rc=0):
    def fake(cmd, **kw):
        spawned.append((cmd, kw))
        return FakeProc(lines, rc)
    A.subprocess.Popen = fake


try:
    # 1) komut satırı anahtarsız; anahtar alt sürecin ortamında
    use_fake(["INFO:root:Will process 1 URL(s) after filtering and deduplication.\n"], rc=0)
    api = make_api()
    api.startDownload("https://itch.io/jam/brackeys-12", KEY)
    d = wait_done(api)
    cmd, kw = spawned[-1]
    flat = " ".join(map(str, cmd))
    chk("itch-dl başlatıldı", d is not None and d.get("ok") is True, str(d))
    chk("komut satırında anahtar YOK", KEY not in flat, flat)
    chk("komut satırında --api-key bayrağı YOK", "--api-key" not in cmd, flat)
    env = kw.get("env") or {}
    chk("anahtar yalnız alt sürecin ortamında", env.get(ENV) == KEY, sorted(env)[:5])
    chk("ana sürecin ortamına yazılmadı", os.environ.get(ENV) is None)
    chk("ortam geri kalanı korunur (PATH vb.)", bool(env.get("PATH") or env.get("Path")))

    # 2) itch-dl çıktısı/hatası anahtarı içerse bile konsola / hata metnine / app.log'a gitmez
    spawned.clear()
    use_fake([
        "INFO:root:Will process 1 URL(s) after filtering and deduplication.\n",
        "Traceback (most recent call last):\n",
        '  File "x.py", line 1, in <module>\n',
        f"    client.get('/profile', headers={{'Authorization': '{KEY}'}})\n",
        f"requests.exceptions.HTTPError: 401 Client Error for url https://api.itch.io/profile?api_key={KEY}\n",
    ], rc=1)
    api = make_api()
    api.startDownload("https://itch.io/jam/brackeys-12", KEY)
    d = wait_done(api)
    shown = repr(api._events)
    chk("arayüze giden olaylarda anahtar yok", KEY not in shown, shown[-300:])
    logp = os.path.join(str(A.DATA_DIR), "app.log")
    log = open(logp, encoding="utf-8").read() if os.path.exists(logp) else ""
    chk("app.log'a traceback yazıldı ama anahtarsız", "Traceback" in log and KEY not in log, log[-300:])

    # 3) Popen istisnası (str(e) anahtarı içerse bile) arayüze anahtarsız gider
    def boom(cmd, **kw):
        raise OSError("cannot start " + " ".join(map(str, cmd)) + " " + str((kw.get("env") or {}).get(ENV)))
    A.subprocess.Popen = boom
    api = make_api()
    api.startDownload("https://itch.io/jam/brackeys-12", KEY)
    d = wait_done(api)
    chk("Popen hatası metninde anahtar yok", KEY not in repr(api._events), repr(api._events)[-300:])
finally:
    A.subprocess.Popen = real_popen

# 4) main.py "__itch-dl__": anahtar ortamdan itch-dl'a ulaşır, ortamdan silinir, konsola yazılmaz
probe = os.path.join(TMP, "probe")
os.makedirs(probe)
with open(os.path.join(probe, "sitecustomize.py"), "w", encoding="utf-8") as f:
    f.write(
        "import sys, os, json\n"
        "import itch_dl.cli as c\n"
        "def fake_run():\n"
        "    out = {'argv': sys.argv[1:], 'env_left': os.environ.get(%r)}\n"
        "    import argparse\n"
        "    ns = c.parse_args()\n"
        "    out['parsed_key'] = getattr(ns, 'api_key', None)\n"
        "    open(os.environ['JD_PROBE_OUT'], 'w', encoding='utf-8').write(json.dumps(out))\n"
        "    print('itch-dl fake ran')\n"
        "    return 0\n"
        "c.run = fake_run\n" % ENV)
probe_out = os.path.join(TMP, "probe_out.json")
env = {**os.environ, ENV: KEY, "PYTHONPATH": probe, "JD_PROBE_OUT": probe_out, "PYTHONIOENCODING": "utf-8"}
r = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "__itch-dl__", "https://itch.io/jam/brackeys-12"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env=env, cwd=TMP)
import json  # noqa: E402
got = json.load(open(probe_out, encoding="utf-8")) if os.path.exists(probe_out) else {}
chk("main.py: itch-dl çalıştı", r.returncode == 0 and got, (r.returncode, r.stdout[-200:], r.stderr[-300:]))
chk("main.py: anahtar itch-dl ayarına ulaştı (api_key)", got.get("parsed_key") == KEY, got)
chk("main.py: anahtar itch-dl çalışırken ortamdan silinmiş", got.get("env_left") is None, got)
chk("main.py: konsol çıktısında anahtar yok", KEY not in (r.stdout or "") + (r.stderr or ""))

# 5) main.py: ortamda anahtar yokken eski "--api-key" çağrısı hâlâ çalışır (geri uyum)
os.remove(probe_out)
env2 = {k: v for k, v in env.items() if k != ENV}
r = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "__itch-dl__", "https://itch.io/jam/x", "--api-key", "DUMMY2"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env=env2, cwd=TMP)
got = json.load(open(probe_out, encoding="utf-8")) if os.path.exists(probe_out) else {}
chk("main.py: eski --api-key çağrısı da çalışır", got.get("parsed_key") == "DUMMY2", got)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
