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


# Tabela görünümü: vurgu rengi düz plaka, üstünde siyah/beyaz (kontrastı yüksek olan) sıkışık rakam.
INK_DARK, INK_LIGHT = "#111312", "#ffffff"
DONE_BG, DONE_FG = "#f2f4f1", "#111312"     # süre dolunca plaka "mürekkebe" döner (sahnedeki gibi)
LOW_BG, LOW_FG = "#b3241b", "#ffffff"       # son 10 sn: kırmızı plaka (yanıp sönme yok)
# Barlow Condensed tk'da yoksa Windows'un sıkışık DIN benzeri Bahnschrift'ine, o da yoksa Segoe UI'ye düş
FONT_CANDIDATES = ("Barlow Condensed", "Bahnschrift SemiBold Condensed", "Bahnschrift", "Segoe UI Semibold", "Segoe UI")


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
    """Vurgu zemini üstündeki yazı: siyah/beyazdan kontrastı yüksek olan (index.html inkOn ile aynı)."""
    return INK_LIGHT if _contrast(bg, INK_LIGHT) > _contrast(bg, INK_DARK) else INK_DARK


def _valid_hex(c, fallback="#ff5a1f"):
    c = str(c or "").strip()
    body = c.lstrip("#")
    if len(body) in (3, 6) and all(ch in "0123456789abcdefABCDEF" for ch in body):
        return "#" + body
    return fallback


def _pick_font(root):
    try:
        from tkinter import font as tkfont
        fams = set(tkfont.families(root))
    except Exception:
        fams = set()
    for f in FONT_CANDIDATES:
        if f in fams:
            return f
    return "Segoe UI"


def run_overlay(minutes_str, accent_color="#ff5a1f", parent_pid=None, done_text=None):
    parent_alive = _parent_watcher(parent_pid)
    try:
        minutes = float(minutes_str)
    except Exception:
        minutes = 5
    accent_color = _valid_hex(accent_color)
    accent_ink = _ink_on(accent_color)

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    family = _pick_font(root)

    # düz vurgu plakası (gölge/parıltı/çerçeve yok)
    root.configure(bg=accent_color)
    try:
        root.attributes("-alpha", 0.95)
    except Exception:
        pass

    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    w = 132
    h = 44
    x = (sw - w) // 2
    root.geometry(f"{w}x{h}+{x}+0") # Snapped to top edge

    # eski adlar korunur (border/inner): artık ikisi de düz plaka
    border = tk.Frame(root, bg=accent_color, bd=0)
    border.pack(expand=True, fill="both")

    inner = tk.Frame(border, bg=accent_color)
    inner.pack(expand=True, fill="both")

    label = tk.Label(inner, text="", font=(family, 24, "bold"), fg=accent_ink, bg=accent_color)
    label.pack(expand=True, fill="both")

    def paint(bg, fg):
        for wdg in (root, border, inner):
            wdg.config(bg=bg)
        label.config(bg=bg, fg=fg)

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
            # SÜRE BİTTİ: ortada büyük plaka; sahnedeki gibi mürekkep zemine döner (parıltı/yanıp sönme yok)
            try:
                root.attributes("-alpha", 1.0)   # tam opak: alttaki oyun yazıya karışmasın
            except: pass

            gw = 800
            gh = 200
            gx = (sw - gw) // 2
            gy = (sh - gh) // 2
            root.geometry(f"{gw}x{gh}+{gx}+{gy}")

            paint(DONE_BG, DONE_FG)
            label.config(text=(done_text or "Süre bitti"), font=(family, 80, "bold"))

            # Esc çalışsın diye odak al; api.py kapatamazsa kendiliğinden kapan
            root.focus_force()
            root.after(int(TIMEUP_AUTOCLOSE_SEC * 1000), root.destroy)
            return
            
        m = rem // 60
        s = rem % 60
        
        # son 10 saniye: kırmızı plaka (sabit; renk tek başına değil, sayı zaten okunuyor)
        if rem <= 10:
            paint(LOW_BG, LOW_FG)
        else:
            paint(accent_color, accent_ink)

        label.config(text=f"{m:02d}:{s:02d}")
        root.after(200, update)

    update()
    root.mainloop()
