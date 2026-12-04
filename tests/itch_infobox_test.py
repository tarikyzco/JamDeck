"""itch.io bilgi kutusu dayanıklılığı.
itch.io sayfalara yeni satır ("Jams" gibi) ekleyince itch-dl NotImplementedError ile
TÜM indirmeyi durduruyordu. Kontroller:
  - kurulu itch-dl "Jams" satırını tanıyor (>=1.0.1)
  - JamDeck koruması tanınmayan satırı atlıyor, indirme sürüyor
  - yakalanmayan hata pencere açmaz: konsola yazılır, çıkış kodu 1
Çalıştır: python tests/itch_infobox_test.py"""
import io
import os
import subprocess
import sys

sys.path.insert(0, ".")
import main  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


HTML = """<div class="game_info_panel_widget"><table>
<tr><td>Status</td><td><a href="#">Released</a></td></tr>
<tr><td>Jams</td><td><a href="https://itch.io/jam/ayazjam">Ayaz Jam</a></td></tr>
<tr><td>Yepyeni Satir 2027</td><td>bilinmeyen içerik</td></tr>
<tr><td>Genre</td><td><a href="https://itch.io/games/genre-action">Action</a></td></tr>
</table></div>"""

from itch_dl import infobox  # noqa: E402

panel = BeautifulSoup(HTML, "lxml").find("div")
chk("itch-dl 'Jams' satırını tanıyor",
    infobox.parse_tr("Jams", BeautifulSoup('<td><a href="https://itch.io/jam/x">X</a></td>', "lxml").td)
    == ("jams", {"X": "https://itch.io/jam/x"}))

try:
    infobox.parse_infobox(panel)
    chk("korumasız: bilinmeyen satır hata veriyor (beklenen)", False, "hata yükselmedi")
except NotImplementedError:
    chk("korumasız: bilinmeyen satır hata veriyor (beklenen)", True)

main.tolerate_unknown_infobox()
main.tolerate_unknown_infobox()   # iki kez çağrılsa da tek sarmalama
out = io.StringIO()
_stdout, sys.stdout = sys.stdout, out
try:
    meta = infobox.parse_infobox(panel)
finally:
    sys.stdout = _stdout
chk("korumalı: bilinmeyen satır atlandı, kalanlar okundu",
    meta.get("status") == "Released" and "jams" in meta and meta.get("genre") == {"Action": "https://itch.io/games/genre-action"},
    str(dict(meta)))
chk("korumalı: atlanan satır konsola yazıldı", "Yepyeni Satir 2027" in out.getvalue(), out.getvalue().strip())
chk("koruma tek katman", getattr(infobox.parse_tr, "_jamdeck_tolerant", False)
    and not getattr(getattr(infobox.parse_tr, "__wrapped__", None), "_jamdeck_tolerant", False))

# yakalanmayan hata → pencere değil, konsol + çıkış kodu 1 (geçersiz URL ile)
r = subprocess.run([sys.executable, "main.py", "__itch-dl__", "bu-bir-url-degil", "--api-key", "x"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                   env={**os.environ, "PYTHONIOENCODING": "utf-8"})
chk("geçersiz girdide çıkış kodu ≠ 0 (çökme penceresi yok)", r.returncode != 0, f"rc={r.returncode}")
chk("hata metni konsolda", len((r.stdout or "") + (r.stderr or "")) > 0)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
