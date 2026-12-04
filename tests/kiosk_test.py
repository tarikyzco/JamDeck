"""Kiosk kilidi: tuş karar tablosu + gerçek klavye kancasının kurulup kaldırılması.
(Gerçek tuş basılmaz — Win tuşu sızarsa Başlat menüsü açılırdı.)
Çalıştır: python tests/kiosk_test.py"""
import sys
import time

sys.path.insert(0, "backend")
import kiosk  # noqa: E402
from kiosk import KioskLock, should_block  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


K = kiosk
chk("Win (sol) engellenir", should_block(K.VK_LWIN, False, False))
chk("Win (sağ) engellenir", should_block(K.VK_RWIN, False, False))
chk("Alt+Tab engellenir", should_block(K.VK_TAB, True, False))
chk("Alt+Esc engellenir", should_block(K.VK_ESCAPE, True, False))
chk("Alt+F4 engellenir", should_block(K.VK_F4, True, False))
chk("Ctrl+Esc engellenir", should_block(K.VK_ESCAPE, False, True))
chk("düz Tab serbest (oyun kontrolü)", not should_block(K.VK_TAB, False, False))
chk("düz Esc serbest (oyun menüsü)", not should_block(K.VK_ESCAPE, False, False))
chk("F4 tek başına serbest", not should_block(K.VK_F4, False, False))
chk("harf tuşu serbest", not should_block(0x41, True, True))

if sys.platform == "win32":
    k = KioskLock()
    chk("kanca kuruldu", k.start() is True and k.active)
    time.sleep(0.3)
    k.stop()
    chk("kanca kaldırıldı", not k.active)
    chk("tekrar kurulabilir", k.start() is True)
    k.stop()
    chk("ikinci kez kaldırıldı", not k.active)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
