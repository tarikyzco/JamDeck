"""JamDeck-Guide.html içine gömülü ekran görüntülerini (const IMG = {...}) yeniler.

Kullanım (repo kökünden):
    node tools/capture_screens.mjs tr <ek-klasör>     # docs/*.png + rehbere özel ek kareler
    python tools/guide_images.py <ek-klasör>

Rehber tek dosyadır; görüntüler veri URL'si olarak gömülür. Kareler Türkçe arayüzden alınır
(rehberin tüm dilleri aynı kareleri kullanır).
"""
import base64
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDE = os.path.join(REPO, "JamDeck-Guide.html")

# rehberdeki anahtar -> (kaynak, dosya); kaynak "docs" ya da "extra" (capture_screens.mjs ek klasörü)
MAP = {
    "KURULUM": ("docs", "kurulum-temalar.png"),
    "ANA": ("docs", "indir.png"),
    "SUNUM": ("docs", "sunum.png"),
    "SIRA": ("docs", "sira-duzenle.png"),
    "SAHNE": ("docs", "sunum-sahne.png"),
    "ARA": ("docs", "ara-kart.png"),
    "OYLAMA": ("docs", "oylama.png"),
    "QR": ("extra", "qr.png"),
    "VOTER_D": ("docs", "telefon-oylama.png"),
    "MAKBUZ": ("docs", "telefon-makbuz.png"),
    "SONUC": ("docs", "sonuclar.png"),
    "KAPI": ("extra", "sonuc-kapi.png"),
    "TOREN": ("docs", "odul-toreni.png"),
    "TESLIM": ("extra", "kilavuz.png"),
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    extra = os.path.abspath(sys.argv[1])
    img = {}
    for key, (src, name) in MAP.items():
        path = os.path.join(REPO, "docs", name) if src == "docs" else os.path.join(extra, name)
        with open(path, "rb") as f:
            img[key] = "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")
    with open(GUIDE, encoding="utf-8", newline="") as f:
        html = f.read()
    new, n = re.subn(r"^const IMG=\{.*\};(?=\r?$)", lambda _m: "const IMG=" + json.dumps(img) + ";",
                     html, count=1, flags=re.M)
    if n != 1:
        sys.exit("JamDeck-Guide.html içinde 'const IMG={...};' satırı bulunamadı")
    with open(GUIDE, "w", encoding="utf-8", newline="") as f:
        f.write(new)
    print("%d görüntü gömüldü → %s" % (len(img), GUIDE))


if __name__ == "__main__":
    main()
