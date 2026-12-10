import os
import sys
import ctypes
from pathlib import Path


def resource_path(relative: str) -> Path:
    try:
        base = Path(sys._MEIPASS)
    except AttributeError:
        base = Path(os.path.abspath(__file__)).parent
    return base / relative


def tolerate_unknown_infobox():
    """itch.io oyun sayfalarındaki bilgi kutusuna zaman zaman YENİ satırlar ekler
    (2026'da "Jams" eklendi). itch-dl tanımadığı satırda NotImplementedError ile
    TÜM indirmeyi durdurur. Bu satırlar yalnız ek bilgidir (indirilecek dosyayı
    etkilemez) → tanınmayanı atla, indirme sürsün."""
    try:
        from itch_dl import infobox
    except Exception:
        return
    orig = infobox.parse_tr
    if getattr(orig, "_jamdeck_tolerant", False):
        return

    def parse_tr(name, content):
        try:
            return orig(name, content)
        except NotImplementedError:
            print(f"[JamDeck] itch.io bilgi satırı atlandı: {name!r}", flush=True)
            return None

    parse_tr._jamdeck_tolerant = True
    infobox.parse_tr = parse_tr


def run_itch_dl():
    """Gömülü itch-dl'ı çalıştır. Pencere modlu exe'de yakalanmayan hata, ekrana
    'Unhandled exception in script' penceresi açar → hatayı stdout'a (JamDeck
    konsoluna) yaz ve çıkış kodu 1 dön; pencere çıkmaz."""
    tolerate_unknown_infobox()
    try:
        from itch_dl.cli import run as _itch_run
        return _itch_run()
    except SystemExit:
        raise
    except BaseException:
        import traceback
        traceback.print_exc(file=sys.stdout)
        sys.stdout.flush()
        return 1


def main():
    # GÖMÜLÜ itch-dl: frozen exe kendini bu argümanla yeniden çağırır → harici
    # "itch-dl" CLI'ına (pip kurulumu) gerek kalmaz, her sistemde çalışır.
    if len(sys.argv) > 1 and sys.argv[1] == "__itch-dl__":
        sys.argv = ["itch-dl"] + sys.argv[2:]
        sys.exit(run_itch_dl())

    if len(sys.argv) > 1 and sys.argv[1] == "--overlay":
        from backend.overlay import run_overlay, parse_overlay_argv
        if sys.argv[2:] == ["--warmup"]:     # açılışta ısıtma: pencere göstermeden çık
            run_overlay("0", warmup=True)
            return
        # adlı bayraklar (--minutes= --accent= --parent= --done= --number= --mode=); eski konumsal
        # biçim de çalışır. parent: ana sürecin pid'i — JamDeck kapanır/çökerse sayaç sahipsiz kalmasın
        run_overlay(**parse_overlay_argv(sys.argv[2:]))
        return

    # High-DPI awareness (Windows)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    # Görev çubuğu kimliği: pencereyi exe'nin ikon kaynağıyla açıkça eşler →
    # görev çubuğunda doğru ve NET ikon (jenerik/yanlış ikon riskini keser).
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("tarikyzco.JamDeck")
    except Exception:
        pass

    import webview
    from backend.api import JamDeckAPI

    api = JamDeckAPI()
    # oyun üstü kapı/şerit alt sürecini önceden ısıt (ilk sunumda soğuk açılış + antivirüs taraması yok)
    api._prewarm_overlay()
    html_path = resource_path("frontend/index.html")

    window = webview.create_window(
        title="JamDeck — Game Jam Launcher",
        url=html_path.as_uri(),
        js_api=api,
        width=1400,
        height=900,
        min_size=(1100, 680),
        resizable=True,
        maximized=True,
        text_select=False,
    )
    api.set_window(window)
    # gui="edgechromium" ZORUNLU: WebView2 yoksa pywebview sessizce eski IE/MSHTML
    # motoruna düşüp modern JS'i çalıştıramaz (siyah ekran / kilitlenme). edgechromium
    # zorlanınca WebView2 eksikse net hata verir (kurulum WebView2'yi zaten yükler).
    try:
        try:
            webview.start(gui="edgechromium", debug="--debug" in sys.argv)
        except Exception:
            webview.start(debug="--debug" in sys.argv)   # son çare: varsayılan motor
    finally:
        # pencere kapandı: oyları diske yaz, Funnel'ı kapat, oyunu/sayacı kapat
        api.shutdown()


if __name__ == "__main__":
    main()
