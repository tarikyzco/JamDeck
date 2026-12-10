"""Oyunları tam ekrana zorlama: motor tespiti + bayraklar + Win32 kenarlıksız zorlama + api ayarı.

Sahte "oyunlar" küçük tkinter pencereleridir (kenarlıklı 640x400 / zaten tam ekran / büyütülmüş /
açılışta kendini geri boyutlayan). Her biri en geç 20 sn'de kendini kapatır; test sonunda hepsi
öldürülür. Çalıştır: python tests/fullscreen_test.py"""
import os
import struct
import subprocess
import sys
import tempfile
import time

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_fs_")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from backend import fullscreen as FS  # noqa: E402
from backend import organize as ORG  # noqa: E402

P = F = 0
SPAWNED = []


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
        print(f"PASS  {name}" + (f" — {extra}" if extra else ""))
    else:
        F += 1
        print(f"FAIL  {name}" + (f" — {extra}" if extra else ""))


def touch(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def pck_header(major, minor, patch, fmt=3):
    return b"GDPC" + struct.pack("<4I", fmt, major, minor, patch) + b"\0" * 64


# ---------------------------------------------------------------- 1) motor tespiti + bayraklar
def check_engines():
    d = tempfile.mkdtemp(prefix="jd_eng_")
    # Unity: Oyun.exe + Oyun_Data/
    touch(os.path.join(d, "u", "Oyun.exe"), b"MZ" + b"\0" * 64)
    os.makedirs(os.path.join(d, "u", "Oyun_Data"))
    # Godot 3: yan .pck
    touch(os.path.join(d, "g3", "Game.exe"), b"MZ" + b"\0" * 64)
    touch(os.path.join(d, "g3", "Game.pck"), pck_header(3, 5, 3, fmt=1))
    # Godot 4: gömülü pck (exe sonu = u64 boy + "GDPC")
    body = pck_header(4, 3, 0, fmt=2)
    touch(os.path.join(d, "g4", "Jam.exe"), b"MZ" + b"\0" * 200 + body + struct.pack("<Q", len(body)) + b"GDPC")
    # Godot konsol sarmalayıcısı yan pck'yı bulur
    touch(os.path.join(d, "g3", "Game.console.exe"), b"MZ" + b"\0" * 64)
    # Unreal paket kökü: Ayaz.exe + Engine/ + Ayaz/Binaries/Win64/Ayaz-Win64-Shipping.exe
    touch(os.path.join(d, "ue", "Ayaz.exe"), b"MZ" + b"\0" * 64)
    os.makedirs(os.path.join(d, "ue", "Engine", "Binaries"))
    touch(os.path.join(d, "ue", "Ayaz", "Binaries", "Win64", "Ayaz-Win64-Shipping.exe"), b"MZ" + b"\0" * 64)
    # GameMaker: data.win
    touch(os.path.join(d, "gm", "Gm.exe"), b"MZ" + b"\0" * 64)
    touch(os.path.join(d, "gm", "data.win"))
    # bilinmeyen
    touch(os.path.join(d, "o", "Other.exe"), b"MZ" + b"\0" * 64)

    E = FS.engine_of_launcher
    chk("motor: Unity (Oyun_Data)", E(os.path.join(d, "u", "Oyun.exe")) == ("unity", None))
    chk("motor: Godot 3 yan .pck + sürüm", E(os.path.join(d, "g3", "Game.exe")) == ("godot", (3, 5, 3)),
        str(E(os.path.join(d, "g3", "Game.exe"))))
    chk("motor: Godot 4 gömülü pck + sürüm", E(os.path.join(d, "g4", "Jam.exe")) == ("godot", (4, 3, 0)),
        str(E(os.path.join(d, "g4", "Jam.exe"))))
    chk("motor: Godot .console.exe sarmalayıcısı", E(os.path.join(d, "g3", "Game.console.exe"))[0] == "godot")
    chk("motor: Unreal paket kökü", E(os.path.join(d, "ue", "Ayaz.exe")) == ("unreal", None))
    chk("motor: Unreal -Shipping.exe",
        E(os.path.join(d, "ue", "Ayaz", "Binaries", "Win64", "Ayaz-Win64-Shipping.exe"))[0] == "unreal")
    chk("motor: GameMaker", E(os.path.join(d, "gm", "Gm.exe"))[0] == "gamemaker")
    chk("motor: bilinmeyen → other", E(os.path.join(d, "o", "Other.exe")) == ("other", None))
    chk("motor: .jar/.bat → other (bayrak yok)", E("x.jar")[0] == "other" and E("run.bat")[0] == "other")

    A = FS.fullscreen_args
    chk("bayrak: Godot --fullscreen (3 ve 4)", A("godot", (3, 5, 3)) == ["--fullscreen"] == A("godot", (4, 3, 0)))
    chk("bayrak: Unity kenarlıksız tam ekran",
        A("unity") == ["-screen-fullscreen", "1", "-window-mode", "borderless"])
    chk("bayrak: Unreal/GameMaker/diğer yok", A("unreal") == A("gamemaker") == A("other") == [])

    # klasör taraması (organize.detect_engine) gömülü pck'yı ve Unreal kökünü artık tanır
    chk("detect_engine: Godot 4 gömülü pck", ORG.detect_engine(os.path.join(d, "g4")) == "godot")
    chk("detect_engine: Unreal paket kökü", ORG.detect_engine(os.path.join(d, "ue")) == "unreal")
    chk("detect_engine: Unity", ORG.detect_engine(os.path.join(d, "u")) == "unity")
    chk("detect_engine: bilinmeyen", ORG.detect_engine(os.path.join(d, "o")) == "other")


# ---------------------------------------------------------------- 2) Win32 zorlama (sahte pencereler)
FAKE_GAME = r"""
import sys, ctypes, tkinter as tk
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)     # Unity/Godot gibi monitör-başı DPI farkında
except Exception:
    pass
mode = sys.argv[1]
r = tk.Tk(); r.title("JamDeck FS test"); r.configure(bg="#2a6")
tk.Label(r, text="SAHTE OYUN " + mode, font=("Segoe UI", 28), bg="#2a6").pack(expand=True)
if mode == "full":       # oyunun kendi kenarlıksız tam ekranı: WS_POPUP, monitör boyu (araç penceresi DEĞİL)
    r.geometry("640x400+120+120"); r.update()
    hw = int(r.wm_frame(), 16)
    ctypes.windll.user32.SetWindowLongW(hw, -16, 0x96000000)   # WS_POPUP|WS_VISIBLE|WS_CLIPSIBLINGS
    ctypes.windll.user32.SetWindowPos(hw, 0, 0, 0, ctypes.windll.user32.GetSystemMetrics(0),
                                      ctypes.windll.user32.GetSystemMetrics(1), 0x20 | 0x4 | 0x10)
elif mode == "max":
    r.geometry("640x400+120+120"); r.state("zoomed")
else:
    r.geometry("640x400+120+120")
if mode == "snap":       # Godot gibi: açılıştan ~1.2 sn sonra kendi ayarını uygular (pencereyi geri boyutlar)
    def snap():
        ctypes.windll.user32.SetWindowLongW(int(r.wm_frame(), 16), -16, 0x16CF0000)   # WS_OVERLAPPEDWINDOW|VISIBLE
        r.geometry("640x400+120+120")
    r.after(1200, snap)
r.after(20000, r.destroy)
r.mainloop()
"""


def spawn_game(mode):
    p = subprocess.Popen([sys.executable, "-c", FAKE_GAME, mode])
    SPAWNED.append(p)
    end = time.time() + 15
    while time.time() < end:
        h = FS.find_main_window({p.pid})
        if h:
            return p, h
        time.sleep(0.05)
    return p, None


def state(hwnd):
    with FS._PerMonitorDpi():
        u = FS._u32()
        return {"style": u.GetWindowLongPtrW(hwnd, FS.GWL_STYLE), "rect": FS._rect(hwnd),
                "client": FS._client_screen_rect(hwnd), "mon": FS.monitor_rect(hwnd)}


def visible_windows(pid):
    """pid'in görünür üst düzey pencereleri (araç pencereleri dâhil: kapı tk overrideredirect'tir)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    out = []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        if u.IsWindowVisible(h):
            q = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(q))
            if q.value == pid:
                out.append(h)
        return True
    u.EnumWindows(PROC(cb), 0)
    return out


def kill(p):
    if p.poll() is None:
        p.kill()
    p.wait()


def check_force():
    if sys.platform != "win32":
        print("SKIP  Win32 zorlama (Windows değil)")
        return
    # a) küçük, kenarlıklı pencere → monitörü kaplar, kenarlıksız
    p, h = spawn_game("small")
    chk("sahte oyun penceresi bulundu", bool(h))
    if h:
        before = state(h)
        chk("önce: kaplamıyor + başlıklı", not FS._covers(before["client"], before["mon"])
            and before["style"] & FS.WS_CAPTION == FS.WS_CAPTION, str(before))
        r = FS.force_borderless(h)
        time.sleep(0.3)
        after = state(h)
        chk("zorlama: forced", r == "forced", r)
        chk("zorlama: istemci alanı monitörü tam kaplıyor", after["client"] == after["mon"], str(after))
        chk("zorlama: başlık/çerçeve yok", not (after["style"] & (FS.WS_CAPTION | FS.WS_THICKFRAME)),
            hex(after["style"]))
        chk("zorlama: ikinci deneme dokunmaz (covered)", FS.force_borderless(h) == "covered")
    kill(p)

    # b) zaten tam ekran (kenarlıksız, monitör boyu) → DOKUNULMAZ
    p, h = spawn_game("full")
    if h:
        time.sleep(0.3)
        before = state(h)
        r = FS.force_borderless(h)
        after = state(h)
        chk("tam ekran pencereye dokunulmadı", r == "covered" and before == after, f"{r} {before} {after}")
    else:
        chk("tam ekran sahte oyun bulundu", False)
    kill(p)

    # c) büyütülmüş (başlıklı, görev çubuğu görünür) → zorlanır
    p, h = spawn_game("max")
    if h:
        time.sleep(0.4)
        r = FS.force_borderless(h)
        time.sleep(0.3)
        after = state(h)
        chk("büyütülmüş pencere: zorlandı ve kaplıyor", r == "forced" and after["client"] == after["mon"],
            f"{r} {after}")
    else:
        chk("büyütülmüş sahte oyun bulundu", False)
    kill(p)

    # d) oyun açılışta pencereyi geri boyutlar → enforce yeniden denetleyip yine zorlar
    p, h = spawn_game("snap")
    if h:
        res = FS.enforce(lambda: FS.find_main_window({p.pid}), lambda: p.poll() is not None,
                         checks=(0.0, 0.6, 1.8, 2.6))
        after = state(h)
        chk("geri boyutlayan oyun: yeniden zorlandı", res.count("forced") >= 2 and after["client"] == after["mon"],
            f"{res} {after}")
    else:
        chk("geri boyutlayan sahte oyun bulundu", False)
    kill(p)

    # e) durdurma: should_stop hemen True → hiçbir şey yapmaz
    chk("enforce: durdurulunca hemen çıkar", FS.enforce(lambda: 1, lambda: True) == [])
    chk("pencere yoksa skip", FS.enforce(lambda: None, lambda: False, checks=(0.0,)) == ["skip:no-window"])


# ---------------------------------------------------------------- 3) api: ayar + bayrakların komuta eklenmesi
def check_api():
    import backend.api as A
    cmds = []

    class FakeProc:
        n = 100000

        def __init__(self):
            FakeProc.n += 1
            self.pid = FakeProc.n
            self.alive = True

        def poll(self):
            return None if self.alive else 0

        def terminate(self):
            self.alive = False

    real_popen = A.subprocess.Popen

    def fake_popen(args, **kw):
        cmds.append(list(args))
        return FakeProc()

    A.subprocess.Popen = fake_popen
    try:
        api = A.JamDeckAPI()
        api._emit = lambda e, p: None
        api._wait_for_window = lambda proc, timeout=60, stop_ev=None: True
        api._kill_pid = lambda pid: None
        d = tempfile.mkdtemp(prefix="jd_fsapi_")
        uexe = os.path.join(d, "u", "Oyun.exe")
        touch(uexe, b"MZ")
        os.makedirs(os.path.join(d, "u", "Oyun_Data"))
        gexe = os.path.join(d, "g", "Jam.exe")
        body = pck_header(4, 4, 1)
        touch(gexe, b"MZ" + b"\0" * 100 + body + struct.pack("<Q", len(body)) + b"GDPC")
        api._games = {"u": {"folder": os.path.dirname(uexe), "candidates": [uexe], "name": "U", "web": False},
                      "g": {"folder": os.path.dirname(gexe), "candidates": [gexe], "name": "G", "web": False}}
        cfg = api._load_config()
        chk("varsayılan: launcher.forceFullscreen açık", cfg["launcher"].get("forceFullscreen") is True)
        cfg["launcher"].update(kioskLock=False, timerOverlay=False, startGate=False)
        api.saveConfig(cfg)

        def game_cmd(gid):
            cmds.clear()
            api.launchGame(gid, 0, 5)
            time.sleep(0.2)
            api.stopGame()
            return next((c for c in cmds if "--overlay" not in c), None)

        chk("Unity başlatma: kenarlıksız tam ekran bayrakları",
            game_cmd("u") == [uexe, "-screen-fullscreen", "1", "-window-mode", "borderless"], str(cmds))
        chk("Godot başlatma: --fullscreen", game_cmd("g") == [gexe, "--fullscreen"], str(cmds))

        r = api.setGameOption("g", "noForceFullscreen", True)
        chk("setGameOption ok", r.get("ok") is True, str(r))
        chk("getGameOptions okunur", api.getGameOptions("g") == {"noForceFullscreen": True})
        chk("oyun bazında kapalı → bayrak yok", game_cmd("g") == [gexe], str(cmds))
        chk("diğer oyun etkilenmez", api._force_fullscreen_for("u") is True)
        api.setGameOption("g", "noForceFullscreen", False)
        chk("tekrar açılınca kayıt temizlenir", "g" not in api._load_overrides()
            and api.getGameOptions("g") == {"noForceFullscreen": False})
        chk("bilinmeyen seçenek reddedilir", api.setGameOption("g", "rm -rf", True).get("ok") is False)

        cfg = api._load_config()
        cfg["launcher"]["forceFullscreen"] = False
        api.saveConfig(cfg)
        chk("genel ayar kapalı → bayrak yok", game_cmd("u") == [uexe], str(cmds))
        cfg["launcher"]["forceFullscreen"] = True
        api.saveConfig(cfg)
    finally:
        A.subprocess.Popen = real_popen


# ---------------------------------------------------------------- 4) uçtan uca: gerçek pencere + gerçek kapı
def check_end_to_end():
    """launchGame → kapı (overlay alt süreci) oyunla aynı anda görünür; oyun penceresi gelince kapı
    hazır olur; küçük pencere monitörü kaplayacak şekilde zorlanır; durdurunca HİÇBİR süreç kalmaz."""
    if sys.platform != "win32":
        return
    import backend.api as A
    import psutil
    api = A.JamDeckAPI()
    events = []
    api._emit = lambda e, p: events.append(e)
    sys.argv = [os.path.join(ROOT, "main.py")]          # overlay alt süreci: python main.py --overlay
    real_cmd = A.ORG.launch_command
    A.ORG.launch_command = lambda path, runtimes=None: [sys.executable, "-c", FAKE_GAME, "snap"]
    try:
        api._games = {"e": {"folder": ROOT, "candidates": [os.path.join(ROOT, "fake.exe")], "name": "Uçtan Uca",
                            "web": False}}
        cfg = api._load_config()
        cfg["launcher"].update(kioskLock=False, timerOverlay=True, startGate=True, forceFullscreen=True)
        api.saveConfig(cfg)
        t = time.perf_counter()
        api.launchGame("e", 0, 5)
        game, ov = api._active_process, api._active_overlay
        SPAWNED.extend([game, ov])
        t_gate = t_ready = None
        end = time.perf_counter() + 20
        while time.perf_counter() < end and (t_gate is None or t_ready is None):
            if t_gate is None and visible_windows(ov.pid):
                t_gate = time.perf_counter() - t
            if t_ready is None and "timer:waiting" in events:
                t_ready = time.perf_counter() - t
            time.sleep(0.01)
        chk("uçtan uca: kapı oyun yüklenirken göründü", t_gate is not None and t_gate < 5, f"{t_gate}")
        chk("uçtan uca: oyun penceresi gelince kapı hazır (timer:waiting)", t_ready is not None, f"{t_ready}")
        chk("uçtan uca: game:loading olayı", "game:loading" in events, str(events))
        time.sleep(3.5)                                   # enforce: açılış geri boyutlamasından sonra yine zorlar
        pids = api._proc_pids(game) or {game.pid}
        h = FS.find_main_window(pids)
        st = state(h) if h else {"pids": pids, "poll": game.poll(), "cands": FS.window_candidates(pids)}
        chk("uçtan uca: oyun monitörü kaplıyor (zorlandı)", bool(st) and st.get("mon") is not None
            and st.get("client") == st.get("mon"), str(st))
        chk("uçtan uca: başlatma zamanlaması kaydedildi", any(n == "gate_ready" for n, _ in
                                                               getattr(api, "_last_launch_timing", [])),
            str(getattr(api, "_last_launch_timing", None)))
        print("      zamanlama:", getattr(api, "_last_launch_timing", None),
              "fs:", getattr(api, "_last_fullscreen", None))
        api.stopGame()
        time.sleep(1.0)
        alive = [p.pid for p in (game, ov) if p.poll() is None]
        chk("uçtan uca: durdurunca oyun + kapı kapandı", not alive, str(alive))
        chk("uçtan uca: sahipsiz alt süreç yok", not psutil.Process().children(recursive=True)
            or all(c.pid not in (game.pid, ov.pid) for c in psutil.Process().children(recursive=True)))
    finally:
        A.ORG.launch_command = real_cmd


def main():
    check_engines()
    check_force()
    check_api()
    check_end_to_end()
    print(f"\n{P}/{P + F} passed")
    return 1 if F else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        for p in SPAWNED:
            try:
                if p is not None and p.poll() is None:
                    p.kill()
            except Exception:
                pass
    sys.exit(rc)
