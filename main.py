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


# itch.io API anahtarı alt sürece KOMUT SATIRINDA değil bu ortam değişkeninde gelir (komut satırı
# görev yöneticisinde / süreç listesinde herkese görünür). backend/api.py ITCH_KEY_ENV ile aynı ad.
ITCH_KEY_ENV = "JAMDECK_ITCH_KEY"


def take_itch_key(argv):
    """Ortamdaki anahtarı al, ortamdan SİL (itch-dl'ın açacağı başka süreçlere geçmesin) ve itch-dl'ın
    kendi argüman ayrıştırıcısına süreç İÇİNDE ver (sys.argv bu sürecin işletim sistemi komut satırını
    değiştirmez). Ortamda anahtar yoksa eski "--api-key <anahtar>" çağrısı olduğu gibi çalışır.
    Döner: (itch-dl argv'si, anahtar ya da None)."""
    key = os.environ.pop(ITCH_KEY_ENV, None)
    key = (key or "").strip() or None
    if key and "--api-key" not in argv:
        argv = list(argv) + ["--api-key", key]
    return argv, key


def _redact(text, key):
    return text.replace(key, "***") if key and text else text


def run_itch_dl(key=None):
    """Gömülü itch-dl'ı çalıştır. Pencere modlu exe'de yakalanmayan hata, ekrana
    'Unhandled exception in script' penceresi açar → hatayı stdout'a (JamDeck
    konsoluna) yaz ve çıkış kodu 1 dön; pencere çıkmaz. Hata metnindeki API anahtarı maskelenir."""
    tolerate_unknown_infobox()
    try:
        from itch_dl.cli import run as _itch_run
        return _itch_run()
    except SystemExit as e:
        if isinstance(e.code, str):          # itch-dl hata mesajı (sys.exit("…")) → maskeli yaz
            print(_redact(e.code, key), file=sys.stderr, flush=True)
            raise SystemExit(1)
        raise
    except BaseException:
        import traceback
        sys.stdout.write(_redact(traceback.format_exc(), key))
        sys.stdout.flush()
        return 1


def main():
    # GÖMÜLÜ itch-dl: frozen exe kendini bu argümanla yeniden çağırır → harici
    # "itch-dl" CLI'ına (pip kurulumu) gerek kalmaz, her sistemde çalışır.
    if len(sys.argv) > 1 and sys.argv[1] == "__itch-dl__":
        args, key = take_itch_key(sys.argv[2:])
        sys.argv = ["itch-dl"] + args
        sys.exit(run_itch_dl(key))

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
    try:    # ana pencere kapanınca ayrı sayaç penceresi de kapansın
        window.events.closed += api._close_countdown_window
    except Exception:
        pass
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
