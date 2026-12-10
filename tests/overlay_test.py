"""Sayaç overlay'i sahipsiz / kapatılamaz kalmamalı.

Çalıştır: python tests/overlay_test.py
Derlenmiş exe ile: JAMDECK_EXE=dist/JamDeck/JamDeck.exe python tests/overlay_test.py
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = os.environ.get("JAMDECK_EXE")
BASE = [EXE] if EXE else [sys.executable, str(ROOT / "main.py")]
if not EXE:
    os.environ.setdefault("TCL_LIBRARY", str(Path(sys.base_prefix, "tcl", "tcl8.6")))
    os.environ.setdefault("TK_LIBRARY", str(Path(sys.base_prefix, "tcl", "tk8.6")))
u32 = ctypes.windll.user32
fails = []


def step(name, ok, extra=""):
    print(("PASS  " if ok else "FAIL  ") + name, extra, flush=True)
    if not ok:
        fails.append(name)


def find_windows(pid):
    import psutil
    try:
        p = psutil.Process(pid)
        pids = {pid} | {c.pid for c in p.children(recursive=True)}
    except psutil.NoSuchProcess:
        return []
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(owner))
        if owner.value in pids and u32.IsWindowVisible(h):
            r = wintypes.RECT()
            u32.GetWindowRect(h, ctypes.byref(r))
            out.append((h, r.right - r.left))
        return True
    u32.EnumWindows(cb, 0)
    return out


def wait(cond, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


def start(minutes, pid):
    return spawn(BASE + ["--overlay", str(minutes), "#00f2ff", str(pid)])


def post(p, *messages):
    """Mesajları overlay'in tüm (alt) pencerelerine yolla."""
    for h, _ in find_windows(p.pid):
        targets = [h]

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cb(c, _):
            targets.append(c)
            return True
        u32.EnumChildWindows(h, cb, 0)
        for c in targets:
            for m in messages:
                u32.PostMessageW(c, *m)


CLICK = ((0x0201, 1, 0x00050005), (0x0202, 0, 0x00050005))
SRC_ENV = dict(os.environ,
               TCL_LIBRARY=str(Path(sys.base_prefix, "tcl", "tcl8.6")),
               TK_LIBRARY=str(Path(sys.base_prefix, "tcl", "tk8.6")))
INPROC = """
import sys, tkinter as tk
from backend import overlay
ev, early = sys.argv[1], sys.argv[2] == "1"
class Root(tk.Tk):
    def __init__(self):
        super().__init__()
        self.after(1500 if early else 4000, self.fire)
    def fire(self):
        w = self  # en içteki etiket: gerçek tıklama da oraya düşer
        while "Button" in ev and w.winfo_children():
            w = w.winfo_children()[0]
        if "Escape" in ev:
            self.focus_force()
        w.event_generate(ev)
tk.Tk = Root
overlay.TIMEUP_AUTOCLOSE_SEC = 60  # kapanış yalnız girdiden gelsin
overlay.run_overlay("5" if early else "0.03", "#00f2ff")
"""


def check_argv():
    """Komut satırı biçimi: adlı bayraklar + eski konumsal biçim (saf fonksiyon, pencere yok)."""
    sys.path.insert(0, str(ROOT))
    from backend.overlay import overlay_argv, parse_overlay_argv
    a = overlay_argv(2.5, "#ff5a1f", 99, "-Süre bitti", number="07", mode="light")
    r = parse_overlay_argv(a)
    step("adlı biçim gidiş-dönüş", r == {"minutes_str": "2.5", "accent_color": "#ff5a1f", "parent_pid": "99",
                                       "done_text": "-Süre bitti", "number": "07", "mode": "light",
                                       "gate_dir": None, "gate_label": None, "gate_title": None,
                                       "gate_dur": None, "gate_hwnd": None, "strip": True, "next_text": None,
                                       "gate_wait": None, "gate_cancel": None}, str(r))
    r = parse_overlay_argv(overlay_argv(5, "#000", 1, "Bitti", gate="C:/g", gate_wait="Oyun açılıyor…",
                                        gate_cancel="Esc — iptal"))
    step("yükleniyor kapısı bayrakları gidiş-dönüş", (r["gate_wait"], r["gate_cancel"]) == ("Oyun açılıyor…", "Esc — iptal"),
         str(r))
    r = parse_overlay_argv(overlay_argv(5, "#000", 1, "Bitti", gate="C:/t/g", gate_label="Süreyi başlat",
                                        gate_title="Oyun: -x", gate_dur="5 dk", gate_hwnd=123, strip=False))
    step("kapı bayrakları gidiş-dönüş", (r["gate_dir"], r["gate_label"], r["gate_title"], r["gate_dur"], r["gate_hwnd"], r["strip"])
         == ("C:/t/g", "Süreyi başlat", "Oyun: -x", "5 dk", "123", False), str(r))
    r = parse_overlay_argv(overlay_argv(5, "#000", 1, None, number="03"))
    step("bitti metni yokken numara kaymaz", r["number"] == "03" and r["done_text"] is None, str(r))
    r = parse_overlay_argv(["--minutes", "3", "--mode", "dark", "--bilinmeyen=1"])
    step("'--ad değer' + bilinmeyen bayrak", r["minutes_str"] == "3" and r["mode"] == "dark", str(r))
    r = parse_overlay_argv(["--mode=mor"])
    step("geçersiz mod düşer", r["mode"] is None, str(r))
    r = parse_overlay_argv(["4", "#00f2ff", "123", "Time's up"])
    step("eski konumsal biçim", (r["minutes_str"], r["parent_pid"], r["done_text"], r["number"]) == ("4", "123", "Time's up", None), str(r))
    r = parse_overlay_argv([])
    step("argümansız varsayılan", r["minutes_str"] == "5" and r["parent_pid"] is None and r["next_text"] is None, str(r))
    a = overlay_argv(5, "#000", 1, "Süre bitti", number="07", next_text="Sıradaki: 08 · -Dash")
    r = parse_overlay_argv(a)
    step("--next gidiş-dönüş (tire ile başlayan ad dahil)", "--next=Sıradaki: 08 · -Dash" in a
         and r["next_text"] == "Sıradaki: 08 · -Dash" and r["number"] == "07", str(r))
    step("--next boşsa satır yok", parse_overlay_argv(["--next="])["next_text"] is None
         and "--next" not in " ".join(overlay_argv(5, "#000", next_text="")))
    from backend.overlay import _rot
    pts = _rot([(10, 0)], 0, 0, 90)
    step("mühür döndürme: +açı ekranda saat yönünün tersine", abs(pts[0]) < 1e-9 and abs(pts[1] + 10) < 1e-9, str(pts))


STAMP_PROBE = """
import sys, json, tkinter as tk
from backend import overlay
nxt = sys.argv[1] or None
class Root(tk.Tk):
    def __init__(self):
        super().__init__()
        self.after(3500, self.probe)
    def probe(self):
        cv = [w for w in self.winfo_children() if isinstance(w, tk.Canvas)]
        out = {"canvas": bool(cv), "w": self.winfo_width(), "h": self.winfo_height(), "texts": [], "angles": []}
        try:
            out["key"] = self.attributes("-transparentcolor")
        except Exception:
            out["key"] = None
        if cv:
            for it in cv[0].find_all():
                if cv[0].type(it) == "text":
                    out["texts"].append(cv[0].itemcget(it, "text"))
                    out["angles"].append(float(cv[0].itemcget(it, "angle")))
        print(json.dumps(out), flush=True)
        self.destroy()
tk.Tk = Root
overlay.TIMEUP_AUTOCLOSE_SEC = 60
overlay.run_overlay("0.02", "#d4ee2a", done_text="Zeit abgelaufen", number="07", mode="light", next_text=nxt)
"""


def check_stamp():
    """Süre bitti: −4° eğik mühür (tuval metni 4° döndürülmüş, köşeler saydam) + isteğe bağlı sıradaki."""
    import json
    for nxt in ("Sıradaki: 08 · Kar Tanesi Protokolü", ""):
        p = spawn([sys.executable, "-c", STAMP_PROBE, nxt], cwd=ROOT, env=SRC_ENV, stdout=subprocess.PIPE, text=True,
                  encoding="utf-8")
        try:
            out, _ = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            out = ""
        try:
            r = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            r = {}
        if nxt:
            step("süre bitti: eğik mühür + sıradaki satırı", r.get("canvas") and r.get("texts") == ["Zeit abgelaufen", nxt]
                 and r.get("angles", [0])[0] == 4.0 and r.get("angles", [0, 1])[1] == 0.0 and r.get("w", 0) > 500
                 and r.get("key"), str(r))
        else:
            step("süre bitti: --next yokken satır yok", r.get("canvas") and r.get("texts") == ["Zeit abgelaufen"], str(r))


def main():
    check_argv()
    check_stamp()
    me = os.getpid()
    parent = spawn([sys.executable, "-c", "import time; time.sleep(60)"])

    p = start(5, parent.pid)
    step("sayaç penceresi açıldı", wait(lambda: find_windows(p.pid), 15))
    time.sleep(1.5)
    step("ana süreç yaşarken açık kalıyor", p.poll() is None)
    post(p, *CLICK)
    time.sleep(1)
    step("sayarken tıklama kapatmıyor", p.poll() is None)
    parent.kill()
    parent.wait()
    step("ana süreç ölünce kapanıyor", wait(lambda: p.poll() is not None, 5), p.poll())
    if p.poll() is None:
        p.kill()   # hata durumunda sahipsiz sayaç test koşucusunu asılı bırakmasın

    # yeni adlı biçim: numaralı şerit (200 px) + açık mod; ana süreç ölünce yine kapanır
    parent = spawn([sys.executable, "-c", "import time; time.sleep(60)"])
    p = spawn(BASE + ["--overlay", "--minutes=5", "--accent=#ff5a1f", f"--parent={parent.pid}",
                                 "--done=Süre bitti", "--number=04", "--mode=light"])
    step("adlı bayraklarla açıldı (numaralı şerit geniş)",
         wait(lambda: any(190 <= w <= 260 for _, w in find_windows(p.pid)), 15), str(find_windows(p.pid)))
    parent.kill()
    parent.wait()
    step("adlı biçimde ana süreç ölünce kapanıyor", wait(lambda: p.poll() is not None, 5), p.poll())
    if p.poll() is None:
        p.kill()

    p = start(0.03, me)

    def timeup():
        return wait(lambda: any(w > 500 for _, w in find_windows(p.pid)), 15)

    step("SÜRE BİTTİ göründü", timeup())
    t = time.time()
    ok = wait(lambda: p.poll() is not None, 14)
    dt = time.time() - t
    step("kendiliğinden kapandı (~8 sn)", ok and 5 < dt < 11, f"{dt:.1f}s")

    # Tk, PostMessage ile gelen girdiyi güvenilir işlemez: olayı Tk içinden üret
    for name, ev in (("tıklama", "<Button-1>"), ("Esc", "<Escape>")):
        for early in (True, False):
            p = spawn([sys.executable, "-c", INPROC, ev, str(int(early))], cwd=ROOT, env=SRC_ENV)
            closed = wait(lambda: p.poll() is not None, 6)
            if early:
                step(name + " sayarken kapatmıyor", not closed, p.poll())
            else:
                step(name + " süre bitince kapatıyor", closed and p.returncode == 0, p.poll())
            p.kill()

    check_gate()
    check_gate_loading()
    check_stacking()
    check_warmup()

    print("\nSONUÇ:", "HATA " + str(fails) if fails else "hepsi geçti")
    return 1 if fails else 0


SPAWNED = []


def spawn(args, **kw):
    p = subprocess.Popen(args, **kw)
    SPAWNED.append(p)
    return p


def gate_proc(gdir, parent_pid, strip=True, minutes=5):
    return spawn(BASE + ["--overlay", f"--minutes={minutes}", "--accent=#ff5a1f", f"--parent={parent_pid}",
                         "--done=Süre bitti", "--number=02", "--mode=dark", f"--gate={gdir}",
                         "--gate-label=Süreyi başlat", "--gate-title=Test Oyunu", "--gate-dur=5 dk",
                         f"--strip={int(strip)}"])


def check_gate():
    """Başlatma kapısı: basılmadan başlamaz; arayüz isteğiyle başlar; ebeveyn ölünce ya da
    kapı dizini silinince sahipsiz kalmaz; şeritsiz modda kapı geçilince süreç biter."""
    import shutil
    import tempfile
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]

    # 1) beklerken kendiliğinden başlamaz; start.req → started yazılır, şerit görünür
    parent = spawn(sleeper)
    gdir = tempfile.mkdtemp(prefix="jd_gate_t_")
    p = gate_proc(gdir, parent.pid)
    step("kapı: pencereleri açıldı", wait(lambda: len(find_windows(p.pid)) >= 2, 15), str(find_windows(p.pid)))
    time.sleep(2.0)
    step("kapı: basılmadan süre başlamıyor", not os.path.exists(os.path.join(gdir, "started")))
    t_req = time.time()
    with open(os.path.join(gdir, "start.req"), "w", encoding="utf-8") as f:
        f.write(repr(t_req))
    ok = wait(lambda: os.path.exists(os.path.join(gdir, "started")), 5)
    t0 = float(open(os.path.join(gdir, "started"), encoding="utf-8").read()) if ok else None
    step("kapı: arayüz isteğiyle başladı (başlama anı api'ninki)", ok and abs(t0 - t_req) < 1e-3, str(t0))
    step("kapı: kapandı, yalnız şerit kaldı",
         wait(lambda: [w for _, w in find_windows(p.pid)] and all(w <= 260 for _, w in find_windows(p.pid)), 5),
         str(find_windows(p.pid)))
    parent.kill()
    parent.wait()
    step("kapı sonrası şerit: ebeveyn ölünce kapanıyor", wait(lambda: p.poll() is not None, 5), p.poll())
    shutil.rmtree(gdir, ignore_errors=True)

    # 2) kapı beklerken ebeveyn ölürse kapı kapanır
    parent = spawn(sleeper)
    gdir = tempfile.mkdtemp(prefix="jd_gate_t_")
    p = gate_proc(gdir, parent.pid)
    wait(lambda: find_windows(p.pid), 15)
    parent.kill()
    parent.wait()
    step("kapı: beklerken ebeveyn ölünce kapanıyor", wait(lambda: p.poll() is not None, 5), p.poll())
    shutil.rmtree(gdir, ignore_errors=True)

    # 3) ebeveyn yaşıyor ama api kapı dizinini sildi (oyun kapandı / yeni oyun) → kapanır
    parent = spawn(sleeper)
    gdir = tempfile.mkdtemp(prefix="jd_gate_t_")
    p = gate_proc(gdir, parent.pid)
    wait(lambda: find_windows(p.pid), 15)
    shutil.rmtree(gdir, ignore_errors=True)
    step("kapı: dizin silinince kapanıyor", wait(lambda: p.poll() is not None, 5), p.poll())

    # 4) şerit kapalı (timerOverlay=False): kapı geçilince süreç temiz çıkar
    gdir = tempfile.mkdtemp(prefix="jd_gate_t_")
    p = gate_proc(gdir, parent.pid, strip=False)
    wait(lambda: find_windows(p.pid), 15)
    open(os.path.join(gdir, "start.req"), "w").close()
    step("şeritsiz kapı: başlayınca süreç çıkıyor",
         wait(lambda: p.poll() is not None, 6) and os.path.exists(os.path.join(gdir, "started")), p.poll())
    parent.kill()
    shutil.rmtree(gdir, ignore_errors=True)


GATE_LOADING_PROBE = """
import sys, os, tkinter as tk
from backend import overlay
gdir, mode = sys.argv[1], sys.argv[2]
class Root(tk.Tk):
    def __init__(self):
        super().__init__()
        self.after(1500, self.press)
    def tops(self):
        return [w for w in self.winfo_children() if isinstance(w, tk.Toplevel)]
    def press(self):
        for w in self.tops():                      # yüklenirken Enter: başlamamalı
            w.event_generate("<Return>")
        self.after(500, self.after_press)
    def after_press(self):
        print("early_started=" + str(os.path.exists(os.path.join(gdir, "started"))), flush=True)
        if mode == "cancel":
            self.tops()[0].event_generate("<Escape>")
        else:
            with open(os.path.join(gdir, "ready"), "w") as f:   # api: oyun penceresi göründü
                f.write("")
            self.after(700, self.press_ready)
    def press_ready(self):
        if mode == "ready-esc":
            self.tops()[0].event_generate("<Escape>")       # hazırken Esc iptal ETMEZ
            self.after(400, self.press_ready_enter)
            return
        self.press_ready_enter()
    def press_ready_enter(self):
        print("cancel_after_ready=" + str(os.path.exists(os.path.join(gdir, "cancel"))), flush=True)
        self.tops()[0].event_generate("<Return>")   # kapı kapanır (pencereler yok edilir)
tk.Tk = Root
overlay.run_overlay("5", "#ff5a1f", gate_dir=gdir, gate_label="Süreyi başlat", gate_title="T",
                    gate_wait="Oyun açılıyor…", gate_cancel="Esc — iptal", strip=False)
"""


def check_warmup():
    """Açılışta ısıtma (--overlay --warmup): pencere GÖSTERMEDEN hızla ve temiz çıkar."""
    p = spawn(BASE + ["--overlay", "--warmup"])
    seen = False
    end = time.time() + 10
    while p.poll() is None and time.time() < end:
        seen = seen or bool(find_windows(p.pid))
        time.sleep(0.01)
    step("ısıtma: pencere göstermeden çıktı", p.poll() == 0 and not seen, f"rc={p.poll()} pencere={seen}")


def check_gate_loading():
    """Kapı oyun yüklenirken açılır: ready gelene dek Enter süreyi başlatmaz; ready sonrası başlatır;
    yüklenirken Esc → cancel dosyası + süreç çıkar; hazırken Esc iptal etmez."""
    import shutil
    import tempfile
    for mode in ("ready", "cancel", "ready-esc"):
        gdir = tempfile.mkdtemp(prefix="jd_gate_l_")
        p = spawn([sys.executable, "-c", GATE_LOADING_PROBE, gdir, mode], cwd=ROOT, env=SRC_ENV,
                  stdout=subprocess.PIPE, text=True, encoding="utf-8")
        try:
            out, _ = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            out = ""
        started = os.path.exists(os.path.join(gdir, "started"))
        cancel = os.path.exists(os.path.join(gdir, "cancel"))
        step(f"yükleniyor kapısı [{mode}]: ready öncesi Enter başlatmadı", "early_started=False" in out, out)
        if mode == "cancel":
            step("yükleniyor kapısı: Esc → cancel + süreç çıktı", cancel and not started and p.returncode == 0,
                 f"cancel={cancel} started={started} rc={p.returncode}")
        else:
            step(f"yükleniyor kapısı [{mode}]: ready sonrası Enter başlattı", started and not cancel
                 and "cancel_after_ready=False" in out and p.returncode == 0,
                 f"started={started} cancel={cancel} rc={p.returncode} {out!r}")
        shutil.rmtree(gdir, ignore_errors=True)


STACK_PROBE = r"""
import sys, ctypes, tkinter as tk
sys.path.insert(0, sys.argv[1])
from backend import overlay
u = ctypes.windll.user32
root = tk.Tk(); root.withdraw()
dim = tk.Toplevel(root); dim.geometry("300x300+40+40")
plate = tk.Toplevel(root); plate.geometry("100x100+80+80")
root.update()
hp, hd = int(plate.wm_frame(), 16), int(dim.wm_frame(), 16)
# önce perdeyi en üste çıkar (eski davranışta lift sırasında olan durum)
dim.attributes("-topmost", True); dim.lift(); root.update()
overlay._stack_on_top(plate, dim); root.update()
GW_HWNDNEXT = 2
u.GetWindow.restype = ctypes.c_void_p; u.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
nxt = u.GetWindow(hp, GW_HWNDNEXT)
ex_p = u.GetWindowLongW(hp, -20) & 8; ex_d = u.GetWindowLongW(hd, -20) & 8
print(f"below_is_dim={nxt == hd} plate_topmost={bool(ex_p)} dim_topmost={bool(ex_d)}")
root.destroy()
"""


def check_stacking():
    """Kapı plakası her yenilemede perdenin üstünde kalır; perde plakanın hemen altına gider
    (eski -topmost+lift sırası perdeyi bir an plakanın üstüne çıkarıp plakayı soluk gösteriyordu)."""
    out = subprocess.run([sys.executable, "-c", STACK_PROBE, str(ROOT)], capture_output=True, text=True,
                         encoding="utf-8", env=SRC_ENV, timeout=20).stdout
    step("kapı z-sırası: plaka en üstte, perde hemen altında",
         "below_is_dim=True plate_topmost=True dim_topmost=True" in out, out.strip())


def run_all():
    try:
        return main()
    finally:
        # hiçbir deneme penceresi kullanıcının ekranında kalmasın
        for p in SPAWNED:
            if p.poll() is None:
                p.kill()


if __name__ == "__main__":
    sys.exit(run_all())
