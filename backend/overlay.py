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


# Pusula görünümü (DESIGN-taslak-pusula §6 "Oyun üstü sayaç"): --sheet zeminli şerit, solda oyun
# numarası (Alfa 22), sağda kalan süre (Alfa 30). Son 60 sn'de zemin vurgu rengine döner (mühür
# mürekkebi yalnız "şimdi"yi işaretler); kırmızı/yanıp sönme yok.
INK_DARK, INK_LIGHT = "#141414", "#ffffff"
SHEET = {   # mod -> (zemin, yazı, ikincil yazı, ayırıcı çizgi)
    "light": ("#ffffff", "#17181c", "#5b5f69", "#c9ccd3"),
    "dark": ("#1b1d24", "#eceef2", "#a3a7b2", "#3a3d47"),
}
URGENT_SEC = 60
# Alfa Slab One tk'da yoksa (yalnız woff2 paketleniyor; GDI woff2 okuyamaz) en yakın kalın/sıkı yüz
NUM_FONTS = ("Alfa Slab One", "Segoe UI Black", "Arial Black", "Segoe UI")
UI_FONTS = ("Sora", "Segoe UI Semibold", "Segoe UI")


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


def _write_started(gate_dir, t0):
    """Başlama anını atomik yaz (api yarım dosya okumasın)."""
    try:
        tmp = os.path.join(gate_dir, "started.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(repr(t0))
        os.replace(tmp, os.path.join(gate_dir, "started"))
    except Exception:
        pass


def _run_gate(root, gate_dir, on_start, label, title, dur, hwnd, num, mode,
              accent, accent_ink, ui_family, num_family):
    """Oyunun monitörünü kaplayan, girdiyi oyuna geçirmeyen başlatma kapısı.

    İki pencere: soluk karbon perde (tüm monitör, tıklamaları yutar) + üstünde opak kâğıt plaka
    (oyun no · ad, vurgu renkli tek "Süreyi başlat" düğmesi, süre). İkisi de en üstte; oyun
    kendini öne iterse diye en üstte olma her 400 ms yeniden istenir.
    """
    sheet, text, muted, rule = SHEET.get(mode if mode in SHEET else "dark")
    mon = _game_monitor(hwnd)
    if mon is None:
        mon = (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    mx, my, mw, mh = mon
    done = {"v": False}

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
    inner = tk.Frame(plate, bg=sheet, padx=56, pady=40)
    inner.pack(padx=1, pady=1)

    head = " · ".join(x for x in (num, str(title or "").strip()) if x)
    if head:
        tk.Label(inner, text=head, bg=sheet, fg=muted, font=(ui_family, -20),
                 wraplength=min(900, mw - 200), justify="center").pack(pady=(0, 22))
    btn = tk.Label(inner, text=str(label or "Süreyi başlat"), bg=accent, fg=accent_ink,
                   font=(ui_family, -40, "bold"), padx=48, pady=20, cursor="hand2",
                   highlightthickness=0, bd=0)
    btn.pack()
    if dur:
        tk.Label(inner, text=str(dur), bg=sheet, fg=muted, font=(num_family, -26)).pack(pady=(22, 0))

    plate.update_idletasks()
    pw, ph = plate.winfo_reqwidth(), plate.winfo_reqheight()
    plate.geometry(f"{pw}x{ph}+{mx + (mw - pw) // 2}+{my + (mh - ph) // 2}")

    def start(_e=None, t0=None):
        if done["v"]:
            return "break"
        done["v"] = True
        t0 = t0 or time.time()
        _write_started(gate_dir, t0)
        for w in (plate, dim):
            try:
                w.destroy()
            except Exception:
                pass
        _focus_game(hwnd)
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
        try:
            dim.attributes("-topmost", True)
            plate.attributes("-topmost", True)
            dim.lift()
            plate.lift()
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
                 "gate", "gate-label", "gate-title", "gate-dur", "gate-hwnd", "strip")


def overlay_argv(minutes, accent, parent_pid=None, done_text=None, number=None, mode=None,
                 gate=None, gate_label=None, gate_title=None, gate_dur=None, gate_hwnd=None, strip=None):
    """`--overlay`'den SONRA gelecek argümanlar: adlı ve `--ad=değer` biçiminde.

    Konumsal biçim kırılgandı (done_text isteğe bağlı olduğundan ondan sonra gelen her şey
    kayardı). `=` biçimi, "-" ile başlayan değerleri (ör. yerelleştirilmiş metin) de güvenle taşır.
    Boş/None değerler hiç yazılmaz.
    """
    vals = {"minutes": minutes, "accent": accent, "parent": parent_pid,
            "done": done_text, "number": number, "mode": mode,
            "gate": gate, "gate-label": gate_label, "gate-title": gate_title, "gate-dur": gate_dur,
            "gate-hwnd": gate_hwnd, "strip": None if strip is None else int(bool(strip))}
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
           "gate_hwnd": None, "strip": True}
    key_of = {"minutes": "minutes_str", "accent": "accent_color", "parent": "parent_pid",
              "done": "done_text", "number": "number", "mode": "mode",
              "gate": "gate_dir", "gate-label": "gate_label", "gate-title": "gate_title",
              "gate-dur": "gate_dur", "gate-hwnd": "gate_hwnd", "strip": "strip"}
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
    return out


def run_overlay(minutes_str, accent_color="#ff5a1f", parent_pid=None, done_text=None,
                number=None, mode=None, gate_dir=None, gate_label=None, gate_title=None,
                gate_dur=None, gate_hwnd=None, strip=True):
    """Oyunun üstünde kalan süre şeridi (+ isteğe bağlı başlatma kapısı).

    number: sahnedeki oyunun sıra numarası (isteğe bağlı; verilmezse yalnız süre görünür).
    mode: "light" | "dark" düzenleyici teması (verilmezse koyu karbon şerit: oyun üstünde sakin durur).
    gate_dir: verilirse önce oyunun ekranını kaplayan "Süreyi başlat" kapısı çıkar; süre ancak
      düğmeye (ya da Enter/Boşluk) basınca ya da api gate_dir/start.req yazınca başlar. Başlama
      anı gate_dir/started dosyasına (epoch sn) yazılır — api asıl zamanlayıcıyı buradan başlatır.
    strip: False → kapıdan sonra şerit gösterilmez, süreç kapı geçilince çıkar.
    """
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

    _load_private_fonts()
    root = tk.Tk()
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
    w = 200 if num else 150
    h = 64
    x = (sw - w) // 2
    root.geometry(f"{w}x{h}+{x}+0") # Snapped to top edge

    # eski adlar korunur (border/inner): border = 1 px kenar çizgisi, inner = kâğıt
    border = tk.Frame(root, bg=rule, bd=0)
    border.pack(expand=True, fill="both")

    inner = tk.Frame(border, bg=sheet)
    inner.pack(expand=True, fill="both", padx=1, pady=(0, 1))

    # süre etiketi İLK çocuk: overlay_test tıklamayı inner'ın ilk çocuğuna üretir (gerçek tıklama da oraya düşer)
    label = tk.Label(inner, text="", font=(family, -30), fg=text, bg=sheet)
    num_label = tk.Label(inner, text=num, font=(family, -22), fg=muted, bg=sheet)
    sep = tk.Frame(inner, bg=rule, width=1)
    label.pack(side="left", expand=True, fill="both")
    if num:
        num_label.pack(side="left", fill="y", padx=(12, 0), before=label)
        sep.pack(side="left", fill="y", pady=14, padx=(10, 0), before=label)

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

            gw = 800
            gh = 200
            gx = (sw - gw) // 2
            gy = (sh - gh) // 2
            root.geometry(f"{gw}x{gh}+{gx}+{gy}")

            num_label.pack_forget()
            sep.pack_forget()
            paint(accent_color, accent_ink, accent_ink, accent_ink, accent_ink)
            border.pack_configure(padx=10, pady=10)
            inner.pack_configure(padx=4, pady=4)
            label.config(text=(done_text or "Süre bitti"), font=(ui_family, -64, "bold"))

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
            paint(sheet, text, muted, rule, rule)

        label.config(text=f"{m:02d}:{s:02d}")
        root.after(200, update)

    if gate_dir:
        root.withdraw()
        _run_gate(root, gate_dir, start_strip, gate_label, gate_title, gate_dur, gate_hwnd,
                  num, mode, accent_color, accent_ink, ui_family, family)
        root.mainloop()
        return
    if not strip:   # kapısız + şeritsiz: yapacak iş yok
        root.destroy()
        return
    update()
    root.mainloop()
