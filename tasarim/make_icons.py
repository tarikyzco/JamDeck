"""JamDeck ikon/favikon üreticisi (tek seferlik, logo değişince yeniden çalıştır).

Kaynak: kök `JamDeck.png` (şeffaf; üstte maskot, altta 'JamDeck' yazısı).
Üretir:
  - JamDeck.ico            -> SADECE maskot, kareye padlenmiş, çoklu boyut
                              [16,24,32,48,64,128,256] (görev çubuğunda NET).
  - tasarim/jamdeck-mascot-512.png  -> kare maskot (favikon/UI türev kaynağı).
  - stdout'a favikon (32px maskot) ve hero (tam logo) base64 data-URI'larını basar
    -> HTML head'lerine elle gömülür.

Çalıştırma:  python tasarim/make_icons.py
"""
import base64
import io
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "JamDeck.png"
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
MARGIN = -0.14  # negatif = içeri zoom; maskot kareyi komşu görev-çubuğu ikonları
                # gibi dolu kaplar (boş köşeler kırpılır, kart/kutu korunur)


def _square(img: Image.Image, margin: float = MARGIN) -> Image.Image:
    """Görüntüyü tight bbox'a kırpıp şeffaf kareye ortalar.
    margin > 0 : kenar payı bırakır (ikon küçülür).
    margin < 0 : içeri zoom yapar (kenarlardaki boş/şekil köşeleri kırpılır,
                 maskot kareyi daha dolu kaplar -> görev çubuğunda büyük durur)."""
    img = img.crop(img.getbbox())
    w, h = img.size
    side = int(round(max(w, h) * (1 + margin * 2)))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - w) // 2, (side - h) // 2), img)
    return canvas


def main():
    im = Image.open(SRC).convert("RGBA")
    w, h = im.size

    # Maskot = yazının üstündeki bölge. Maskot ile yazı arası boşluk ~y1400-1470.
    # Üst %74'ü al, sonra getbbox ile maskotu sıkıca kırp.
    mascot_region = im.crop((0, 0, w, int(h * 0.74)))
    mascot = _square(mascot_region)

    # 1) Kare maskot kaynağı (512)
    mascot_512 = mascot.resize((512, 512), Image.LANCZOS)
    mascot_512.save(ROOT / "tasarim" / "jamdeck-mascot-512.png")

    # 2) Çoklu boyut .ico — Pillow her boyutu tam boy kare maskottan LANCZOS
    #    (thumbnail) ile üretir; Windows en yakın boyutu seçer, yeniden
    #    ölçeklemez -> NET görev çubuğu. Kaynak >=256 olduğu için upscale yok.
    mascot.save(
        ROOT / "JamDeck.ico",
        format="ICO",
        sizes=[(s, s) for s in ICO_SIZES],
    )

    # 3) Favikon data-URI (32px maskot)
    buf = io.BytesIO()
    mascot.resize((32, 32), Image.LANCZOS).save(buf, format="PNG")
    fav32 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    # 4) Hero/README tam logo data-URI (genişlik 256, oran korunur)
    full = im.crop(im.getbbox())
    fw, fh = full.size
    full_256 = full.resize((256, int(256 * fh / fw)), Image.LANCZOS)
    buf2 = io.BytesIO()
    full_256.save(buf2, format="PNG")
    hero = "data:image/png;base64," + base64.b64encode(buf2.getvalue()).decode()

    print("=== ICO sizes ===")
    print(sorted(Image.open(ROOT / "JamDeck.ico").ico.sizes()))
    print("\n=== FAVICON_32_DATAURI (len {}) ===".format(len(fav32)))
    print(fav32)
    print("\n=== HERO_FULL_DATAURI (len {}) ===".format(len(hero)))
    print(hero)

    # Data-URI'ları entegrasyonda kolay okumak için dosyaya da yaz.
    out = ROOT / "tasarim" / "_datauris.txt"
    out.write_text("FAVICON_32=" + fav32 + "\n\nHERO_FULL=" + hero + "\n", encoding="utf-8")
    print("\nYazıldı:", out)


if __name__ == "__main__":
    main()
