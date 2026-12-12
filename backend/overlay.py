import os
import sys
import time
import tkinter as tk

# "SÜRE BİTTİ!" penceresi kimse kapatmazsa bu kadar saniye sonra kendi kapanır.
TIMEUP_AUTOCLOSE_SEC = 8


def _parent_watcher(parent_pid):
    """Ana JamDeck süreci yaşıyor mu? sorusuna cevap veren fonksiyon döndürür."""
    try:
        pid = int(parent_pid)
    except (TypeError, ValueError):
        return lambda: True     # pid verilmemiş (elle çalıştırma): takip yok
    if sys.platform != "win32":
        return lambda: os.getppid() == pid

    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.WaitForSingleObject.restype = wintypes.DWORD
    # Handle açık tutulur: pid yeniden kullanılsa bile doğru süreci izleriz.
    handle = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        # 87 = böyle bir süreç yok; başka hatada (ör. yetki) sayacı kapatma
        gone = ctypes.get_last_error() == 87
        return lambda: not gone
    return lambda: k32.WaitForSingleObject(handle, 0) != 0  # 0 = süreç bitti


# Pusula görünümü (DESIGN-taslak-pusula §6 "Oyun üstü sayaç", v2): --sheet zeminli 240×76 şerit, solda
# oyun numarası (Alfa 24, --text rengi: oyunun üstünde okunsun), sağda kalan süre (Alfa 38). Son 60 sn'de
# zemin vurgu rengine döner (mühür mürekkebi yalnız "şimdi"yi işaretler); kırmızı/yanıp sönme yok.
# Süre bitince −4° eğik vurgu mührü ("Süre bitti", çift çerçeve) + altında nötr "Sıradaki: 08 …" satırı
# (yalnız api --next verirse). tk metni döndürebilir (Canvas text angle); plaka döndürülmüş çokgen,
# köşeler -transparentcolor ile saydam → oyun mührün çevresinde görünür kalır.
INK_DARK, INK_LIGHT = "#141414", "#ffffff"
SHEET = {   # mod -> (zemin, yazı, ikincil yazı, ayırıcı çizgi)
    "light": ("#ffffff", "#17181c", "#5b5f69", "#c9ccd3"),
    "dark": ("#1b1d24", "#eceef2", "#a3a7b2", "#3a3d47"),
}
URGENT_SEC = 60
STRIP_W, STRIP_W_NONUM, STRIP_H = 240, 180, 76
TIME_PX, NUM_PX = 38, 24
STAMP_TILT = 4            # derece; tk açısı saat yönünün tersine = CSS rotate(-4deg)
STAMP_KEY = "#010203"     # saydam anahtar renk (mührün dışında kalan köşeler)
# Alfa Slab One tk'da yoksa (yalnız woff2 paketleniyor; GDI woff2 okuyamaz) en yakın kalın/sıkı yüz
NUM_FONTS = ("Alfa Slab One", "Segoe UI Black", "Arial Black", "Segoe UI")
UI_FONTS = ("Sora", "Segoe UI Semibold", "Segoe UI")


# ── Yüksek DPI ───────────────────────────────────────────────────────────────────────────────
# Bu alt süreç DPI farkında DEĞİLDİ: Windows %125/%150 ölçekte pencereyi düşük çözünürlükte çizip
# büyütüyordu → kapı ve sayaç bulanık görünüyordu. Artık süreç DPI farkında (gerçek pikselle çizer);
# tasarım ölçüleri (96 dpi'ye göre) _px() ile ekran ölçeğine çevrilir, yani boyut aynı kalır, netleşir.
_S = 1.0


def _enable_dpi():
    """Tk penceresi oluşturulmadan ÖNCE çağrılır."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)      # sistem DPI farkında
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _read_scale(root):
    global _S
    s = 0.0
    try:
        import ctypes
        s = ctypes.windll.user32.GetDpiForSystem() / 96.0
    except Exception:
        s = 0.0
    if not s:
        try:
            s = root.winfo_fpixels("1i") / 96.0
        except Exception:
            s = 1.0
    _S = min(4.0, max(1.0, s))
    return _S


def _px(n):
    """96 dpi tasarım pikseli → bu ekranın gerçek pikseli."""
    return max(1, int(round(n * _S)))


def _rel_lum(hex_color):
    c = str(hex_color or "").strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        rgb = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        rgb = [0, 0, 0]
    lin = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a, b):
    la, lb = _rel_lum(a), _rel_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _ink_on(bg):
    """Vurgu zemini üstündeki yazı: siyah/beyazdan kontrastı yüksek olan (sabit eşik yok; Pusula 2.1)."""
    return INK_DARK if _contrast(bg, INK_DARK) >= _contrast(bg, INK_LIGHT) else INK_LIGHT


def _valid_hex(c, fallback="#ff5a1f"):
    c = str(c or "").strip()
    body = c.lstrip("#")
    if len(body) in (3, 6) and all(ch in "0123456789abcdefABCDEF" for ch in body):
        if len(body) == 3:
            body = "".join(ch * 2 for ch in body)
        return "#" + body.lower()
    return fallback


def _load_private_fonts():
    """Paketli Alfa Slab One'ı yalnız bu sürece yükle (Windows, FR_PRIVATE). Sessizce vazgeçer.

    GDI woff2 okuyamaz: frontend/fonts içinde .ttf varsa o, yoksa fontTools kuruluysa woff2 → ttf
    önbelleğe çevrilir. İkisi de yoksa NUM_FONTS'taki sistem yedeğine düşülür.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from pathlib import Path
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "frontend" / "fonts"
        ttf = next((base / n for n in ("alfaslab-400.ttf", "AlfaSlabOne-Regular.ttf") if (base / n).is_file()), None)
        if ttf is None and (base / "alfaslab-400.woff2").is_file():
            import tempfile
            ttf = Path(tempfile.gettempdir()) / "jamdeck-fonts" / "alfaslab-400.ttf"
            if not ttf.is_file():
                from fontTools.ttLib import TTFont   # yalnız geliştirme ortamında bulunur
                ttf.parent.mkdir(parents=True, exist_ok=True)
                f = TTFont(str(base / "alfaslab-400.woff2"))
                f.flavor = None
                f.save(str(ttf))
        if ttf is not None:
            ctypes.windll.gdi32.AddFontResourceExW(str(ttf), 0x10, 0)   # FR_PRIVATE
    except Exception:
        pass


def _pick_font(root, candidates=NUM_FONTS):
    try:
        from tkinter import font as tkfont
        fams = set(tkfont.families(root))
    except Exception:
        fams = set()
    for f in candidates:
        if f in fams:
            return f
    return "Segoe UI"


GATE_DIM = "#0c0d11"      # kapı perdesi: karbon, oyun arkada soluk görünür
GATE_DIM_ALPHA = 0.76


def _monitor_rects():
    """[(x, y, w, h, primary)] — Windows'ta tüm monitörler; başka yerde boş liste."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        u32 = ctypes.windll.user32
        out = []
        PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                  ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        def cb(hmon, _hdc, _rc, _lp):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if u32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcMonitor
                out.append((hmon, r.left, r.top, r.right - r.left, r.bottom - r.top, bool(mi.dwFlags & 1)))
            return True
        u32.EnumDisplayMonitors(None, None, PROC(cb), 0)
        return out
    except Exception:
        return []


def _game_monitor(hwnd):
    """Oyun penceresinin monitörü (x, y, w, h); bilinmiyorsa birincil monitör ya da None."""
    mons = _monitor_rects()
    if not mons:
        return None
    try:
        import ctypes
        u32 = ctypes.windll.user32
        u32.MonitorFromWindow.restype = ctypes.c_void_p
        h = int(hwnd) if hwnd not in (None, "") else u32.GetForegroundWindow()
        hm = u32.MonitorFromWindow(ctypes.c_void_p(h), 1)   # MONITOR_DEFAULTTOPRIMARY
        for m in mons:
            if m[0] and hm and int(m[0]) == int(hm):
                return m[1:5]
    except Exception:
        pass
    prim = next((m for m in mons if m[5]), mons[0])
    return prim[1:5]


def _focus_game(hwnd):
    """Kapı kapanınca odağı oyuna geri ver (ön plandaki süreç olduğumuz için izinli)."""
    if sys.platform != "win32" or hwnd in (None, ""):
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        h = ctypes.c_void_p(int(hwnd))
        if u.IsIconic(h):
            u.ShowWindow(h, 9)       # SW_RESTORE
        u.BringWindowToTop(h)
        u.SetForegroundWindow(h)
    except Exception:
        pass


def _stack_on_top(top, below):
    """`top`'u en üste, `below`'u HEMEN altına al — hiçbir ara adımda `below` `top`'un üstüne çıkmaz.

    Eskiden her 150 ms'de perde (dim) için -topmost + lift, sonra plaka için aynısı yapılıyordu: perde bir an
    plakanın ÜSTÜNE çıkıyordu → plaka titreşiyor / soluk görünüyordu (paketli duman testinde ekran
    görüntüsünde yakalandı). Windows'ta tek SetWindowPos zinciri: plaka HWND_TOPMOST, perde plakanın altı."""
    if sys.platform == "win32":
        import ctypes
        u = ctypes.windll.user32
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        flags = 0x0001 | 0x0002 | 0x0010        # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
        h_top = int(top.wm_frame(), 16)
        h_below = int(below.wm_frame(), 16)
        u.SetWindowPos(h_top, ctypes.c_void_p(-1), 0, 0, 0, 0, flags)       # HWND_TOPMOST
        u.SetWindowPos(h_below, h_top, 0, 0, 0, 0, flags)                   # plakanın hemen altı
        return
    below.attributes("-topmost", True)
    top.attributes("-topmost", True)
    below.lift()
    top.lift()


def _write_started(gate_dir, t0):
    """Başlama anını atomik yaz (api yarım dosya okumasın)."""
    try:
        tmp = os.path.join(gate_dir, "started.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(repr(t0))
        os.replace(tmp, os.path.join(gate_dir, "started"))
    except Exception:
        pass


def _read_ready(gate_dir):
    """api oyun penceresi görününce gate_dir/ready yazar (içerik: pencere tutamacı ya da boş).
    Dönüş: None (henüz yok) | "" (hazır, pencere bilinmiyor) | "123456" (hazır, tutamaç)."""
    try:
        with open(os.path.join(gate_dir, "ready"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def _run_gate(root, gate_dir, on_start, label, title, dur, hwnd, num, mode,
              accent, accent_ink, ui_family, num_family, wait_text=None, cancel_text=None):
    """Oyunun monitörünü kaplayan, girdiyi oyuna geçirmeyen başlatma kapısı.

    İki pencere: soluk karbon perde (tüm monitör, tıklamaları yutar) + üstünde opak kâğıt plaka
    (oyun no · ad, vurgu renkli tek "Süreyi başlat" düğmesi, süre). İkisi de en üstte; oyun
    kendini öne iterse diye en üstte olma her 150 ms yeniden istenir.

    wait_text verilirse kapı OYUN YÜKLENİRKEN açılır (api oyunla aynı anda başlatır): düğme sönük
    "Oyun açılıyor…" der ve basılamaz; api gate_dir/ready yazınca (oyun penceresi göründü) kapı oyunun
    monitörüne taşınır ve düğme "Süreyi başlat" olur. Yüklenirken Esc → gate_dir/cancel yazılır ve kapı
    kapanır (api oyunu kapatır): oyun hiç pencere açmazsa ekran perdeyle kilitli kalmasın.
    """
    sheet, text, muted, rule = SHEET.get(mode if mode in SHEET else "dark")
    mon = _game_monitor(hwnd)
    if mon is None:
        mon = (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    mx, my, mw, mh = mon
    done = {"v": False}
    state = {"ready": not wait_text, "hwnd": hwnd}

    dim = tk.Toplevel(root)
    dim.overrideredirect(True)
    dim.configure(bg=GATE_DIM, cursor="arrow")
    dim.geometry(f"{mw}x{mh}+{mx}+{my}")
    try:
        dim.attributes("-alpha", GATE_DIM_ALPHA)
    except Exception:
        pass
    dim.attributes("-topmost", True)

    plate = tk.Toplevel(root)
    plate.overrideredirect(True)
    plate.configure(bg=rule)
    plate.attributes("-topmost", True)
    inner = tk.Frame(plate, bg=sheet, padx=_px(56), pady=_px(40))
    inner.pack(padx=1, pady=1)

    head = " · ".join(x for x in (num, str(title or "").strip()) if x)
    if head:
        tk.Label(inner, text=head, bg=sheet, fg=muted, font=(ui_family, -_px(20)),
                 wraplength=min(_px(900), mw - _px(200)), justify="center").pack(pady=(0, _px(22)))
    start_label = str(label or "Süreyi başlat")
    btn = tk.Label(inner, text=start_label, bg=accent, fg=accent_ink,
                   font=(ui_family, -_px(40), "bold"), padx=_px(48), pady=_px(20), cursor="hand2",
                   highlightthickness=0, bd=0)
    btn.pack()
    if dur:
        tk.Label(inner, text=str(dur), bg=sheet, fg=muted, font=(num_family, -_px(26))).pack(pady=(_px(22), 0))
    hint = None
    if not state["ready"]:
        # yükleniyor: sönük (ayırıcı zemin), basılamaz düğme; hazır olunca vurgu rengine döner
        btn.config(text=str(wait_text), bg=rule, fg=text, cursor="arrow")
        if cancel_text:
            hint = tk.Label(inner, text=str(cancel_text), bg=sheet, fg=muted, font=(ui_family, -_px(15)))
            hint.pack(pady=(_px(18), 0))

    def place(mon_xywh):
        nonlocal mx, my, mw, mh
        mx, my, mw, mh = mon_xywh
        dim.geometry(f"{mw}x{mh}+{mx}+{my}")
        plate.update_idletasks()
        pw, ph = plate.winfo_reqwidth(), plate.winfo_reqheight()
        plate.geometry(f"{pw}x{ph}+{mx + (mw - pw) // 2}+{my + (mh - ph) // 2}")

    place(mon)

    def become_ready(h):
        state["ready"] = True
        if h:
            state["hwnd"] = h
            m = _game_monitor(h)
            if m is not None and tuple(m) != (mx, my, mw, mh):
                place(m)        # oyun başka monitörde açıldı: kapı onun ekranına geçer
        btn.config(text=start_label, bg=accent, fg=accent_ink, cursor="hand2")
        if hint is not None:
            hint.destroy()
        place((mx, my, mw, mh))   # plaka boyu değişti: ortala
        root.after(50, grab_focus)
        root.after(600, grab_focus)

    def cancel(_e=None):
        if done["v"] or state["ready"]:
            return "break"
        done["v"] = True
        try:
            with open(os.path.join(gate_dir, "cancel"), "w", encoding="utf-8") as f:
                f.write("1")
        except OSError:
            pass
        root.destroy()
        return "break"

    def start(_e=None, t0=None):
        if done["v"]:
            return "break"
        if not state["ready"] and t0 is None:
            return "break"       # oyun henüz açılmadı: süre yüklemeden yemesin
        done["v"] = True
        t0 = t0 or time.time()
        _write_started(gate_dir, t0)
        for w in (plate, dim):
            try:
                w.destroy()
            except Exception:
                pass
        _focus_game(state["hwnd"])
        try:
            on_start(t0)
        except Exception:
            # şerit kurulamadıysa görünmez bir Tk süreci asla geride kalmasın
            try:
                root.destroy()
            except Exception:
                pass
        return "break"

    for w in (btn,):
        w.bind("<Button-1>", start)
    for w in (dim, plate):
        w.bind("<Return>", start)
        w.bind("<KP_Enter>", start)
        w.bind("<space>", start)
        w.bind("<Escape>", cancel)

    req = os.path.join(gate_dir, "start.req")

    def keep_on_top():
        if done["v"]:
            return
        if not os.path.isdir(gate_dir):
            # api kapı dizinini sildi (oyun kapandı / yeni oyun / durdur) ya da hiç yok: sahipsiz
            # kalma — ebeveyn izleyicisinden bağımsız ikinci emniyet
            root.destroy()
            return
        if os.path.exists(req):          # arayüzden "Süreyi başlat" (içerik: api'nin başlama anı)
            try:
                t_req = float(open(req, encoding="utf-8").read().strip())
            except (OSError, ValueError):
                t_req = None
            start(t0=t_req)
            return
        if not state["ready"]:
            r = _read_ready(gate_dir)
            if r is not None:
                become_ready(r or None)
        try:
            _stack_on_top(plate, dim)
        except Exception:
            return
        root.after(150, keep_on_top)

    def grab_focus():
        if not done["v"]:
            try:
                plate.focus_force()
                btn.focus_set()
            except Exception:
                pass

    root.after(50, grab_focus)
    root.after(600, grab_focus)
    root.after(150, keep_on_top)


OVERLAY_FLAGS = ("minutes", "accent", "parent", "done", "number", "mode",
                 "gate", "gate-label", "gate-title", "gate-dur", "gate-hwnd", "strip", "next",
                 "gate-wait", "gate-cancel")


def overlay_argv(minutes, accent, parent_pid=None, done_text=None, number=None, mode=None,
                 gate=None, gate_label=None, gate_title=None, gate_dur=None, gate_hwnd=None, strip=None,
                 next_text=None, gate_wait=None, gate_cancel=None):
    """`--overlay`'den SONRA gelecek argümanlar: adlı ve `--ad=değer` biçiminde.

    Konumsal biçim kırılgandı (done_text isteğe bağlı olduğundan ondan sonra gelen her şey
    kayardı). `=` biçimi, "-" ile başlayan değerleri (ör. yerelleştirilmiş metin) de güvenle taşır.
    Boş/None değerler hiç yazılmaz. next_text: "Süre bitti" mührünün altındaki satır, OLDUĞU GİBİ
    gösterilir (api yerelleştirip numarayla verir: "Sıradaki: 08 · Dash"); verilmezse satır çıkmaz.
    gate_wait: kapı oyun yüklenirken açılır, bu metinle bekler (gate_dir/ready gelene dek basılamaz);
    gate_cancel: yüklenirken gösterilen "Esc — iptal" ipucu.
    """
    vals = {"minutes": minutes, "accent": accent, "parent": parent_pid,
            "done": done_text, "number": number, "mode": mode,
            "gate": gate, "gate-label": gate_label, "gate-title": gate_title, "gate-dur": gate_dur,
            "gate-hwnd": gate_hwnd, "strip": None if strip is None else int(bool(strip)),
            "next": next_text, "gate-wait": gate_wait, "gate-cancel": gate_cancel}
    return [f"--{k}={vals[k]}" for k in OVERLAY_FLAGS if vals[k] not in (None, "")]


def parse_overlay_argv(args):
    """`--overlay`'den sonraki argümanları run_overlay anahtar sözcüklerine çevirir.

    Yeni biçim: --minutes=5 --accent=#hex --parent=PID --done=METİN --number=03 --mode=light
    (`--ad değer` de kabul edilir). Eski konumsal biçim (eski sürüm / elle çalıştırma) korunur:
    DAKİKA [VURGU [PID [BİTTİ_METNİ]]]. Tanınmayan bayraklar yok sayılır.
    """
    args = list(args or [])
    out = {"minutes_str": "5", "accent_color": "#00f2ff", "parent_pid": None,
           "done_text": None, "number": None, "mode": None,
           "gate_dir": None, "gate_label": None, "gate_title": None, "gate_dur": None,
           "gate_hwnd": None, "strip": True, "next_text": None, "gate_wait": None, "gate_cancel": None}
    key_of = {"minutes": "minutes_str", "accent": "accent_color", "parent": "parent_pid",
              "done": "done_text", "number": "number", "mode": "mode",
              "gate": "gate_dir", "gate-label": "gate_label", "gate-title": "gate_title",
              "gate-dur": "gate_dur", "gate-hwnd": "gate_hwnd", "strip": "strip", "next": "next_text",
              "gate-wait": "gate_wait", "gate-cancel": "gate_cancel"}
    if not args or not str(args[0]).startswith("--"):
        for k, v in zip(("minutes_str", "accent_color", "parent_pid", "done_text"), args):
            out[k] = v
        return out
    i = 0
    while i < len(args):
        a = str(args[i])
        i += 1
        if not a.startswith("--"):
            continue
        name, eq, val = a[2:].partition("=")
        if not eq:
            if i < len(args) and not str(args[i]).startswith("--"):
                val = args[i]
                i += 1
            else:
                val = ""
        if name in key_of:
            out[key_of[name]] = val
    if out["mode"] not in ("light", "dark"):
        out["mode"] = None
    out["strip"] = str(out["strip"]).strip().lower() not in ("0", "false", "no", "")
    if out["next_text"] is not None:
        out["next_text"] = str(out["next_text"]).strip() or None
    return out


def _rot(points, cx, cy, deg):
    """Noktaları (cx, cy) çevresinde ekranda saat yönünün tersine deg derece döndür (y aşağı)."""
    import math
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        out += [cx + dx * ca + dy * sa, cy - dx * sa + dy * ca]
    return out


def _fit_font(root, family, px, text, max_w, min_px=28, weight="bold"):
    """Metin max_w'ye sığana dek yazı boyunu küçült (uzun yerelleştirilmiş metin taşmasın)."""
    from tkinter import font as tkfont
    while True:
        f = tkfont.Font(root, family=family, size=-px, weight=weight)
        w = f.measure(text)
        if w <= max_w or px <= min_px:
            return f, w
        px -= 2


def _draw_timeup(root, sw, sh, text, next_text, accent, accent_ink, sheet, fg, rule, ui_family):
    """Süre bitti: ekran ortasında −4° eğik vurgu mührü (çift çerçeve) + altında nötr sıradaki satırı.

    Pencere döndürülmüş plakayı ve satırı saran dikdörtgendir; geri kalan pikseller anahtar renktir ve
    Windows'ta saydam (tıklama da oyuna geçer). Saydamlık yoksa köşeler kâğıt renginde kalır.
    Dönüş: (genişlik, yükseklik, canvas).
    """
    import math
    key = STAMP_KEY
    try:
        root.attributes("-transparentcolor", key)
    except Exception:
        key = sheet
    max_plate = max(_px(420), min(_px(900), sw - _px(160)))
    title_f, tw = _fit_font(root, ui_family, _px(64), text, max_plate - 2 * _px(64), min_px=_px(28))
    pw = min(max_plate, max(_px(560), tw + 2 * _px(72)))
    ph = _px(176)
    a = math.radians(STAMP_TILT)
    bw = pw * math.cos(a) + ph * math.sin(a)
    bh = pw * math.sin(a) + ph * math.cos(a)
    pad = _px(14)
    next_f = None
    chip_h, gap = 0, 0
    if next_text:
        next_f, nw = _fit_font(root, ui_family, _px(26), next_text, max_plate - _px(48), min_px=_px(16), weight="bold")
        chip_h, gap = _px(58), _px(14)
        chip_w = min(max_plate, nw + _px(48))
    W = int(math.ceil(max(bw, chip_w if next_text else 0))) + 2 * pad
    H = int(math.ceil(bh)) + 2 * pad + gap + chip_h
    root.geometry(f"{W}x{H}+{(sw - W) // 2}+{(sh - H) // 2}")   # önce yer: şerit konumunda belirmesin
    cv = tk.Canvas(root, width=W, height=H, bg=key, highlightthickness=0, bd=0)
    cv.pack(fill="both", expand=True)
    cx, cy = W / 2, pad + bh / 2

    def box(inset):
        x0, y0, x1, y1 = cx - pw / 2 + inset, cy - ph / 2 + inset, cx + pw / 2 - inset, cy + ph / 2 - inset
        return _rot([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], cx, cy, STAMP_TILT)

    cv.create_polygon(box(0), fill=accent, outline=accent)
    cv.create_polygon(box(_px(10)), fill="", outline=accent_ink, width=_px(3))      # mührün çift çerçevesi
    cv.create_polygon(box(_px(18)), fill="", outline=accent_ink, width=_px(1))
    cv.create_text(cx, cy, text=text, font=title_f, fill=accent_ink, angle=STAMP_TILT)
    if next_text:
        y0 = pad + bh + gap
        cv.create_rectangle(cx - chip_w / 2, y0, cx + chip_w / 2, y0 + chip_h, fill=sheet, outline=rule)
        cv.create_text(cx, y0 + chip_h / 2, text=next_text, font=next_f, fill=fg)
    return W, H, cv


def run_overlay(minutes_str, accent_color="#ff5a1f", parent_pid=None, done_text=None,
                number=None, mode=None, gate_dir=None, gate_label=None, gate_title=None,
                gate_dur=None, gate_hwnd=None, strip=True, next_text=None, gate_wait=None,
                gate_cancel=None, warmup=False):
    """Oyunun üstünde kalan süre şeridi (+ isteğe bağlı başlatma kapısı).

    number: sahnedeki oyunun sıra numarası (isteğe bağlı; verilmezse yalnız süre görünür).
    mode: "light" | "dark" düzenleyici teması (verilmezse koyu karbon şerit: oyun üstünde sakin durur).
    gate_dir: verilirse önce oyunun ekranını kaplayan "Süreyi başlat" kapısı çıkar; süre ancak
      düğmeye (ya da Enter/Boşluk) basınca ya da api gate_dir/start.req yazınca başlar. Başlama
      anı gate_dir/started dosyasına (epoch sn) yazılır — api asıl zamanlayıcıyı buradan başlatır.
    strip: False → kapıdan sonra şerit gösterilmez, süreç kapı geçilince çıkar.
    next_text: "Süre bitti" mührünün altındaki satır (ör. "Sıradaki: 08 · Dash"); yoksa satır yok.
    gate_wait / gate_cancel: bkz. _run_gate (kapı oyun yüklenirken açılır).
    warmup: yalnız ısıtma — Tk + yazı tiplerini yükle, pencere GÖSTERMEDEN çık. Uygulama açılışında bir
      kez çalışır: diskten/antivirüs taramasından gelen ilk soğuk açılış maliyeti sunumdan önce ödenir.
    """
    if warmup:
        _load_private_fonts()
        r = tk.Tk()
        r.withdraw()
        _pick_font(r, NUM_FONTS)
        r.destroy()
        return
    parent_alive = _parent_watcher(parent_pid)
    try:
        minutes = float(minutes_str)
    except Exception:
        minutes = 5
    accent_color = _valid_hex(accent_color)
    accent_ink = _ink_on(accent_color)
    sheet, text, muted, rule = SHEET.get(mode if mode in SHEET else "dark")
    num = str(number).strip() if number not in (None, "") else ""
    if num.isdigit():
        num = num.zfill(2)

    _enable_dpi()
    _load_private_fonts()
    root = tk.Tk()
    _read_scale(root)
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    family = _pick_font(root, NUM_FONTS)
    ui_family = _pick_font(root, UI_FONTS)

    # düz kâğıt şerit (gölge/parıltı yok)
    root.configure(bg=sheet)
    try:
        root.attributes("-alpha", 0.95)
    except Exception:
        pass

    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    w = _px(STRIP_W if num else STRIP_W_NONUM)
    h = _px(STRIP_H)
    x = (sw - w) // 2
    root.geometry(f"{w}x{h}+{x}+0") # Snapped to top edge

    # eski adlar korunur (border/inner): border = 1 px kenar çizgisi, inner = kâğıt
    border = tk.Frame(root, bg=rule, bd=0)
    border.pack(expand=True, fill="both")

    inner = tk.Frame(border, bg=sheet)
    inner.pack(expand=True, fill="both", padx=1, pady=(0, 1))

    # süre etiketi İLK çocuk: overlay_test tıklamayı inner'ın ilk çocuğuna üretir (gerçek tıklama da oraya düşer)
    label = tk.Label(inner, text="", font=(family, -_px(TIME_PX)), fg=text, bg=sheet)
    num_label = tk.Label(inner, text=num, font=(family, -_px(NUM_PX)), fg=text, bg=sheet)
    sep = tk.Frame(inner, bg=rule, width=1)
    label.pack(side="left", expand=True, fill="both")
    if num:
        num_label.pack(side="left", fill="y", padx=(_px(16), 0), before=label)
        sep.pack(side="left", fill="y", pady=_px(18), padx=(_px(14), 0), before=label)

    def paint(bg, fg, num_fg, line, sep_c):
        for wdg in (root, inner, num_label):
            wdg.config(bg=bg)
        border.config(bg=line)
        sep.config(bg=sep_c)
        label.config(bg=bg, fg=fg)
        num_label.config(fg=num_fg)

    # Hover effect
    is_time_up = False
    def on_enter(e):
        if is_time_up: return
        try: root.attributes("-alpha", 0.15)
        except: pass

    def on_leave(e):
        if is_time_up: return
        try: root.attributes("-alpha", 0.95)
        except: pass

    root.bind("<Enter>", on_enter)
    root.bind("<Leave>", on_leave)
    label.bind("<Enter>", on_enter)
    label.bind("<Leave>", on_leave)

    # Süre bitince tıklama / Esc ile kapat (sayarken yanlışlıkla kapanmasın)
    def dismiss(_e=None):
        if is_time_up:
            root.destroy()

    root.bind("<Button-1>", dismiss)
    root.bind("<Escape>", dismiss)

    def watch_parent():
        if not parent_alive():
            root.destroy()
            return
        root.after(500, watch_parent)

    root.after(0, watch_parent)

    end_time = time.time() + (minutes * 60)

    def start_strip(t0):
        nonlocal end_time
        end_time = t0 + minutes * 60
        if not strip:
            root.destroy()
            return
        root.deiconify()
        root.attributes("-topmost", True)
        update()


    def update():
        rem = int(end_time - time.time())
        if rem <= 0:
            nonlocal is_time_up
            is_time_up = True
            # SÜRE BİTTİ: ortada büyük vurgu plakası, mürekkep renginde çift çerçeve (mühür); yanıp sönme yok
            try:
                root.attributes("-alpha", 1.0)   # tam opak: alttaki oyun yazıya karışmasın
            except: pass

            # şerit kalkar; yerine eğik mühür (+ sıradaki satırı) çizilen saydam köşeli tuval.
            # Çizim bitene dek gizli (CJK yedek yazı tipi yüklemesi yavaş olabilir: yarım kare görünmesin)
            root.withdraw()
            border.destroy()
            _draw_timeup(root, sw, sh, done_text or "Süre bitti", next_text,
                         accent_color, accent_ink, sheet, text, rule, ui_family)
            root.update_idletasks()
            root.deiconify()
            root.attributes("-topmost", True)

            # Esc çalışsın diye odak al; api.py kapatamazsa kendiliğinden kapan
            root.focus_force()
            root.after(int(TIMEUP_AUTOCLOSE_SEC * 1000), root.destroy)
            return

        m = rem // 60
        s = rem % 60

        # son 60 sn: şerit vurgu rengine döner ("şimdi"); sayı zaten okunuyor, renk tek kanal değil
        if rem <= URGENT_SEC:
            paint(accent_color, accent_ink, accent_ink, accent_color, accent_ink)
        else:
            paint(sheet, text, text, rule, rule)

        label.config(text=f"{m:02d}:{s:02d}")
        root.after(200, update)

    if gate_dir:
        root.withdraw()
        _run_gate(root, gate_dir, start_strip, gate_label, gate_title, gate_dur, gate_hwnd,
                  num, mode, accent_color, accent_ink, ui_family, family,
                  wait_text=gate_wait, cancel_text=gate_cancel)
        root.mainloop()
        return
    if not strip:   # kapısız + şeritsiz: yapacak iş yok
        root.destroy()
        return
    update()
    root.mainloop()
