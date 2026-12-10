"""Oyunu tam ekranda aç: motora göre komut satırı bayrağı + Win32 kenarlıksız tam ekran zorlaması.

1) Bayrak (oyun kendi tam ekranına geçer; en temiz yol). Kaynak: resmî belgeler (2026-12):
   - Godot 3/4: `--fullscreen` ("Request fullscreen mode", release şablonlarında da var; Godot
     tanımadığı argümanı "no effect whatsoever" ile yok sayar).
   - Unity (2019.4+ ... 6000.x): `-screen-fullscreen 1 -window-mode borderless` (kenarlıksız tam
     ekran pencere; özel/exclusive kip DEĞİL → kapı/şerit üstte kalabilir). Eski Unity `-window-mode`'u
     tanımaz ve yok sayar. Not: Unity bu seçimi kendi PlayerPrefs'ine (kayıt defteri) yazar.
   - Unreal: bayrak YOK. `-FULLSCREEN` UE sürümüne göre özel (exclusive) kipe geçebilir → üstteki kapı
     görünmeyebilir; çoğu UE paketi zaten "Windowed Fullscreen" açılır, açılmazsa (2) devreye girer.
   - GameMaker / diğer / .jar/.love/.bat: bayrak yok.
2) Zorlama: oyunun ana penceresinin İSTEMCİ alanı bulunduğu monitörü kaplamıyorsa çerçeve/başlık
   kaldırılır ve pencere monitörün tam dikdörtgenine yerleştirilir (z-sırası DEĞİŞMEZ, odak alınmaz →
   kapı/şerit üstte kalır). Zaten kaplayan (özel tam ekran dâhil) ya da simge durumundaki pencereye
   dokunulmaz. Oyun açılışta kendi ayarını uygulayıp pencereyi yeniden boyutlayabildiği için birkaç
   kez yeniden denetlenir; oyun her seferinde geri alırsa (inatlaşma) 3 zorlamadan sonra vazgeçilir.

Win32 koordinatları iş parçacığı başına "Per-Monitor v2" DPI bağlamında okunur/yazılır: ana süreç
sistem-DPI farkında olsa da fiziksel pikseller kullanılır (farklı ölçekli ikinci monitör doğru çalışır).
"""
import os
import struct
import sys
import time

# ------------------------------------------------------------------ motor tespiti (başlatıcıdan)

GODOT_MAGIC = b"GDPC"


def _read_godot_header(f, offset):
    f.seek(offset)
    head = f.read(20)
    if len(head) < 20 or head[:4] != GODOT_MAGIC:
        return None
    fmt, major, minor, patch = struct.unpack("<4I", head[4:20])
    if not (1 <= major <= 9):
        return None
    return (major, minor, patch)


def godot_version(exe_path):
    """Godot sürümü (major, minor, patch) — yan .pck ya da exe'ye gömülü .pck başlığından; değilse None.

    .pck başlığı: "GDPC", u32 biçim, u32 major, u32 minor, u32 patch. Gömülü pck (Godot 4'ün varsayılanı
    "Embed PCK"): exe'nin sonu = u64 pck boyu + "GDPC"; pck = son 12 bayttan önceki `boy` bayt."""
    p = str(exe_path)
    d, base = os.path.split(p)
    stem = os.path.splitext(base)[0]
    if stem.lower().endswith(".console"):          # Godot konsol sarmalayıcısı: oyun.console.exe
        stem = stem[: -len(".console")]
    side = os.path.join(d, stem + ".pck")
    try:
        if os.path.isfile(side):
            with open(side, "rb") as f:
                v = _read_godot_header(f, 0)
                if v:
                    return v
        size = os.path.getsize(p)
        if size < 32:
            return None
        with open(p, "rb") as f:
            f.seek(size - 12)
            pck_size, magic = struct.unpack("<Q4s", f.read(12))
            if magic != GODOT_MAGIC or pck_size <= 0 or pck_size > size - 12:
                return None
            return _read_godot_header(f, size - 12 - pck_size)
    except (OSError, struct.error):
        return None


def engine_of_launcher(path):
    """Başlatılacak dosyadan motor: ("godot"|"unity"|"unreal"|"gamemaker"|"other", sürüm|None).

    Klasör taraması (organize.detect_engine) gömülü-pck Godot'u ve Unreal'ı kaçırabildiği için
    başlatma anında doğrudan başlatıcının yanına bakılır (birkaç stat + 32 bayt okuma: ~ms)."""
    p = str(path or "")
    if not p.lower().endswith(".exe"):
        return ("other", None)
    d, base = os.path.split(p)
    stem = os.path.splitext(base)[0]
    try:
        names = {n.lower() for n in os.listdir(d or ".")}
    except OSError:
        names = set()
    if (stem + "_data").lower() in names or "unityplayer.dll" in names:
        return ("unity", None)
    gv = godot_version(p)
    if gv:
        return ("godot", gv)
    if (stem.lower() + ".pck") in names:
        return ("godot", None)
    if "engine" in names and os.path.isdir(os.path.join(d, stem, "Binaries")):
        return ("unreal", None)                    # UE paket kökü: Oyun.exe + Engine/ + Oyun/Binaries
    if base.lower().endswith("-shipping.exe") or base.lower() in ("ue4game.exe", "ue5game.exe"):
        return ("unreal", None)
    if "data.win" in names:
        return ("gamemaker", None)
    return ("other", None)


def fullscreen_args(engine, version=None):
    """Motorun tam ekran bayrakları (bilinmeyeni yok sayan motorlar için; diğerlerinde boş liste)."""
    if engine == "godot":
        return ["--fullscreen"]
    if engine == "unity":
        return ["-screen-fullscreen", "1", "-window-mode", "borderless"]
    return []


# ------------------------------------------------------------------ Win32 pencere işleri

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CHILD = 0x40000000
WS_CAPTION = 0x00C00000            # WS_BORDER | WS_DLGFRAME
WS_THICKFRAME = 0x00040000
WS_BORDER = 0x00800000
WS_DLGFRAME = 0x00400000
WS_EX_DLGMODALFRAME = 0x00000001
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_WINDOWEDGE = 0x00000100
WS_EX_CLIENTEDGE = 0x00000200
WS_EX_STATICEDGE = 0x00020000
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
SWP_FRAMECHANGED, SWP_NOOWNERZORDER = 0x20, 0x200
SW_SHOWNOACTIVATE = 4
GW_OWNER = 4
MONITOR_DEFAULTTONEAREST = 2
DPI_CTX_PER_MONITOR_V2 = -4
# ana pencere sayılmayanlar: konsol, ConPTY gölgesi, IME, Unity/Unreal açılış görseli
_SKIP_CLASSES = {"consolewindowclass", "pseudoconsolewindow", "ime", "msctfime ui"}
DIALOG_CLASS = "#32770"            # mesaj kutusu / hata iletişim kutusu (ana pencere değil)


_U32 = None


def _u32():
    """Kendi user32 örneğimiz (argtypes'ı ctypes.windll.user32'yi paylaşan başka kodu etkilemesin)."""
    global _U32
    if _U32 is not None:
        return _U32
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32", use_last_error=True)
    HWND = wintypes.HWND
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.GetWindowLongPtrW.argtypes = [HWND, ctypes.c_int]
    u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowLongPtrW.argtypes = [HWND, ctypes.c_int, ctypes.c_ssize_t]
    u.SetWindowPos.argtypes = [HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               wintypes.UINT]
    u.MonitorFromWindow.restype = wintypes.HMONITOR
    u.MonitorFromWindow.argtypes = [HWND, wintypes.DWORD]
    u.GetWindow.restype = HWND
    u.GetWindow.argtypes = [HWND, wintypes.UINT]
    try:
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    except AttributeError:
        pass
    _U32 = u
    return u


class _PerMonitorDpi:
    """Bu iş parçacığını geçici olarak Per-Monitor v2 DPI bağlamına al (Win10 1703+; yoksa no-op)."""

    def __enter__(self):
        self.old = None
        try:
            import ctypes
            self.old = _u32().SetThreadDpiAwarenessContext(ctypes.c_void_p(DPI_CTX_PER_MONITOR_V2))
        except Exception:
            self.old = None
        return self

    def __exit__(self, *exc):
        if self.old:
            try:
                import ctypes
                _u32().SetThreadDpiAwarenessContext(ctypes.c_void_p(self.old))
            except Exception:
                pass
        return False


def _class_name(hwnd):
    import ctypes
    buf = ctypes.create_unicode_buffer(128)
    _u32().GetClassNameW(hwnd, buf, 128)
    return buf.value


def _rect(hwnd):
    import ctypes
    from ctypes import wintypes
    r = wintypes.RECT()
    if not _u32().GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return (r.left, r.top, r.right, r.bottom)


def _client_screen_rect(hwnd):
    import ctypes
    from ctypes import wintypes
    u = _u32()
    r = wintypes.RECT()
    if not u.GetClientRect(hwnd, ctypes.byref(r)):
        return None
    pt = wintypes.POINT(0, 0)
    u.ClientToScreen(hwnd, ctypes.byref(pt))
    return (pt.x, pt.y, pt.x + r.right, pt.y + r.bottom)


def monitor_rect(hwnd):
    """Pencerenin (en çok kesiştiği) monitörünün tam dikdörtgeni (sol, üst, sağ, alt)."""
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    u = _u32()
    hm = u.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not hm or not u.GetMonitorInfoW(hm, ctypes.byref(mi)):
        return None
    r = mi.rcMonitor
    return (r.left, r.top, r.right, r.bottom)


def _covers(inner, outer):
    """inner dikdörtgeni outer'ı tümüyle kaplıyor mu (taşma serbest)."""
    return (inner is not None and outer is not None and inner[0] <= outer[0] and inner[1] <= outer[1]
            and inner[2] >= outer[2] and inner[3] >= outer[3])


def window_candidates(pids):
    """pids süreçlerinin üst düzey, görünür, sahipsiz pencereleri: [(hwnd, sınıf, alan)] büyükten küçüğe."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes
    u = _u32()
    pids = set(pids)
    out = []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _lp):
        try:
            if not u.IsWindowVisible(hwnd):
                return True
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value not in pids or u.GetWindow(hwnd, GW_OWNER):
                return True
            ex = u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            if ex & WS_EX_TOOLWINDOW:
                return True
            cls = _class_name(hwnd)
            low = cls.lower()
            if low in _SKIP_CLASSES or "splash" in low:
                return True
            r = _rect(hwnd)
            if not r:
                return True
            w, h = r[2] - r[0], r[3] - r[1]
            if w < 48 or h < 48:
                return True
            out.append((int(hwnd), cls, w * h))
        except Exception:
            pass
        return True

    cbp = PROC(cb)
    u.EnumWindows(cbp, 0)
    out.sort(key=lambda c: -c[2])
    return out


def find_main_window(pids, allow_dialog=False):
    """Oyunun ana penceresi (en büyük aday) ya da None. İletişim kutuları (#32770: hata/mesaj kutusu)
    allow_dialog=False iken sayılmaz — ana pencere sonra gelebilir."""
    for hwnd, cls, _a in window_candidates(pids):
        if cls == DIALOG_CLASS and not allow_dialog:
            continue
        return hwnd
    return None


def is_dialog(hwnd):
    try:
        return _class_name(hwnd) == DIALOG_CLASS
    except Exception:
        return False


def force_borderless(hwnd):
    """Tek deneme. Dönüş: "covered" (zaten kaplıyor: dokunulmadı) | "forced" | "skip:<neden>" | "failed"."""
    if sys.platform != "win32" or not hwnd:
        return "skip:platform"
    u = _u32()
    with _PerMonitorDpi():
        if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd):
            return "skip:gone"
        if u.IsIconic(hwnd):
            return "skip:minimized"        # özel tam ekran oyun odak kaybında simgeye küçülür: dokunma
        style = u.GetWindowLongPtrW(hwnd, GWL_STYLE)
        if style & WS_CHILD:
            return "skip:child"
        if is_dialog(hwnd):
            return "skip:dialog"
        mon = monitor_rect(hwnd)
        if mon is None:
            return "skip:no-monitor"
        if _covers(_client_screen_rect(hwnd), mon):
            return "covered"
        if u.IsZoomed(hwnd):
            u.ShowWindow(hwnd, SW_SHOWNOACTIVATE)   # büyütülmüş → normal (odak almadan); sonra yerleştir
        ex = u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        new_style = style & ~(WS_CAPTION | WS_THICKFRAME | WS_BORDER | WS_DLGFRAME)
        new_ex = ex & ~(WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE)
        if new_style != style:
            u.SetWindowLongPtrW(hwnd, GWL_STYLE, new_style)
        if new_ex != ex:
            u.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, new_ex)
        u.SetWindowPos(hwnd, None, mon[0], mon[1], mon[2] - mon[0], mon[3] - mon[1],
                       SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_FRAMECHANGED)
        return "forced" if _covers(_client_screen_rect(hwnd), mon) else "failed"


def enforce(get_hwnd, should_stop, checks=(0.0, 0.6, 1.5, 3.0, 5.0), max_forces=3, sleep=None, log=None):
    """Ana pencereyi birkaç kez denetle; kaplamıyorsa zorla. get_hwnd(): güncel ana pencere (oyun pencereyi
    yeniden yaratırsa yenisi); should_stop(): oyun kapandı / yeni oyun / durdur. Dönüş: sonuç listesi."""
    sleep = sleep or time.sleep
    t0 = time.monotonic()
    results, forces = [], 0
    for at in checks:
        wait = at - (time.monotonic() - t0)
        if wait > 0:
            # kesilebilir bekleme (should_stop hızlı yanıt versin)
            end = time.monotonic() + wait
            while time.monotonic() < end:
                if should_stop():
                    return results
                sleep(min(0.1, max(0.0, end - time.monotonic())))
        if should_stop():
            return results
        hwnd = get_hwnd()
        if not hwnd:
            results.append("skip:no-window")
            continue
        try:
            r = force_borderless(hwnd)
        except Exception as e:   # zorlama asla başlatmayı düşürmesin
            r = "failed:" + type(e).__name__
        results.append(r)
        if log:
            log(f"{at:.1f}s {r}")
        if r == "forced":
            forces += 1
            if forces >= max_forces:
                break
    return results
