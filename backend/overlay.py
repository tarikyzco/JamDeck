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


def run_overlay(minutes_str, accent_color="#ff5a1f", parent_pid=None, done_text=None,
                number=None, mode=None):
    """Oyunun üstünde kalan süre şeridi.

    number: sahnedeki oyunun sıra numarası (isteğe bağlı; verilmezse yalnız süre görünür).
    mode: "light" | "dark" düzenleyici teması (verilmezse koyu karbon şerit: oyun üstünde sakin durur).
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

    update()
    root.mainloop()
