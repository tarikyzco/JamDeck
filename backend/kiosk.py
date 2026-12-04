"""Kiosk kilidi — oyun oynanırken oyuncunun oyundan "kaçmasını" engeller.

Windows düşük seviyeli klavye kancası (WH_KEYBOARD_LL) ile şu tuşlar YUTULUR:
  Win (sol/sağ), Alt+Tab, Alt+Esc, Ctrl+Esc, Alt+F4
Ctrl+Alt+Del Windows tarafından korunur, engellenemez (bilinçli: son çare hep var).

ACİL ÇIKIŞ: Ctrl+Shift+F12 kilidi o oyun için hemen kaldırır.

Kanca kendi thread'inde, kendi mesaj döngüsüyle çalışır (LL kancası, kuran
thread'in mesaj pompalamasını şart koşar). Windows dışı sistemlerde no-op.
"""
import sys
import threading

VK_TAB, VK_ESCAPE, VK_F4, VK_F12 = 0x09, 0x1B, 0x73, 0x7B
VK_LWIN, VK_RWIN = 0x5B, 0x5C
VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
LLKHF_ALTDOWN = 0x20
WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
WM_QUIT = 0x0012


def should_block(vk, alt, ctrl):
    """Saf karar fonksiyonu (test edilebilir): bu tuş vuruşu yutulsun mu?"""
    if vk in (VK_LWIN, VK_RWIN):
        return True
    if alt and vk in (VK_TAB, VK_ESCAPE, VK_F4):
        return True
    if ctrl and vk == VK_ESCAPE:
        return True
    return False


class KioskLock:
    def __init__(self):
        self._thread = None
        self._thread_id = None
        self._ready = threading.Event()
        self.active = False
        self.released_by_user = False

    def start(self):
        if sys.platform != "win32" or self.active:
            return False
        self._ready.clear()
        self.released_by_user = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(2)
        return self.active

    def stop(self):
        if not self.active or self._thread_id is None:
            return
        try:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        except Exception:
            pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(2)

    def _run(self):
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                        ("dwExtraInfo", ctypes.c_size_t)]

        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.GetAsyncKeyState.restype = ctypes.c_short

        def down(vk):
            return bool(user32.GetAsyncKeyState(vk) & 0x8000)

        hook_holder = {}

        def proc(n_code, w_param, l_param):
            if n_code == 0 and w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
                kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = kb.vkCode
                alt = bool(kb.flags & LLKHF_ALTDOWN) or down(VK_MENU)
                ctrl = down(VK_CONTROL)
                if vk == VK_F12 and ctrl and down(VK_SHIFT):   # acil çıkış
                    self.released_by_user = True
                    user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
                    return user32.CallNextHookEx(hook_holder.get("h"), n_code, w_param, l_param)
                if should_block(vk, alt, ctrl):
                    return 1
            return user32.CallNextHookEx(hook_holder.get("h"), n_code, w_param, l_param)

        cb = HOOKPROC(proc)   # referans tutulmalı (GC kancayı düşürmesin)
        self._thread_id = kernel32.GetCurrentThreadId()
        h = user32.SetWindowsHookExW(WH_KEYBOARD_LL, cb, None, 0)
        if not h:
            self._ready.set()
            return
        hook_holder["h"] = h
        self.active = True
        self._ready.set()
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            user32.UnhookWindowsHookEx(h)
            self.active = False
            self._thread_id = None
