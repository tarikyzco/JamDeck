import base64
import urllib.parse
import copy
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from difflib import SequenceMatcher
from pathlib import Path

APP_DIR = Path(os.path.dirname(os.path.abspath(__file__)))  # paket içi (salt-okunur) kaynaklar


def data_dir() -> Path:
    """Yazılabilir kullanıcı verisi yolu — frozen (.exe) build'de _internal'a YAZILMAZ.
    Tüm config/oy/erişim/log dosyaları burada yaşar: %LOCALAPPDATA%\\JamDeck\\data.
    (Kök neden: PyInstaller _internal dizini yazmaya kapalı → FileNotFoundError →
    PyWebView köprüsünde sessizce yutulup UI'ı sonsuza dek asıyordu.)"""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "JamDeck", "data")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return Path(d)


DATA_DIR = data_dir()


def _migrate_state_file(name: str):
    """Eski sürüm dosyasını (backend yanı) yeni veri dizinine bir kez taşı/kopyala."""
    new = DATA_DIR / name
    if new.exists():
        return
    old = APP_DIR / name
    try:
        if old.exists() and old.resolve() != new.resolve():
            shutil.copy2(old, new)
    except OSError:
        pass


for _f in ("jam_settings.json", "game_overrides.json", "votes.json", "access.json"):
    _migrate_state_file(_f)

CONFIG_FILE = DATA_DIR / "jam_settings.json"


def _i18n_file() -> Path:
    """Tek kaynak çeviri dosyası — dev'de proje kökü/frontend, frozen'da _MEIPASS/frontend."""
    base = Path(getattr(sys, "_MEIPASS", APP_DIR.parent))
    return base / "frontend" / "i18n.js"


_I18N_CACHE = None


def load_i18n() -> dict:
    """frontend/i18n.js'i (lang -> {app, voter, countdown}) önbellekli döndürür.

    Dosya tek kaynaktır; tarayıcı <script src> ile, Python ise `window... = {…};`
    sarmalayıcısının içindeki JSON gövdesini ayıklayarak okur.
    """
    global _I18N_CACHE
    if _I18N_CACHE is None:
        try:
            with open(_i18n_file(), "r", encoding="utf-8") as f:
                txt = f.read()
            _I18N_CACHE = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
        except Exception:
            _I18N_CACHE = {}
    return _I18N_CACHE


def i18n_section(section: str, lang: str) -> dict:
    """Belirli bir bölümü (app/voter/countdown) verilen dil için döndürür; tr'ye düşer."""
    data = load_i18n()
    src = data.get(lang) or data.get("tr") or {}
    return src.get(section, {})


def localize_vote_defaults(voting_cfg: dict, lang: str) -> dict:
    """Varsayılan kategori/grup etiketlerini verilen dile çevirir (yerinde).

    Bir etiket, herhangi bir dildeki varsayılana eşitse 'değiştirilmemiş varsayılan'
    sayılır ve o anki dile çevrilir; kullanıcının yazdığı özel adlar korunur.
    """
    if not voting_cfg:
        return voting_cfg
    data = load_i18n()
    cat_sets, grp_sets = {}, {}
    for d in data.values():
        vd = (d or {}).get("vote_defaults", {})
        for cid, lbl in (vd.get("cat") or {}).items():
            cat_sets.setdefault(cid, set()).add(lbl)
        for gid, lbl in (vd.get("grp") or {}).items():
            grp_sets.setdefault(gid, set()).add(lbl)
    cur = (data.get(lang) or data.get("tr") or {}).get("vote_defaults", {})
    cur_cat, cur_grp = cur.get("cat", {}), cur.get("grp", {})
    for c in voting_cfg.get("categories", []) or []:
        cid = c.get("id")
        if cid in cat_sets and c.get("label") in cat_sets[cid] and cid in cur_cat:
            c["label"] = cur_cat[cid]
    for gid, g in (voting_cfg.get("groups", {}) or {}).items():
        if gid in grp_sets and (g or {}).get("label") in grp_sets[gid] and gid in cur_grp:
            g["label"] = cur_grp[gid]
    return voting_cfg

# Çıkarma/düzenleme/sınıflandırma hattı ayrı modülde (backend/organize.py)
try:
    from backend import organize as ORG
except ImportError:  # backend/ doğrudan sys.path'teyse
    import organize as ORG
BANNED_EXES = ORG.BANNED_EXES

DEFAULT_CONFIG = {
    "jam": {
        "name": "My Game Jam",
        "tagline": "Game Jam",
        "logo": None,
        "background": None,
        "language": "tr",
        "nameFont": "",
        "taglineFont": "",
    },
    "theme": {
        "preset": "studio",
        "colors": {
            "bg": "#000000", "bg2": "#0a0a0a", "surface": "#0a0a0a",
            "surface2": "#171717", "border": "#262626",
            "accent": "#ededed", "accent2": "#3b82f6",
            "text": "#ededed", "textMuted": "#a1a1a1",
            "success": "#22c55e", "warning": "#f59e0b", "error": "#ef4444",
        },
        "radius": 8,
        "glow": 0.0,
    },
    "effect": {"name": "snow", "intensity": 150, "enabled": True},
    "launcher": {
        "defaultMinutes": 5,
        "onTimeUp": "kill",
        "killDelay": 5,
        "timerOverlay": True,
        "nextSound": True,         # sahnede sıradaki oyunun kartı gelince kısa geçiş sesi
        "kioskLock": True,
        "forceFullscreen": True,   # motor bayrağı + kenarlıksız tam ekran zorlaması (oyun bazında kapatılabilir)
    },
    "paths": {"gamesDir": str(Path.home() / "JamGames")},
    # itch.io indirme alanları — boş başlar, kullanıcı girince hatırlanır
    "itch": {"jamUrl": "", "apiKey": ""},
    # İndir ekranı: indirme bitince (çıkarmadan önce) ham arşivleri "<oyunklasörü>-yedek"e kopyala
    "backup": {"keep": False},
    "voting": {
        "enabled": False,
        "port": 8770,
        "mode": "internet",   # "internet" (önerilen) | "lan" — Başlat'ta hangi yol
        "scale": 10,
        "categories": [
            {"id": "overall",     "label": "Genel",        "weight": 30, "enabled": True},
            {"id": "fun",         "label": "Eğlence",      "weight": 25, "enabled": True},
            {"id": "theme",       "label": "Tema Uyumu",   "weight": 15, "enabled": True, "multiplier": True},
            {"id": "originality", "label": "Özgünlük",     "weight": 12, "enabled": True},
            {"id": "art",         "label": "Görsel/Sanat", "weight": 10, "enabled": True},
            {"id": "audio",       "label": "Ses/Müzik",    "weight": 8,  "enabled": True},
        ],
        "groups": {
            "jury":     {"enabled": True, "weight": 60, "label": "Jüri",
                         "access": "codes", "pin": "", "limit": 5,  "codeCount": 5},
            "audience": {"enabled": True, "weight": 25, "label": "Seyirci",
                         "access": "open",  "pin": "", "limit": 0,  "codeCount": 0},
            "team":     {"enabled": True, "weight": 15, "label": "Ekip",
                         "access": "codes", "pin": "", "limit": 30, "codeCount": 30},
        },
        # per-IP rate limit on vote/access POSTs (anti-spam, mainly for open audience)
        "rateLimit": {"enabled": True, "windowSec": 10, "max": 8},
    },
    # Teslim Kılavuzu metin override'ları; boş = yerleşik i18n varsayılanları
    "guide": {},
    # Geri sayım sahnesi (mekan ekranı): armed=True iken başlamaya 10 dk kala
    # uygulama hangi ekranda olursa olsun tam ekran sahneye geçer
    "countdown": {
        "armed": False,
        "startAt": "",          # ISO "YYYY-MM-DDTHH:MM" (datetime-local değeri)
        "durationHours": 48,
        "style": "tabela",      # tabela (varsayılan) | neon | minimal | segment | flip | terminal | pixel | glitch | hpbar | ice — kayıtlı değer korunur
        "logoLeft": None,       # dataUrl; None = boş
        "logoCenter": None,     # None -> jam.logo kullanılır
        "logoRight": None,
        "lan": False,           # True → OBS sayfası ağdaki diğer cihazlara da açık
        "background": None,     # dataUrl; None = tema arka planı
        "bgDim": 22,            # arka plan fotoğrafı karartma % (0–80)
        "bgBright": 100,        # arka plan fotoğrafı parlaklık % (50–200)
        "showPhase": True,      # sayacın üstündeki "KALAN SÜRE / BAŞLAMASINA" yazısı
        "clockSize": 100,       # sayaç boyutu % (otomatik sığdırmaya göre, 30–130)
        "clockX": 0,            # yatay kaydırma, ekran genişliğinin %'si (-45..45)
        "clockY": 0,            # dikey kaydırma, ekran yüksekliğinin %'si (-70..70, eksi = yukarı)
    },
    # Güncelleme: GitHub Releases'tan denetle/indir/kur (repo version.py'de gömülü)
    "update": {"auto": True},
    # Sunum programının düzenlenmiş sırası (oyun kimlikleri). Boş = tarama sırası.
    # Yeni taranan oyunlar sona eklenir, silinenler düşer; dışa/içe aktarmaya dahildir.
    "presentation": {"order": []},
}


# itch.io API anahtarı itch-dl alt sürecine bu ortam değişkeniyle gider (komut satırı süreç listesinde
# herkese görünür). main.py ITCH_KEY_ENV ile aynı ad; yalnız o alt sürecin ortamına yazılır.
ITCH_KEY_ENV = "JAMDECK_ITCH_KEY"


def _redact_key(text, key):
    """Anahtar hiçbir log/konsol/hata metnine çıkmasın (itch-dl çıktısı ya da traceback içerse bile)."""
    if not key or text is None:
        return text
    return str(text).replace(key, "***")


def voting_weights_all_zero(voting):
    """Açık oy gruplarının HEPSİNİN ağırlığı 0 mı? (her oyun 0 puan alır → oylama başlatılamaz).
    Kapalı gruplar sayılmaz; açık grup yoksa False (bu karar kapsamı dışında, eski davranış)."""
    groups = (voting or {}).get("groups") if isinstance(voting, dict) else None
    if not isinstance(groups, dict):
        return False
    live = [g for g in groups.values() if isinstance(g, dict) and g.get("enabled", True)]
    if not live:
        return False
    for g in live:
        try:
            w = float(g.get("weight", 0) or 0)
        except (TypeError, ValueError):
            w = 0.0
        if w == w and w > 0:
            return False
    return True


# Dışa aktarılan (paylaşılan) ayar dosyasına GİRMEYEN alanlar: bu bilgisayara / kişilere ait ya da sır.
_EXPORT_GROUP_PRIVATE = ("pin", "names")
_SECRET_KEY_RE = re.compile(r"token|secret|password|apikey|api_key", re.I)


def _scrub_secrets(obj):
    """Ayar ağacında adı sır gibi görünen (token/secret/password/apiKey) alanları boşalt."""
    if isinstance(obj, dict):
        return {k: ("" if (isinstance(k, str) and _SECRET_KEY_RE.search(k) and isinstance(v, (str, int, float)))
                    else _scrub_secrets(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_scrub_secrets(x) for x in obj]
    return obj


def _deep_merge(base, override):
    result = dict(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def _hex_lum(hex_color):
    c = str(hex_color or "").strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def resolve_ui_mode(theme):
    """Arayüzün geçerli açık/koyu modu — frontend applyConfig/applyTheme ile aynı öncelik:
    theme.uiMode (bant düğmesi) > hazır temanın modu (themeFromPreset theme.mode'a yazar) >
    özel renklerde zemin parlaklığı > "dark"."""
    theme = theme if isinstance(theme, dict) else {}
    if theme.get("uiMode") in ("light", "dark"):
        return theme["uiMode"]
    preset = theme.get("preset")
    if preset and preset != "custom" and theme.get("mode") in ("light", "dark"):
        return theme["mode"]
    lum = _hex_lum((theme.get("colors") or {}).get("bg"))
    if lum is not None:
        return "light" if lum > 0.5 else "dark"
    return theme.get("mode") if theme.get("mode") in ("light", "dark") else "dark"


def _overlay_number(n):
    """Sunum sıra numarası → şerit için iki haneli metin; geçersizse None."""
    try:
        v = int(str(n).strip())
    except (TypeError, ValueError):
        return None
    return f"{v:02d}" if 0 < v < 1000 else None


def _fmt_minutes(total_secs, unit):
    """Kapıdaki süre etiketi: tam dakika → "5 dk"; küsuratlı → dilden bağımsız "1:30"."""
    total_secs = max(0, int(total_secs))
    if total_secs and total_secs % 60 == 0:
        return f"{total_secs // 60} {unit}".strip()
    return f"{total_secs // 60}:{total_secs % 60:02d}"


def jam_theme_text(jam):
    """Sayaç sahnesindeki "Tema: …" satırı: Kurulum'daki "Tema / slogan" alanı.
    Boş ya da dokunulmamış varsayılan ("Game Jam") ise satır gösterilmez."""
    tag = str((jam or {}).get("tagline") or "").strip()
    return "" if tag == DEFAULT_CONFIG["jam"]["tagline"] else tag


try:
    from backend.overlay import overlay_argv
except ImportError:  # backend/ doğrudan sys.path'teyse
    from overlay import overlay_argv
try:
    from backend import fullscreen as FS
except ImportError:
    import fullscreen as FS


ARCHIVE_EXTS = ORG.ARCHIVE_EXTS
_TAR_EXTS = ORG._TAR_EXTS
_NO_WINDOW = ORG._NO_WINDOW
_find_winrar = ORG.find_winrar
_find_7zip = ORG.find_7zip


def _extract_archive(arch, dest, sevenzip=None, winrar=None):
    """Geriye uyumlu: arşivi dest'e güvenle çıkar (staging → üzerine yazmadan yerleştir).
    Arşivi SİLMEZ. True = bir şey çıkarıldı ve yerleştirildi. Asıl hat: backend/organize.py."""
    res, placed = ORG.extract_into(arch, dest, sevenzip, winrar, merge=True)
    return bool(res.ok and placed)


def _itch_url_label(url):
    """https://dev.itch.io/oyun-adi → 'oyun adi (dev)' — indirme kartındaki 'şu an' yazısı."""
    try:
        from urllib.parse import urlparse
        u = urlparse(url)
        dev = (u.hostname or "").split(".")[0]
        slug = (u.path.strip("/").split("/") or [""])[-1].replace("-", " ").strip()
        return (f"{slug} ({dev})" if slug and dev else (slug or dev or url))[:60]
    except Exception:
        return url[:60]


_ITCH_SLUG_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
_URL_JUNK_RE = re.compile(r"[​⁠﻿\s]+")
_JAM_EXAMPLE = "https://itch.io/jam/gmtk-2024"
_URL_WRAP = "\"'<>()[]{}“”‘’«»„"


def check_itch_url(raw):
    """Kullanıcının yapıştırdığı adresi itch-dl'a vermeden ÖNCE denetle ve temizle.

    Dönüş: {"ok": True, "url": temiz_adres, "kind": "jam" | "game" | "file"} ya da
           {"ok": False, "error": kod, "message": kullanıcıya dönük metin}.

    Neden: itch-dl her itch.io adresini kabul eder — etiket/tarama sayfası (/games/...)
    binlerce oyunu RSS sayfalarını sonuna dek gezip indirir, geliştirici sayfası onun TÜM
    oyunlarını, /my-purchases satın alınan her şeyi indirir. Şemasız ("itch.io/jam/x") ya da
    büyük harfli ("HTTPS://", "ITCH.IO") adreste ise traceback ile düşer. JamDeck jam aracıdır:
    jam sayfası (ve geç gelen tek oyun için oyun sayfası) kabul edilir; sorgu/çapa/alt yol
    (/entries?sort=..#top, /rate/123) atılır."""
    plain = str(raw or "").strip().strip("\"'<>").strip()
    # itch-dl yerel bir entries.json / URL listesi dosyasını da kabul eder (çevrimdışı yedek yol)
    if plain and os.path.isfile(plain):
        return {"ok": True, "url": plain, "kind": "file"}
    # Sohbetten/belgeden kopyalanan adres: "Jam linki: https://…", "(https://…)", “akıllı tırnak”,
    # cümle sonu noktası/virgülü — hepsi eskiden reddediliyordu (bad_url / not_itch)
    m = re.search(r"https?://", plain, re.I)
    if m and m.start() > 0:
        plain = plain[m.start():]
    s = _URL_JUNK_RE.sub("", plain).strip(_URL_WRAP).rstrip(".,;:!?").strip(_URL_WRAP)
    if not s:
        return {"ok": False, "error": "empty_url",
                "message": f"Paste the jam link first (for example {_JAM_EXAMPLE})."}
    if not re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*://", s):
        s = "https://" + s.lstrip("/")
    from urllib.parse import urlsplit
    try:
        u = urlsplit(s)
        host = (u.hostname or "").lower().rstrip(".")
    except ValueError:
        u, host = None, ""
    if u is None or u.scheme.lower() not in ("http", "https") or not host:
        return {"ok": False, "error": "bad_url",
                "message": f"This does not look like a web link. Paste the jam page address, e.g. {_JAM_EXAMPLE}."}
    if host.startswith("www."):
        host = host[4:]
    parts = [p for p in u.path.split("/") if p]
    if host == "itch.io":
        if parts and parts[0].lower() == "jam":
            if len(parts) >= 2 and _ITCH_SLUG_RE.match(parts[1]):
                return {"ok": True, "url": f"https://itch.io/jam/{parts[1]}", "kind": "jam"}
            return {"ok": False, "error": "bad_url",
                    "message": f"The jam link is incomplete — it must name the jam, e.g. {_JAM_EXAMPLE}."}
        return {"ok": False, "error": "not_jam",
                "message": ("This itch.io link is not a game jam page (it could download unrelated "
                            f"games). Paste the jam page address, e.g. {_JAM_EXAMPLE}.")}
    if host.endswith(".itch.io") and _ITCH_SLUG_RE.match(host[:-len(".itch.io")] or "-"):
        if parts and _ITCH_SLUG_RE.match(parts[0]):
            return {"ok": True, "url": f"https://{host}/{parts[0]}", "kind": "game"}
        return {"ok": False, "error": "not_jam",
                "message": ("This is a creator's page — it would download ALL of their games. "
                            f"Paste the jam page address instead, e.g. {_JAM_EXAMPLE}.")}
    return {"ok": False, "error": "not_itch",
            "message": f"This is not an itch.io link. Paste the jam page address, e.g. {_JAM_EXAMPLE}."}


# itch-dl'ın düştüğü durumlar → (kod, kullanıcıya dönük metin). Sıra önemli: 429 RetryError
# metninde "Max retries exceeded" de geçer → ağ hatasından ÖNCE yakalanmalı.
_ITCH_FAILURES = (
    (re.compile(r"No URLs to download", re.I), "no_entries",
     "This jam has no public entries yet — there is nothing to download."),
    (re.compile(r"did not provide an API key", re.I), "no_key",
     "An itch.io API key is required. Create one at itch.io → Settings → API keys and paste it here."),
    (re.compile(r"API key appears to be invalid", re.I), "bad_key",
     "itch.io rejected the API key. Check that it was copied completely (itch.io → Settings → API keys)."),
    (re.compile(r"too many 429|:\s*429\b|\b429 Too Many", re.I), "rate_limited",
     "itch.io is limiting requests right now (HTTP 429). Wait a few minutes and try again."),
    (re.compile(r"Cloudflare challenge", re.I), "cloudflare",
     "itch.io answered with a Cloudflare check instead of the jam page. Open itch.io in a browser, wait a while and try again."),
    (re.compile(r"game jam (?:site|entries list):\s*404\b", re.I), "jam_not_found",
     "Jam not found (HTTP 404). Check the jam link — open it in a browser to make sure it exists."),
    (re.compile(r"too many 5\d\d|:\s*5\d\d\b", re.I), "itch_unavailable",
     "itch.io is not responding properly right now (server error). Try again in a few minutes."),
    (re.compile(r"did not contain the Game Jam ID", re.I), "not_jam_page",
     "That page did not look like an itch.io jam page. Check the jam link."),
    (re.compile(r"game jam (?:site|entries list):\s*(\d{3})", re.I), "http_error",
     "itch.io refused the request ({0}). Check the jam link and try again."),
    (re.compile(r"JSONDecodeError|Expecting (?:value|',' delimiter|property name)|Unterminated string|valid itch\.io jam JSON", re.I),
     "bad_response", "itch.io sent an incomplete entry list (the connection may have dropped). Try again."),
    (re.compile(r"Timeout|timed out", re.I), "network_timeout",
     "itch.io did not answer in time. Check the internet connection and try again."),
    (re.compile(r"ConnectionError|Max retries exceeded|NameResolution|getaddrinfo|Failed to establish", re.I),
     "network", "Could not reach itch.io. Check the internet connection and try again."),
    (re.compile(r"Cannot handle path or URL|Unknown domain|Incomplete game jam URL|does not understand", re.I),
     "bad_url", f"The jam link could not be understood. Paste the jam page address, e.g. {_JAM_EXAMPLE}."),
)


def classify_itch_failure(text):
    """itch-dl hata metni → (kod, mesaj). Tanınmazsa ("itch_dl_failed", ham metin)."""
    t = str(text or "")
    for rx, code, msg in _ITCH_FAILURES:
        m = rx.search(t)
        if m:
            return code, msg.format(*(m.groups() or ("",)))
    return "itch_dl_failed", ("Download stopped: " + t.strip())[:300]


_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b[@-_]")
_CTRL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_TQDM_RE = re.compile(r"^(?P<desc>.*?):\s*(?P<pct>\d+)%\|")
_LOGPFX_RE = re.compile(r"(?=INFO:root:|WARNING:root:|ERROR:root:)")
# traceback'in son satırı: "itch_dl.utils.ItchDownloadError: ...", "requests.exceptions.ReadTimeout: ..."
_EXC_LINE_RE = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*(?:Error|Exception|Timeout|Exit|Interrupt)(?::|$)")
# itch-dl'ın traceback'siz çıkış (sys.exit) metinleri
_PLAIN_FAIL_RE = re.compile(r"^(?:No URLs to download|You did not provide an API key|Provided API key appears to be invalid)")


class ItchProgressParser:
    """itch-dl (tqdm + logging) çıktısını arayüz olaylarına çevirir. Saf; test edilebilir.

    - tqdm ilerleme çubukları \r ile aynı satırı yeniler ve iç içe çubuklar ESC[A (imleç yukarı)
      kaçışı yazar → ANSI/denetim karakterleri temizlenir; çubuk satırları log olayında
      "progress" anahtarı taşır (arayüz aynı çubuğun önceki satırının ÜSTÜNE yazar).
    - Oyun sırası: "Games: n/N" çubuğu TAMAMLANAN oyun sayısıdır (indirilen oyun n+1'incidir);
      eskiden satır numarası bundan alındığı için 1. ve 2. oyun ikisi de "01" oluyordu.
      Artık her "Downloading <oyun>" ve "Skipping already-downloaded game" satırı sıradaki işi
      başlatır → index = 1'den başlayan iş sırası; aynı oyunun birden çok dosyası (upload)
      yeni satır açmaz.
    """

    def __init__(self):
        self.index = 0      # şu an işlenen oyunun sırası (1'den)
        self.total = 0
        self.done = 0       # tamamlanan (tqdm n)
        self.speed = ""
        self.name = ""
        self.skipped = False
        # Hata yakalama: itch-dl düşünce traceback'i satır satır konsola dökülüyordu (her çerçeve
        # ayrı "info" satırı + sonda anlamsız "exited with code 1"). Traceback TOPLANIR (app.log'a
        # yazılsın diye), konsola tek, anlaşılır hata satırı gider. error = {"code","message","detail"}.
        self.error = None
        self.traceback = []
        self._in_tb = False
        self._exc = None          # traceback'in son istisna satırı
        self._cloudflare = False

    def _fail(self, detail):
        code, msg = classify_itch_failure(detail)
        if code == "http_error" and self._cloudflare:
            code, msg = classify_itch_failure("Cloudflare challenge")
        self.error = {"code": code, "message": msg, "detail": str(detail)[:500]}
        return [("log", {"channel": "download", "level": "error", "line": msg})]

    def finish(self):
        """Süreç bitti: yarım kalan traceback'i tek hata satırına çevir."""
        if self._in_tb or self._exc:
            self._in_tb = False
            exc, self._exc = self._exc, None
            if exc:
                return self._fail(exc)
        return []

    def _progress(self, skipped=None):
        if skipped is not None:
            self.skipped = skipped
        return ("download:progress", {
            "current": self.index, "index": self.index, "total": self.total or max(1, self.index),
            "done": self.done, "name": self.name, "speed": self.speed, "skipped": self.skipped})

    def feed(self, raw):
        out = []
        text = _ANSI_RE.sub("", str(raw or ""))
        for seg in re.split(r"[\r\n]+", text):
            seg = _CTRL_RE.sub("", seg).strip()
            if not seg:
                continue
            for line in _LOGPFX_RE.split(seg):
                line = line.strip()
                if line:
                    out.extend(self._line(line))
        return out

    def _line(self, line):
        out = []
        if line.startswith("Traceback (most recent call last)"):
            self._in_tb = True
            self.traceback.append(line)
            return out
        bar = _TQDM_RE.match(line)
        if self._in_tb:
            if not (bar or re.match(r"(INFO|WARNING|ERROR):root:", line)):
                self.traceback.append(line)
                if _EXC_LINE_RE.match(line):
                    self._exc = line
                return out
            out.extend(self.finish())   # traceback bitti, normal çıktı sürüyor
        if "Cloudflare challenge" in line:
            self._cloudflare = True
        if _PLAIN_FAIL_RE.search(line):
            out.extend(self._fail(line))
            return out
        if bar:
            desc = bar.group("desc").strip()
            spd = re.search(r"(\d+(?:\.\d+)?\s*[kKMGT]?i?B/s)", line)
            if desc == "Games":
                m = re.search(r"\|\s*(\d+)/(\d+)\b", line)
                if m and 0 < int(m.group(2)) < 5000:
                    self.done, self.total = int(m.group(1)), int(m.group(2))
            elif spd:
                self.speed = spd.group(1)
            if self.index:   # hız/tamamlanan değişti: üst sayaç + hız güncellensin (yeni satır açmaz)
                out.append(self._progress())
            out.append(("log", {"channel": "download", "level": "info", "line": line,
                                "progress": desc[:120] or "bar"}))
            return out
        m = re.match(r"(?:INFO:root:)?Will process (\d+) URL", line)
        if m:
            self.total = int(m.group(1))
        dm = re.search(r"Downloading\s+(https?://\S+)", line)
        sk = re.search(r"Skipping already-downloaded game for URL:\s*(https?://\S+)", line)
        if dm or sk:
            self.index += 1
            self.name = _itch_url_label((dm or sk).group(1))
            self.speed = ""
            out.append(self._progress(skipped=bool(sk)))
        level = "warning" if line.startswith("WARNING") else ("error" if line.startswith("ERROR") else "info")
        out.append(("log", {"channel": "download", "level": level,
                            "line": re.sub(r"^(INFO|WARNING|ERROR):root:", "", line)}))
        return out



def _allow_foreground():
    """Başlatılacak oyunun kendi penceresini öne getirmesine izin ver (Windows,
    yeni süreçlerin öne geçmesini bazen engeller → oyun JamDeck'in ARKASINDA açılıyordu)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)   # ASFW_ANY
    except Exception:
        pass


def _bring_to_front(hwnd):
    """Oyun penceresini öne al: seyirci JamDeck'i değil oyunu görsün."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)          # SW_RESTORE
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
    except Exception:
        pass


_GATE_FALLBACK = {   # i18n.js'te app.gate_loading / app.gate_cancel yoksa
    "tr": {"gate_loading": "Oyun açılıyor…", "gate_cancel": "Esc — iptal"},
    "en": {"gate_loading": "Game is loading…", "gate_cancel": "Esc — cancel"},
}


def _gate_text(app_txt, lang, key):
    return (app_txt or {}).get(key) or _GATE_FALLBACK.get(lang, _GATE_FALLBACK["en"])[key]


def _write_atomic(path, text):
    """Alt süreç yarım dosya okumasın: geçici dosyaya yaz, sonra yerine koy."""
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


_multi_game_subdirs = ORG.multi_game_subdirs
_game_dirs = ORG.game_dirs      # (oyun_id, yol); kimlik kuralı organize.game_dirs_ex'te


def _normalize_game_dir(fp):
    """Geriye uyumlu: tek oyun klasörünü oynanır hale getir → (düzeltme sayısı, oynanamaz mı)."""
    fixed, info = ORG.normalize_game_dir(fp, _find_7zip(), _find_winrar())
    return fixed, not info["runnable"]


def _similar(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


_detect_engine = ORG.detect_engine


def _image_to_data_url(path):
    ext = Path(path).suffix.lower().lstrip(".")
    mime_map = {
        "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
        "gif": "image/gif", "svg": "image/svg+xml", "webp": "image/webp",
    }
    mime = mime_map.get(ext, "image/png")
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return f"data:{mime};base64,{data}"


_find_cover = ORG.find_cover
_is_sidecar = ORG.is_sidecar
_find_web_index = ORG.find_web_index


def _folder_has_exe(folder):
    return ORG.classify(folder)["platform"] in ("windows", "vr")


def _folder_has_web(folder):
    return _find_web_index(folder) is not None


def _find_browser():
    """A Chromium browser (Chrome/Edge) we can launch as a controllable kiosk
    window. Edge ships with Windows, so this practically always resolves."""
    for c in ("chrome", "msedge"):
        w = shutil.which(c)
        if w:
            return w
    for p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if os.path.exists(p):
            return p
    return None


def _extract_all_in(folder, sevenzip, winrar, on_extract=None, on_fail=None, max_rounds=6):
    """Geriye uyumlu sarmalayıcı → organize.extract_all_in (arşiv yalnız doğrulanmış tam
    çıkarmadan sonra silinir)."""
    rep = ORG.Report(lambda lvl, line: None)
    n = ORG.extract_all_in(folder, sevenzip, winrar, rep, max_rounds=max_rounds)
    if on_fail:
        for a in rep.failed_archives:
            on_fail(os.path.basename(a))
    return n


def _cleanup_folder(folder):
    return ORG.cleanup_folder(folder)


def _flatten_folder(folder):
    return ORG.flatten_folder(folder)


def _engine_fixups(folder):
    return ORG.engine_fixups(folder)


def _remove_dir_eventually(path, tries=20, interval=0.5):
    """Dizini sil; tarayıcı hâlâ dosyaları tutuyorsa (Windows kilidi) arka planda tekrar dene.

    Süre bitince / durdurulunca zamanlayıcı iş parçacığı `_stop_web_server(httpd)`'yi stop_ev'in hemen
    ardından — tarayıcı ÖLDÜRÜLMEDEN önce — çağırabiliyor; tek seferlik rmtree canlı Chromium profilinde
    yarım kalıyor ve temp'te jamdeck_web_* birikiyordu (paketli duman testinde her web oyununda bir dizin)."""
    shutil.rmtree(path, ignore_errors=True)
    if not os.path.exists(path):
        return

    def retry():
        for _ in range(tries):
            time.sleep(interval)
            shutil.rmtree(path, ignore_errors=True)
            if not os.path.exists(path):
                return
    threading.Thread(target=retry, daemon=True, name="jd-rm-profile").start()


class JamDeckAPI:
    def __init__(self):
        self._window = None
        self._games: dict = {}
        self._active_process = None
        self._cancel_dl = False
        self._timer_stop = threading.Event()
        self._active_overlay = None
        self._gate = None        # başlatma kapısı bekleniyorsa {"stop", "req", "dir"}
        self._game_hwnd = None   # son oyunun ana penceresi (kapı monitörü + odak geri verme)
        self._voting = None  # VotingServer instance (lazy)
        self._voting_info = {}
        self._tunnel = None  # Cloudflare quick tunnel (internet voting)
        self._active_game_id = None
        self._active_web_server = None   # local HTTP server for a running web game
        self._active_web_profile = None  # temp browser user-data-dir to clean up
        self._kiosk = None               # KioskLock (oyun sırasında Win/Alt+Tab engeli)

    def set_window(self, window):
        self._window = window

    def toggleFullscreen(self):
        """F11: pencereyi tam ekran <-> normal arasında geçirir (frontend
        keydown dinleyicisinden çağrılır)."""
        try:
            if self._window:
                with self._fs_lock():
                    self._window.toggle_fullscreen()
                    self._fullscreen = not getattr(self, "_fullscreen", False)
                    self._fs_by_stage = False   # kullanıcı F11 ile açtı/kapattı
            return {"ok": True}
        except Exception:
            return {"ok": False}

    def _fs_lock(self):
        lk = getattr(self, "_fs_lk", None)
        if lk is None:
            lk = self._fs_lk = threading.Lock()
        return lk

    def setFullscreen(self, on):
        """Pencereyi bulunduğu monitörde gerçek tam ekrana al / geri bırak (Windows
        başlık çubuğu dahil gizlenir). Sayaç sahnesi açılınca/kapanınca çağrılır."""
        on = bool(on)
        w = getattr(self, "_window", None)
        if w is None:
            return {"ok": False, "error": "no_window"}
        try:
            with self._fs_lock():
                cur = getattr(self, "_fullscreen", False)
                # sahneden çıkış yalnız SAHNENİN açtığı tam ekranı kapatır: kullanıcının
                # F11 ile açtığı tam ekran her ekran değişiminde düşmesin
                if cur == on or (not on and not getattr(self, "_fs_by_stage", False)):
                    return {"ok": True, "fullscreen": cur}
                w.toggle_fullscreen()
                self._fullscreen = on
                self._fs_by_stage = on
            return {"ok": True, "fullscreen": on}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------------------------ helpers

    def _log_exc(self, where, tb):
        """Frozen (.exe) build'de konsol olmadığından hataları diske yaz —
        %LOCALAPPDATA%\\JamDeck\\data\\app.log. Sessiz hataları teşhis edilebilir kılar."""
        try:
            with open(DATA_DIR / "app.log", "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "[" + str(where) + "]\n"
                        + str(tb) + "\n")
        except OSError:
            pass

    def _emit(self, event: str, payload):
        if not self._window:
            return
        try:
            self._window.evaluate_js(
                f"window.JamDeck.emit({json.dumps(event)}, {json.dumps(payload)})"
            )
        except Exception as exc:
            print(f"[JamDeck _emit error] {exc}", flush=True)

    def _load_config(self) -> dict:
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                # only trust it if it has the new-format keys
                if "jam" in raw and "theme" in raw:
                    return _deep_merge(DEFAULT_CONFIG, raw)
            except Exception:
                pass
        return copy.deepcopy(DEFAULT_CONFIG)

    # ------------------------------------------------------------------ config

    def getConfig(self):
        cfg = self._load_config()
        if not CONFIG_FILE.exists():
            cfg["__firstRun"] = True
        return cfg

    def saveConfig(self, config):
        # ATOMİK yazım: doğrudan üstüne yazarken eşzamanlı okuyan (OBS sayfası, oylama)
        # yarım dosya görüp varsayılan ayarlara düşüyordu
        tmp = CONFIG_FILE.with_name(CONFIG_FILE.name + f".{threading.get_ident()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_FILE)
        if getattr(self, "_voting", None) is not None and self._voting.is_running:
            theme = (config.get("theme") or {})
            jam = (config.get("jam") or {})
            self._voting.brand = {
                "jamName": jam.get("name", ""),
                "logo": jam.get("logo"),
                "colors": theme.get("colors") or {},
                "radius": theme.get("radius"),
                "glow": theme.get("glow"),
                "language": jam.get("language", "tr"),
            }
            self._voting._page_cache = {}   # önbellekli telefon sayfası eski tema/dille kalmasın
        return {"ok": True}

    def resetConfig(self):
        """"Varsayılana dön": her şey varsayılana döner AMA itch.io API anahtarı ve oyun klasörü
        korunur (yeniden girmesi zahmetli, bu bilgisayara ait). Korunacak bir şey yoksa ayar dosyası
        eskisi gibi silinir (ilk açılış davranışı)."""
        cur = self._load_config() if CONFIG_FILE.exists() else copy.deepcopy(DEFAULT_CONFIG)
        key = str(((cur.get("itch") or {}).get("apiKey")) or "")
        games_dir = (cur.get("paths") or {}).get("gamesDir")
        fresh = copy.deepcopy(DEFAULT_CONFIG)
        keep = False
        if key:
            fresh["itch"]["apiKey"] = key
            keep = True
        if isinstance(games_dir, str) and games_dir and games_dir != DEFAULT_CONFIG["paths"]["gamesDir"]:
            fresh["paths"]["gamesDir"] = games_dir
            keep = True
        if keep:
            self.saveConfig(fresh)
        elif CONFIG_FILE.exists():
            CONFIG_FILE.unlink()
        return copy.deepcopy(fresh)

    def exportConfig(self):
        import webview
        cfg = self._load_config()
        result = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename="jam_config.json",
            file_types=("JSON Files (*.json)",),
        )
        if not result:
            return {"ok": False}
        path = result if isinstance(result, str) else result[0]
        # Dışa aktarılan dosya paylaşmak içindir → itch.io API anahtarı GİRMEZ
        # (eskiden açık metin olarak giriyordu: paylaşan kişi hesap anahtarını verirdi)
        cfg = copy.deepcopy(cfg)
        if isinstance(cfg.get("itch"), dict):
            cfg["itch"]["apiKey"] = ""
        # bu bilgisayarın klasör yolu (kullanıcı adı içerir) paylaşılan dosyaya girmez;
        # içe aktaran taraf zaten kendi yolunu korur (importConfig)
        cfg.pop("paths", None)
        # grup PIN'leri ve isim listesindeki kişiler (kişisel veri) de girmez; içe aktaran yerelini korur
        for g in (((cfg.get("voting") or {}).get("groups")) or {}).values():
            if isinstance(g, dict):
                for k in _EXPORT_GROUP_PRIVATE:
                    g.pop(k, None)
        cfg = _scrub_secrets(cfg)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            return {"ok": True, "path": path}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def savePng(self, data_url, suggested_name="JamDeck_Kilavuz.png"):
        """Save a base64 data-URL (image/png) to a user-chosen file.

        Used by the in-app Guide screen to export a high-res shareable poster
        rendered on the frontend (SVG -> canvas -> dataURL). Replaces the old
        fragile ImageGrab screenshot approach.
        """
        import webview
        try:
            b64 = data_url.split(",", 1)[1] if "," in data_url else data_url
            raw = base64.b64decode(b64)
            result = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=suggested_name,
                file_types=("PNG Image (*.png)",),
            )
            if not result:
                return {"ok": False, "cancelled": True}
            path = result if isinstance(result, str) else result[0]
            if not path.lower().endswith(".png"):
                path += ".png"
            with open(path, "wb") as f:
                f.write(raw)
            return {"ok": True, "path": path}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def importConfig(self):
        import webview
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("JSON Files (*.json)",),
        )
        if result and result[0]:
            try:
                with open(result[0], "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                if "jam" in cfg and "theme" in cfg:
                    # API anahtarı bu bilgisayara aittir: dışa aktarım onu çıkarır; içinde anahtar olan
                    # ESKİ bir dosyadaki anahtar da yok sayılır → mevcut anahtar KORUNUR
                    cur = self._load_config()
                    cur_key = ((cur.get("itch") or {}).get("apiKey") or "")
                    itch = cfg.get("itch") if isinstance(cfg.get("itch"), dict) else {}
                    itch["apiKey"] = cur_key
                    cfg["itch"] = itch
                    # grup PIN'leri ve isim listeleri yerel kalır (dışa aktarım onları çıkarır; hâlâ
                    # içeren eski dosyadaki değerler yok sayılır). Yerelde olmayan grup boş başlar.
                    cur_groups = ((cur.get("voting") or {}).get("groups")) or {}
                    voting = cfg.get("voting") if isinstance(cfg.get("voting"), dict) else None
                    groups = voting.get("groups") if voting and isinstance(voting.get("groups"), dict) else {}
                    for gname, g in groups.items():
                        if not isinstance(g, dict):
                            continue
                        local = cur_groups.get(gname) if isinstance(cur_groups.get(gname), dict) else {}
                        g["pin"] = str(local.get("pin") or "")
                        g["names"] = copy.deepcopy(local.get("names") or [])
                    # Oyun klasörü BU bilgisayara aittir: dosya başka bir bilgisayarda dışa aktarıldıysa
                    # (C:\Users\<başkası>\JamGames, takılı olmayan D:\) içe aktarınca Sunum boş kalıyor,
                    # İndir o yolu oluşturmaya çalışıyordu → yerel yol korunur.
                    cfg["paths"] = copy.deepcopy(cur.get("paths") or {})
                    self.saveConfig(cfg)
                    # eksik anahtarlı (eski/elle düzenlenmiş) dosya arayüzü çökertmesin:
                    # varsayılanlarla birleştirilmiş hali döndür
                    return self._load_config()
            except Exception as e:
                return {"error": str(e)}
        return self._load_config()

    # ------------------------------------------------------------------ file dialogs

    def pickImage(self, target):
        import webview
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Image Files (*.png;*.jpg;*.jpeg;*.svg;*.gif;*.webp)",),
        )
        if result and result[0]:
            try:
                return {"path": result[0], "dataUrl": _image_to_data_url(result[0])}
            except Exception as e:
                return {"path": None, "dataUrl": None, "error": str(e)}
        return {"path": None, "dataUrl": None}

    def selectGamesFolder(self):
        import webview
        result = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if result and result[0]:
            return {"path": result[0]}
        return {"path": self._load_config().get("paths", {}).get("gamesDir", "")}

    def openGamesFolder(self):
        path = self._load_config().get("paths", {}).get("gamesDir", "")
        if path and os.path.exists(path):
            os.startfile(path)
        return {"ok": True}

    # ------------------------------------------------------------------ download

    # Liste aşamasında (ilk oyun başlamadan) itch-dl bu kadar saniye susarsa uyar. itch-dl'ın
    # jam sayfası / entries.json / profil isteklerinde zaman aşımı YOK (bağlantı takılırsa sonsuza
    # dek bekler) ve 429/5xx'te sessizce ~4 dk geri çekilir (0+20+40+80+120 s) — kullanıcı
    # "dondu" sanmasın, iptal edebileceğini bilsin.
    _DL_STALL_WARN_SECS = 45

    def startDownload(self, url, apiKey):
        self._cancel_dl = False

        def fail(code, message):
            self._emit("log", {"channel": "download", "level": "error", "line": message})
            self._emit("download:done", {"ok": False, "error": code, "message": message})

        def run():
            chk = check_itch_url(url)
            if not chk["ok"]:
                return fail(chk["error"], chk["message"])
            key = str(apiKey or "").strip()
            if not key:
                return fail(*classify_itch_failure("You did not provide an API key"))
            clean_url = chk["url"]

            cfg = self._load_config()
            games_dir = cfg.get("paths", {}).get("gamesDir", str(Path.home() / "JamGames"))
            # Oyun klasörü oluşturulamıyorsa (çıkarılmış USB sürücü, başka bilgisayardan gelen yol,
            # yazma izni yok) eskiden makedirs iş parçacığını sessizce düşürüyordu: download:done
            # hiç gelmiyor, İndir ekranı "indiriliyor" durumunda kalıyordu.
            try:
                os.makedirs(games_dir, exist_ok=True)
                if not os.access(games_dir, os.W_OK):
                    raise PermissionError(games_dir)
            except OSError as e:
                self._log_exc("download:games_dir", repr(e))
                return fail("games_dir", f"Cannot write to the games folder: {games_dir}. "
                                         "Choose another folder with 'Change' and try again.")

            # itch-dl GÖMÜLÜ: frozen exe'de kendimizi "__itch-dl__" ile yeniden çağırırız
            # (bundled itch_dl + infobox yaması); dev'de de main.py "__itch-dl__" kullanırız.
            # API anahtarı komut satırına GİRMEZ (süreç listesinde herkese görünürdü): yalnız bu alt
            # sürecin ortamında gider; main.py onu ortamdan alıp siler ve itch-dl'a süreç içinde verir.
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "__itch-dl__", clean_url]
            else:
                # dev'de de main.py üzerinden: aynı koruma (bilinmeyen satır atlama) geçerli olsun
                main_py = str(APP_DIR.parent / "main.py")
                cmd = [sys.executable, main_py, "__itch-dl__", clean_url]
            child_env = dict(os.environ)
            child_env[ITCH_KEY_ENV] = key
            red = lambda s: _redact_key(s, key)   # noqa: E731 — tüm konsol/log/hata metinleri maskeli

            self._emit("log", {"channel": "download", "level": "info", "line": f"Connecting to {clean_url}…"})

            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            parser = ItchProgressParser()
            try:
                # Force UTF-8 decoding of itch-dl's output — game titles/progress
                # bars contain non-ASCII bytes that the Windows default codec
                # (cp1254 'charmap') chokes on ("can't decode byte 0x8e ...").
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    creationflags=flags, cwd=games_dir, env=child_env,
                )
                self._active_process = proc
                if self._cancel_dl:
                    # iptal, süreç kaydedilmeden ÖNCE geldi → cancelDownload onu göremedi
                    try:
                        proc.terminate()
                    except Exception:
                        pass

                last_out = [time.monotonic()]
                stop_watch = threading.Event()

                def watch_stall():
                    warned_at = None
                    while not stop_watch.wait(0.25):
                        if parser.index or self._cancel_dl:
                            return          # oyunlar inmeye başladı / iptal: liste aşaması bitti
                        quiet = time.monotonic() - last_out[0]
                        limit = self._DL_STALL_WARN_SECS
                        if quiet >= limit and (warned_at is None or quiet - warned_at >= limit * 2):
                            warned_at = quiet
                            self._emit("log", {"channel": "download", "level": "warning", "line": (
                                f"No answer from itch.io for {int(quiet)} s — the network is slow or "
                                "itch.io is limiting requests. Still waiting; you can cancel and retry later.")})

                threading.Thread(target=watch_stall, daemon=True).start()
                try:
                    for raw in proc.stdout:
                        last_out[0] = time.monotonic()
                        if self._cancel_dl:
                            break
                        for ev, payload in parser.feed(red(raw)):
                            self._emit(ev, payload)
                finally:
                    stop_watch.set()

                if self._cancel_dl:
                    # kullanıcı iptal etti: süreci kapat, "hata" değil "iptal" bildir
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    self._emit("log", {"channel": "download", "level": "warning", "line": "Download cancelled"})
                    self._emit("download:done", {"ok": False, "cancelled": True})
                    return

                proc.wait()
                for ev, payload in parser.finish():
                    self._emit(ev, payload)
                if parser.traceback:
                    self._log_exc("itch-dl", red("\n".join(parser.traceback)))
                if self._cancel_dl:
                    self._emit("download:done", {"ok": False, "cancelled": True})
                    return
                if proc.returncode == 0:
                    # Organizatör elle uğraşmasın: yarım kalan itch indirmelerini yeniden dene, dosyası
                    # itch.io dışında (Drive vb.) duran oyunları sayfadaki bağlantıdan indir.
                    try:
                        self._rescue_phase(games_dir, cmd[:-1], child_env, flags, red)
                    except Exception as e:
                        self._log_exc("download:rescue", repr(e))
                    if self._cancel_dl:
                        self._emit("download:done", {"ok": False, "cancelled": True})
                        return
                    self._emit("log", {"channel": "download", "level": "success", "line": "All downloads complete ✓"})
                    self._emit("download:done", {"ok": True})
                    # Ham yedek (Kurulum değil İndir ekranındaki anahtar; varsayılan KAPALI): arşivler
                    # açılmadan ÖNCE kopyalanır. Yedek başarısız/iptal → çıkarma BAŞLAMAZ (ham kopya
                    # olmadan arşivler silinmesin); indirilen oyunlara dokunulmaz.
                    if self._backup_enabled():
                        if not self._backup_phase(games_dir).get("ok"):
                            return
                    # Tek otomatik akış: indirme biter bitmez açma/düzenleme zincirlenir.
                    # organizeFiles kendi thread'ini açar ve aynı "organize" log
                    # kanalına yazar; bitince organize:done yayınlar.
                    self.organizeFiles()
                elif parser.error:
                    self._emit("download:done", {"ok": False, "error": parser.error["code"],
                                                 "message": parser.error["message"]})
                else:
                    self._emit("log", {"channel": "download", "level": "error",
                                       "line": f"itch-dl exited with code {proc.returncode}"})
                    self._emit("download:done", {"ok": False})
            except Exception as e:
                self._emit("log", {"channel": "download", "level": "error", "line": red(str(e))})
                self._emit("download:done", {"ok": False})

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------------ indirme kurtarma
    _RETRY_ROUNDS = 2

    @staticmethod
    def _raw_game_dirs(games_dir):
        """itch-dl'ın ham düzeni: <oyunklasörü>/<yazar>/<oyun>/metadata.json → [(oyun klasörü, meta)]."""
        out = []
        try:
            authors = sorted(os.listdir(games_dir))
        except OSError:
            return out
        for a in authors:
            ap = os.path.join(games_dir, a)
            if not os.path.isdir(ap):
                continue
            try:
                names = sorted(os.listdir(ap))
            except OSError:
                continue
            for g in names:
                gp = os.path.join(ap, g)
                meta = ORG.read_metadata(gp) if os.path.isfile(os.path.join(gp, "metadata.json")) else None
                if isinstance(meta, dict) and meta:
                    out.append((gp, meta))
        return out

    @staticmethod
    def _itch_failed(meta):
        """itch'te barındırılan dosyası inememiş mi (yarım/kopuk)? Dış bağlantı hataları sayılmaz."""
        return any(isinstance(e, str) and e.startswith(("Download failed", "Downloaded file"))
                   and "'storage': 'external'" not in e for e in (meta.get("errors") or []))

    @staticmethod
    def _game_is_empty(game_dir):
        for r, ds, fs in os.walk(game_dir):
            root = os.path.normcase(r) == os.path.normcase(game_dir)
            for f in fs:
                if not (root and ORG.is_sidecar(f)) and not f.endswith(".part"):
                    return False
        return True

    def _rescue_phase(self, games_dir, cmd_base, child_env, flags, red):
        say = lambda lvl, line: self._emit("log", {"channel": "download", "level": lvl, "line": red(line)})  # noqa: E731
        # 1) yarım kalan itch indirmeleri: yarım dosyayı at, o oyunu yeniden indir
        for attempt in range(1, self._RETRY_ROUNDS + 1):
            failed = [(gp, m) for gp, m in self._raw_game_dirs(games_dir) if self._itch_failed(m)]
            if not failed or self._cancel_dl:
                break
            say("warning", f"{len(failed)} download(s) were cut off — retrying ({attempt}/{self._RETRY_ROUNDS})…")
            for gp, m in failed:
                if self._cancel_dl:
                    return
                url = m.get("url") or ""
                if not re.match(r"https://[\w.-]+\.itch\.io/[\w-]+/?$", url):
                    continue
                say("info", f"Retrying: {m.get('title') or url}")
                # itch-dl metadata.json varken oyunu atlar; yarım dosya da boyut denetimini yanıltır
                files = os.path.join(gp, "files")
                if os.path.isdir(files):
                    ORG._rmtree(files)
                try:
                    os.replace(ORG.lp(os.path.join(gp, "metadata.json")), ORG.lp(os.path.join(gp, "metadata.json.retry")))
                except OSError:
                    continue
                try:
                    proc = subprocess.Popen(cmd_base + [url], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            text=True, encoding="utf-8", errors="replace",
                                            creationflags=flags, cwd=games_dir, env=child_env)
                    self._active_process = proc
                    for raw in proc.stdout:
                        if self._cancel_dl:
                            proc.terminate()
                            break
                    proc.wait()
                except Exception as e:
                    self._log_exc("download:retry", red(repr(e)))
                # yeniden indirme metadata yazmadıysa eskisini geri koy (oyun listeden düşmesin)
                old = os.path.join(gp, "metadata.json.retry")
                if os.path.isfile(os.path.join(gp, "metadata.json")):
                    try:
                        os.remove(ORG.lp(old))
                    except OSError:
                        pass
                else:
                    try:
                        os.replace(ORG.lp(old), ORG.lp(os.path.join(gp, "metadata.json")))
                    except OSError:
                        pass
        if self._cancel_dl:
            return
        # 2) dosyası itch.io dışında duran oyunlar
        empties = [(gp, m) for gp, m in self._raw_game_dirs(games_dir) if self._game_is_empty(gp)]
        if not empties:
            return
        try:
            import requests
            from backend import external_dl as EXT
        except ImportError:
            try:
                import requests
                import external_dl as EXT
            except ImportError:
                return
        say("info", f"{len(empties)} game(s) have no files on itch.io — looking for external download links…")
        got = 0
        with requests.Session() as sess:
            for gp, m in empties:
                if self._cancel_dl:
                    return
                title = m.get("title") or os.path.basename(gp)
                page, url = None, m.get("url") or ""
                if re.match(r"https://[\w.-]+\.itch\.io/", url):
                    try:
                        r = sess.get(url, timeout=EXT.TIMEOUT, headers=EXT.UA)
                        page = r.text if r.status_code == 200 else None
                    except Exception:
                        page = None
                    time.sleep(0.4)                    # itch.io'ya nazik ol
                last = [0.0]

                def prog(name, done, total, title=title):
                    now = time.monotonic()
                    if now - last[0] >= 2:
                        last[0] = now
                        pct = f" {done * 100 // total}%" if total else f" {done // (1024 * 1024)} MB"
                        self._emit("log", {"channel": "download", "level": "info", "line": f"  {title}: {name}{pct}"})

                res = EXT.fetch_game(sess, gp, m, page, cancel=lambda: self._cancel_dl, progress=prog, log=say)
                if res["ok"]:
                    got += 1
                    say("success", f"External download OK: {title} ({len(res['files'])} file(s))")
                # sonucu yan dosyaya yaz: sınıflandırma "dış bağlantı var ama inmedi"yi ayırt edebilsin
                try:
                    with open(ORG.lp(os.path.join(gp, ORG.EXTERNAL_NOTE)), "w", encoding="utf-8") as f:
                        json.dump({"ok": res["ok"], "tried": [[EXT._host(u), c] for u, c in res["tried"]]}, f)
                except OSError:
                    pass
        say("info", f"External downloads: {got}/{len(empties)} recovered")

    # ------------------------------------------------------------------ ham yedek / geri yükleme
    # Büyük bir jam'i bir kez indirip çıkarma/düzenleme düzeltmelerini defalarca yeniden denemek için:
    # indirme biter bitmez (çıkarmadan önce) oyun klasörü "<oyunklasörü>-yedek" kardeş klasörüne ham
    # kopyalanır; "Yedekten geri yükle" ağsız/anahtarsız aynı başlangıç noktasına döner. Mantık
    # backend/raw_backup.py'de; burada olaylar (backup:* / restore:* + "download" konsol kanalı).
    def _rb(self):
        try:
            from backend import raw_backup as RB
        except ImportError:
            import raw_backup as RB
        return RB

    def _backup_enabled(self):
        return bool(((self._load_config().get("backup") or {}).get("keep")))

    def _games_dir(self):
        return (self._load_config().get("paths") or {}).get("gamesDir", "")

    def getBackupInfo(self):
        """İndir ekranı: anahtar durumu + yedeğin konumu/boyutu (varsa)."""
        info = self._rb().backup_info(self._games_dir())
        return {"ok": True, "keep": self._backup_enabled(), **info}

    def _backup_phase(self, games_dir):
        """Senkron yedek (indirme iş parçacığında ya da backupNow'da). Dönüş {ok, …} / {ok:False, error}."""
        RB = self._rb()

        def log(level, line):
            self._emit("log", {"channel": "download", "level": level, "line": line})

        self._emit("backup:start", {})
        try:
            r = RB.run_backup(games_dir, log=log, cancel=lambda: self._cancel_dl,
                              progress=lambda i, n, name: self._emit("backup:progress",
                                                                     {"current": i, "total": n, "name": name}))
        except RB.BackupError as e:
            self._log_exc("backup", f"{e.code}: {e.detail}")
            log("error", f"Backup failed ({e.code}). Archives were NOT extracted; downloaded games are untouched.")
            res = {"ok": False, "error": e.code}
            self._emit("backup:done", {**res, **RB.backup_info(games_dir)})
            return res
        except Exception:
            import traceback
            self._log_exc("backup", traceback.format_exc())
            res = {"ok": False, "error": "backup_failed"}
            self._emit("backup:done", res)
            return res
        if r.get("cancelled"):
            log("warning", "Backup cancelled — archives were not extracted")
            self._emit("backup:done", {"ok": False, "cancelled": True, **RB.backup_info(games_dir)})
            return {"ok": False, "cancelled": True}
        self._emit("backup:done", {"ok": True, "copiedFiles": r["copiedFiles"], "copiedBytes": r["copiedBytes"],
                                   **RB.backup_info(games_dir)})
        return r

    def backupNow(self, wait=False):
        """Ham yedeği şimdi al (arayüzsüz sürülebilir). wait=True: senkron, sonucu döndürür."""
        gd = self._games_dir()
        self._cancel_dl = False
        if wait:
            return self._backup_phase(gd)
        threading.Thread(target=self._backup_phase, args=(gd,), daemon=True).start()
        return {"ok": True}

    def restoreFromBackup(self, wait=False):
        """Yedekteki her oyun klasörünü oyun klasöründe ham kopyayla değiştir, sonra normal
        çıkarma/düzenleme. Ağ/API anahtarı gerekmez. Yedekte olmayan oyunlara dokunulmaz.
        Oyun kimlikleri klasör adıdır ve değişmez → oylar, sunum sırası, sunuldu/ertelendi durumu
        olduğu gibi kalır. Bir süreç (indirme ya da oyun) çalışırken ya da düzenleme sürerken reddedilir.
        İptal (cancelDownload): o ana dek değiştirilenler ham, kalanlar eski halinde; çıkarma başlamaz."""
        RB = self._rb()
        if self._active_process is not None and self._active_process.poll() is None:
            return {"ok": False, "error": "restore_busy"}
        lock = getattr(self, "_organize_lock", None)
        if lock is not None and lock.locked():
            return {"ok": False, "error": "restore_busy"}
        gd = self._games_dir()
        info = RB.backup_info(gd)
        if info.get("error"):
            return {"ok": False, "error": info["error"]}
        if not info.get("exists"):
            return {"ok": False, "error": "backup_missing"}
        self._cancel_dl = False

        def log(level, line):
            self._emit("log", {"channel": "download", "level": level, "line": line})

        def run():
            self._emit("restore:start", {"total": info["entries"]})
            try:
                r = RB.run_restore(gd, log=log, cancel=lambda: self._cancel_dl,
                                   progress=lambda i, n, name: self._emit("restore:progress",
                                                                          {"current": i, "total": n, "name": name}))
            except RB.BackupError as e:
                self._log_exc("restore", f"{e.code}: {e.detail}")
                log("error", f"Restore failed ({e.code})")
                res = {"ok": False, "error": e.code}
                self._emit("restore:done", res)
                return res
            except Exception:
                import traceback
                self._log_exc("restore", traceback.format_exc())
                res = {"ok": False, "error": "restore_failed"}
                self._emit("restore:done", res)
                return res
            if r.get("cancelled"):
                log("warning", f"Restore cancelled after {len(r['restored'])} game(s); extraction not started")
                res = {"ok": False, "cancelled": True, "restored": len(r["restored"])}
                self._emit("restore:done", res)
                return res
            res = {"ok": True, "restored": len(r["restored"])}
            self._emit("restore:done", res)
            if wait:
                self._organize_sync()
            else:
                self.organizeFiles()
            return res

        if wait:
            return run()
        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    def _organize_sync(self):
        """organizeFiles'ı bitene dek bekle (testler / arayüzsüz sürüş)."""
        done = threading.Event()
        orig = self._emit

        def emit(ev, p):
            orig(ev, p)
            if ev == "organize:done":
                done.set()
        self._emit = emit
        try:
            r = self.organizeFiles()
            if r.get("ok"):
                done.wait(600)
        finally:
            self._emit = orig

    def cancelDownload(self):
        self._cancel_dl = True
        if self._active_process and self._active_process.poll() is None:
            try:
                self._active_process.terminate()
            except Exception:
                pass
        return {"ok": True}

    # ------------------------------------------------------------------ verify

    def verifyArchives(self):
        def run():
            cfg = self._load_config()
            games_dir = cfg.get("paths", {}).get("gamesDir", "")
            if not os.path.exists(games_dir):
                self._emit("log", {"channel": "verify", "level": "error", "line": "Games directory not found"})
                self._emit("verify:done", {"ok": False})
                return

            winrar = _find_winrar()
            archives = [
                os.path.join(r, f)
                for r, _, files in os.walk(games_dir)
                for f in files
                if f.lower().endswith((".zip", ".rar"))
            ]
            total = len(archives)
            self._emit("log", {"channel": "verify", "level": "info",
                                "line": f"Checking {total} archive(s)…"})
            bad = 0
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

            for i, arch in enumerate(archives, 1):
                name = os.path.basename(arch)
                ok = True
                try:
                    if arch.lower().endswith(".zip"):
                        with zipfile.ZipFile(arch, "r") as z:
                            ok = z.testzip() is None
                    elif arch.lower().endswith(".rar") and winrar:
                        ok = subprocess.run(
                            [winrar, "t", "-inul", arch], creationflags=flags
                        ).returncode == 0
                except Exception:
                    ok = False

                if ok:
                    self._emit("log", {"channel": "verify", "level": "success",
                                       "line": f"OK  [{i}/{total}] {name}"})
                else:
                    bad += 1
                    self._emit("log", {"channel": "verify", "level": "error",
                                       "line": f"BAD [{i}/{total}] {name}"})

            lvl = "warning" if bad else "success"
            self._emit("log", {"channel": "verify", "level": lvl,
                                "line": f"Done · {total - bad} OK, {bad} corrupt"})
            self._emit("verify:done", {"ok": True, "corrupt": bad})

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------------ organize

    def organizeFiles(self):
        """Çıkar + düzenle + sınıflandır (backend/organize.py). Aynı anda tek çalıştırma:
        indirme bitince zincirlenen çalıştırma ile kullanıcının bastığı çakışmasın."""
        lock = getattr(self, "_organize_lock", None)
        if lock is None:
            lock = self._organize_lock = threading.Lock()
        if not lock.acquire(blocking=False):
            return {"ok": False, "busy": True}

        def run():
            try:
                cfg = self._load_config()
                games_dir = cfg.get("paths", {}).get("gamesDir", "")

                def log(level, line):
                    self._emit("log", {"channel": "organize", "level": level, "line": line})

                if not games_dir or not os.path.isdir(games_dir):
                    log("error", "Games directory not found")
                    self._emit("organize:done", {"extracted": 0, "fixed": 0, "removed": 0,
                                                 "errors": 1})
                    return
                sevenzip = _find_7zip()
                winrar = _find_winrar()
                log("info", f"Scanning {games_dir}…")
                if sevenzip or winrar:
                    log("info", f"Extractor: {'7-Zip' if sevenzip else 'WinRAR'} (zip/rar/7z)")
                else:
                    log("warning", "7-Zip/WinRAR not found — only .zip/.tar can be opened "
                                   "(.rar/.7z will be skipped). Install 7-Zip for full support.")
                summary = ORG.organize_games(games_dir, log=log, sevenzip=sevenzip, winrar=winrar)
                lvl = "warning" if summary.get("errors") else "success"
                log(lvl, f"Done ✓ {summary['extracted']} extracted, {summary['fixed']} fixed, "
                         f"{summary['removed']} flagged"
                         + (f", {summary['errors']} error(s)" if summary.get("errors") else ""))
                self._emit("organize:done", summary)
            except Exception:
                import traceback
                tb = traceback.format_exc()
                self._log_exc("organize", tb)
                self._emit("log", {"channel": "organize", "level": "error",
                                   "line": tb.strip().splitlines()[-1]})
                self._emit("organize:done", {"extracted": 0, "fixed": 0, "removed": 0,
                                             "errors": 1})
            finally:
                lock.release()

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------------ launcher

    def scanGames(self):
        """Oyun listesi (salt okur; sınıflandırma backend/organize.py).

        Her oyun: id, team, game, cover, hasCover, exes, currentExe, engine, is_broken, is_web
        (geriye uyumlu) + platform, problem, problemDetail, runnable, foreign, vr,
        declaredPlatforms, customLauncher. is_broken = not runnable.
        Kalıntı klasörler (boş / yalnız .broken, metadata'sız) listeye girmez."""
        cfg = self._load_config()
        games_dir = (cfg.get("paths") or {}).get("gamesDir", "")
        if not games_dir or not os.path.isdir(games_dir):
            self._games = {}
            return []
        itch = cfg.get("itch") if isinstance(cfg.get("itch"), dict) else {}
        jam_url = itch.get("jamUrl") or ""
        runtimes = ORG.find_runtimes()
        infos, _stale = ORG.scan_games(games_dir, jam_url, runtimes=runtimes)
        overrides = self._load_overrides()
        new_games, games = {}, []

        for info in infos:
            gid = info["id"]
            folder_path = info["folder"]
            folder_name = gid.split("/")[-1]
            candidates = list(info["candidates"])
            platform, problem, runnable = info["platform"], info["problem"], info["runnable"]
            detail = dict(info.get("detail") or {})
            ov = overrides.get(gid) or {}
            excluded = bool(ov.get("excluded"))   # organizatör liste dışı bıraktı

            # organizatörün seçtiği özel başlatıcı (klasör dışından olabilir) en başta
            custom = ov.get("launcher") if isinstance(ov.get("launcher"), str) else None
            if custom:
                if os.path.isfile(custom):
                    candidates = [custom] + [c for c in candidates
                                             if os.path.normcase(c) != os.path.normcase(custom)]
                    try:
                        ORG.launch_command(custom, runtimes)
                        runnable, problem, detail = True, None, {}
                    except ORG.RuntimeMissing as e:
                        runnable, problem, detail = False, "runtime_missing", {"runtime": e.runtime}
                    if not (platform == "vr" and custom.lower().endswith(".exe")):
                        platform = ORG.platform_of_launcher(custom)
                else:
                    detail["customLauncherMissing"] = custom
                    custom = None
            is_web = platform == "web"
            web_dir = info.get("web_dir")

            def _rel(c, fp=folder_path):
                try:
                    r = os.path.relpath(c, fp)
                except ValueError:          # başka sürücü
                    r = c
                return (c if r.startswith("..") else r).replace("\\", "/")
            rel_exes = [] if is_web else [_rel(c) for c in candidates]

            # Kapak burada YÜKLENMEZ (eskiden tam boy dataURL gömülüyordu: 13 oyunda 13.9 MB);
            # yalnız yol tutulur, arayüz getCover()/file:// adresiyle ister.
            cover_path = _find_cover(folder_path)

            clean = folder_name.replace("_", " ").replace("-", " ").strip()
            game_name = clean
            if candidates and not is_web:
                exe_name = (os.path.splitext(os.path.basename(candidates[0]))[0]
                            .replace("_", " ").replace("-", " ").strip())
                if len(exe_name) >= 3 and exe_name.lower() not in ("game", "start", "play"):
                    game_name = exe_name
            meta = info.get("meta") or {}
            meta_title = ORG.clean_meta_text(meta.get("title"))
            if meta_title:
                game_name = meta_title
            team = ORG.meta_team(meta)
            if team:
                clean = team
            if ov.get("game"):
                game_name = ov["game"]
            if ov.get("team"):
                clean = ov["team"]

            # liste dışı oyun _games'e GİRMEZ: sıra numarası, oylama, başlatma onu görmez
            if not excluded:
                new_games[gid] = {"folder": folder_path, "candidates": candidates,
                                  "name": game_name, "cover_path": cover_path,
                                  "web": is_web, "index_dir": web_dir,
                                  "index_file": info.get("web_entry") or "index.html",
                                  "platform": platform, "runnable": runnable,
                                  "custom": custom}
            games.append({
                "id": gid,
                "excluded": excluded,
                "team": clean,
                "game": game_name,
                "cover": Path(cover_path).as_uri() if cover_path else None,
                "hasCover": bool(cover_path),
                "exes": rel_exes,
                "is_broken": not runnable,
                "is_web": is_web,
                "currentExe": 0,
                "engine": info.get("engine") or "other",
                "platform": platform,
                "problem": problem,
                "problemDetail": detail or None,
                "runnable": bool(runnable),
                "foreign": bool(info.get("foreign")),
                "vr": platform == "vr",
                "declaredPlatforms": info.get("declaredPlatforms") or [],
                "customLauncher": custom,
            })
        self._games = new_games
        return games

    def getCover(self, gameId):
        """Tek oyunun kapağı (dataURL). Dosya değişmedikçe önbellekten döner."""
        g = self._games.get(gameId) or {}
        path = g.get("cover_path")
        if not path:
            return None
        try:
            key = (path, os.path.getmtime(path))
        except OSError:
            return None
        cache = getattr(self, "_cover_cache", None)
        if cache is None:
            cache = self._cover_cache = {}
        if key not in cache:
            try:
                cache[key] = _image_to_data_url(path)
            except Exception:
                return None
        return cache[key]

    # ------------------------------------------------------------------ overrides

    OVERRIDES_FILE = DATA_DIR / "game_overrides.json"

    def _load_overrides(self):
        try:
            if self.OVERRIDES_FILE.exists():
                with open(self.OVERRIDES_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            pass
        return {}

    def setGameInfo(self, gameId, name="", team=""):
        """Persist an organizer correction of a game's display name / team. Used
        when a dev typed an ASCII/wrong title on itch (e.g. 'Olulere Gecit Yok')."""
        name = (name or "").strip()
        team = (team or "").strip()
        ov = self._load_overrides()
        entry = ov.get(gameId, {})
        if name:
            entry["game"] = name
        if team:
            entry["team"] = team
        if entry:
            ov[gameId] = entry
        try:
            with open(self.OVERRIDES_FILE, "w", encoding="utf-8") as f:
                json.dump(ov, f, ensure_ascii=False, indent=2)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        if gameId in self._games and name:
            self._games[gameId]["name"] = name
        return {"ok": True}

    # ------------------------------------------------------------- özel başlatıcı

    def _save_overrides(self, ov):
        tmp = Path(str(self.OVERRIDES_FILE) + f".{threading.get_ident()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(ov, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.OVERRIDES_FILE)

    def setCustomLauncher(self, gameId, path):
        """Oyunun başlatıcısını organizatörün seçtiği dosya yapar (exe/jar/love/bat/cmd;
        oyun klasörü dışından olabilir). Kalıcı: game_overrides.json → {id: {"launcher": yol}}."""
        path = os.path.abspath(str(path or "").strip().strip('"'))
        if not gameId:
            return {"ok": False, "error": "Game not found"}
        if not os.path.isfile(path):
            return {"ok": False, "error": "not_found"}
        if not path.lower().endswith(ORG.LAUNCHER_EXTS):
            return {"ok": False, "error": "unsupported_type"}
        ov = self._load_overrides()
        entry = ov.get(gameId) if isinstance(ov.get(gameId), dict) else {}
        entry["launcher"] = path
        ov[gameId] = entry
        try:
            self._save_overrides(ov)
        except OSError as e:
            return {"ok": False, "error": str(e)}
        g = self._games.get(gameId)
        if g is not None:
            g["candidates"] = [path] + [c for c in g.get("candidates", [])
                                        if os.path.normcase(c) != os.path.normcase(path)]
            g["custom"] = path
            g["web"] = False
        runtime = None
        try:
            ORG.launch_command(path)
        except ORG.RuntimeMissing as e:
            runtime = e.runtime
        return {"ok": True, "path": path, "platform": ORG.platform_of_launcher(path),
                "runtimeMissing": runtime}

    def clearCustomLauncher(self, gameId):
        ov = self._load_overrides()
        entry = ov.get(gameId)
        if isinstance(entry, dict) and "launcher" in entry:
            entry.pop("launcher", None)
            if entry:
                ov[gameId] = entry
            else:
                ov.pop(gameId, None)
            try:
                self._save_overrides(ov)
            except OSError as e:
                return {"ok": False, "error": str(e)}
        g = self._games.get(gameId)
        if g is not None and g.get("custom"):
            c = g["custom"]
            g["candidates"] = [x for x in g.get("candidates", []) if x != c]
            g["custom"] = None
        return {"ok": True}

    def pickCustomLauncher(self, gameId):
        """Dosya seçme penceresi → setCustomLauncher. İptal: {"ok": False, "cancelled": True}."""
        import webview
        g = self._games.get(gameId) or {}
        try:
            result = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                directory=g.get("folder") or "",
                file_types=("Game launcher (*.exe;*.jar;*.love;*.bat;*.cmd)", "All files (*.*)"),
            )
        except Exception as e:
            return {"ok": False, "error": str(e)}
        if not result or not result[0]:
            return {"ok": False, "cancelled": True}
        return self.setCustomLauncher(gameId, result[0])

    # ------------------------------------------------------------- oyun klasörü bilgisi

    def getGamesDirInfo(self):
        """İndir ekranı: oyun klasörü yolu + bu jam'e ait olmayan klasör sayısı.
        foreign = jam'i eşleşmeyen oyunlar + kalıntı klasörler (boş / yalnız .broken);
        stale = yalnız kalıntılar; games = listede görünen (yabancı olmayan) oyun sayısı."""
        cfg = self._load_config()
        path = (cfg.get("paths") or {}).get("gamesDir", "") or ""
        out = {"path": path, "exists": bool(path) and os.path.isdir(path),
               "foreign": 0, "games": 0, "stale": 0}
        if not out["exists"]:
            return out
        itch = cfg.get("itch") if isinstance(cfg.get("itch"), dict) else {}
        cur = ORG.jam_slug(itch.get("jamUrl") or "")
        try:
            dirs, stale = ORG.game_dirs_ex(path)
        except OSError:
            return out
        foreign = sum(1 for _gid, gp in dirs if ORG.is_foreign(ORG.read_metadata(gp), cur))
        out.update(games=len(dirs) - foreign, foreign=foreign + len(stale), stale=len(stale))
        return out

    def openGamesDir(self):
        return self.openGamesFolder()

    # ------------------------------------------------------------- elle sunum

    def launchManual(self, gameId, minutes, opts=None):
        """ELLE SUNUM: oyun süreci BAŞLATILMADAN sunum başlar (takım kendi bilgisayarından
        sunar; Linux/Mac/Android yapıları ve her sorunlu oyun için). Süre "Süreyi başlat"
        akışıyla (startTimer) başlar; oyun üstü kapı/şerit penceresi açılmaz, kiosk/kill
        uygulanmaz. Olaylar normal başlatmayla aynı (timer:waiting/started/tick/timesup,
        game:closed); yükleri ek olarak "manual": True taşır."""
        if gameId not in self._games:
            return {"ok": False, "error": "Game not found"}
        g = self._games[gameId]

        # önceki oyunu / overlay'i / web sunucusunu kapat (launchGame ile aynı)
        self._timer_stop.set()
        self._kiosk_release()
        self._kill_overlay()
        # önce süreç (tarayıcı) öldürülür, SONRA sunucu/profil: canlı Chromium profili silinemiyordu
        # (temp'te jamdeck_web_* birikiyordu) ve rmtree denemesi kapanışı ~1.5–4 sn geciktiriyordu
        if self._active_process and self._active_process.poll() is None:
            self._kill_pid(self._active_process.pid)
        self._stop_web_server()
        self._active_process = None
        self._game_hwnd = None
        self._active_game_id = gameId
        stop_ev = threading.Event()
        self._timer_stop = stop_ev

        if self._voting is not None and self._voting.is_running:
            try:
                self._voting.set_current({"id": gameId, "name": g.get("name") or gameId})
            except Exception:
                pass

        cfg = self._load_config()
        launcher = cfg.get("launcher", {}) or {}
        on_timeup = launcher.get("onTimeUp", "kill")
        try:
            kill_delay = max(0, min(30, int(float(launcher.get("killDelay", 5)))))
        except (TypeError, ValueError):
            kill_delay = 5
        try:
            total_secs = max(1, int(float(minutes) * 60))
        except (TypeError, ValueError):
            total_secs = 5 * 60

        next_text = str((opts or {}).get("next") or "").strip() if isinstance(opts, dict) else ""
        gate_req = threading.Event()
        my_gate = {"stop": stop_ev, "req": gate_req, "dir": None, "manual": True}
        self._gate = my_gate

        def run():
            try:
                self._emit("timer:waiting", {"remaining": total_secs, "manual": True})
                while not stop_ev.is_set() and not gate_req.wait(0.1):
                    pass
                if self._gate is my_gate:
                    self._gate = None
                if stop_ev.is_set():
                    return
                t0 = my_gate.get("t0") or time.time()
                self._emit("timer:started", {"remaining": total_secs, "manual": True})
                end_at = t0 + total_secs
                remaining = total_secs
                while remaining > 0 and not stop_ev.is_set():
                    self._emit("timer:tick", {"remaining": remaining, "manual": True})
                    if stop_ev.wait(max(0.0, min(1.0, end_at - time.time() - (remaining - 1)))):
                        break
                    remaining = max(0, int(-(-(end_at - time.time()) // 1)))
                if stop_ev.is_set():
                    return
                self._emit("timer:tick", {"remaining": 0, "manual": True})
                tu = {"mode": on_timeup, "delay": kill_delay, "manual": True}
                if next_text:
                    tu["next"] = next_text      # şerit yok: "Sıradaki" metni arayüze olayla gider
                self._emit("timer:timesup", tu)
                if on_timeup == "kill":
                    # kapatılacak süreç yok: gecikme sonunda sunum biter (arayüz listeye döner)
                    if not stop_ev.wait(kill_delay):
                        self._emit("game:closed", {"manual": True})
                # warn/return: sunum açık kalır; "Durdur" (stopGame) game:closed yayınlar
            except Exception:
                import traceback
                self._log_exc("launchManual", traceback.format_exc())

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True, "manual": True}

    def launchGame(self, gameId, exeIndex, minutes, opts=None):
        """opts (isteğe bağlı, eski 3 argümanlı çağrı da çalışır):
        {"number": Sunum programındaki sıra no, "mode": "light"|"dark" arayüz modu}
        → oyun üstü süre şeridine iletilir. {"manual": True} → launchManual (oyun açılmaz)."""
        if isinstance(opts, dict) and opts.get("manual"):
            return self.launchManual(gameId, minutes, opts)
        if gameId not in self._games:
            return {"ok": False, "error": "Game not found"}

        g = self._games[gameId]
        # aşama aşama başlatma süresi (ms, çağrıdan itibaren) → app.log "launch" satırı + _last_launch_timing
        t_call = time.perf_counter()
        timing = []

        def mark(name):
            timing.append((name, round((time.perf_counter() - t_call) * 1000)))

        # Kill previous game / overlay / web server
        self._timer_stop.set()
        self._kiosk_release()
        self._kill_overlay()
        # önce süreç (tarayıcı) öldürülür, SONRA sunucu/profil: canlı Chromium profili silinemiyordu
        # (temp'te jamdeck_web_* birikiyordu) ve rmtree denemesi kapanışı ~1.5–4 sn geciktiriyordu
        if self._active_process and self._active_process.poll() is None:
            self._kill_pid(self._active_process.pid)
        self._stop_web_server()
        mark("prev_closed")

        cfg = self._load_config()
        launcher = cfg.get("launcher", {}) or {}
        force_fs = self._force_fullscreen_for(gameId, launcher)
        engine = "web" if g.get("web") else None

        cmd = exe_path = None
        if not g.get("web"):
            try:
                exe_path = g["candidates"][int(exeIndex)]
            except (IndexError, TypeError, ValueError):
                return {"ok": False, "error": "Geçersiz exe seçimi"}
            try:
                # .exe doğrudan; .jar → javaw -jar; .love → love; .bat/.cmd → cmd /c
                cmd = ORG.launch_command(exe_path)
            except ORG.RuntimeMissing as e:
                return {"ok": False, "error": "runtime_missing", "runtime": e.runtime}
            # TAM EKRAN (1/2): motorun kendi bayrağı (yalnız doğrudan .exe; jar/love/bat'a bayrak yok)
            engine = "other"
            if force_fs and cmd == [exe_path]:
                try:
                    engine, eng_ver = FS.engine_of_launcher(exe_path)
                    cmd = cmd + FS.fullscreen_args(engine, eng_ver)
                except Exception:
                    engine = "other"

        on_timeup = launcher.get("onTimeUp", "kill")
        # Kurulum'daki "Kapatma gecikmesi" ayarı (0–30 sn). Eskiden 5'e sabitlenmişti ama
        # arayüz kendi sayacıyla ayardaki süreyi gösterip oyunu O ANDA kapatıyordu →
        # iki farklı süre. Artık tek kaynak bu ayar; kapatmayı yalnız backend yapar.
        try:
            kill_delay = max(0, min(30, int(float(launcher.get("killDelay", 5)))))
        except (TypeError, ValueError):
            kill_delay = 5
        show_overlay = launcher.get("timerOverlay", True)
        # süre sınırı uygulanan her modda (kill/warn/return) kapı çıkar; startGate=False eski davranış
        use_gate = bool(launcher.get("startGate", True))
        lang = (cfg.get("jam", {}) or {}).get("language", "tr")
        try:
            app_txt = i18n_section("app", lang) or {}
        except Exception:
            app_txt = {}
        kiosk_on = bool(launcher.get("kioskLock", True))
        accent = cfg.get("theme", {}).get("colors", {}).get("accent", "#00f2ff")
        opts = opts if isinstance(opts, dict) else {}
        ov_number = _overlay_number(opts.get("number"))
        ov_mode = opts.get("mode") if opts.get("mode") in ("light", "dark") else resolve_ui_mode(cfg.get("theme"))
        # "Süre bitti" mührünün altındaki "Sıradaki: 08 · Dash" (arayüz yerelleştirip verir); boşsa bayrak yok
        ov_next = str(opts.get("next") or "").strip() or None

        try:
            total_secs = max(1, int(float(minutes) * 60))
        except (TypeError, ValueError):
            total_secs = 5 * 60

        # BAŞLATMA KAPISI: süre oyun açılınca değil, "Süreyi başlat"a basılınca başlar (yükleme süresi
        # sunumdan yemez). Kapı + şerit aynı overlay alt sürecidir. HIZ: overlay oyunla AYNI ANDA başlar —
        # kapı oyun yüklenirken "Oyun açılıyor…" der (seyirci/organizatör bir şey olduğunu görür); oyun
        # penceresi görününce api gate_dir/ready yazar → düğme "Süreyi başlat" olur. Overlay başlama anını
        # gate_dir/started'a yazar; arayüzden başlatma (startTimer) gate_dir/start.req yazar. Yüklenirken
        # Esc → gate_dir/cancel (oyun kapatılır). Zaman aşımıyla kendiliğinden başlama YOK.
        gate_dir = tempfile.mkdtemp(prefix="jd_gate_") if use_gate else None
        ov = {"p": None}

        def spawn_overlay(loading):
            try:
                args = self._overlay_cmd() + overlay_argv(
                    total_secs / 60.0, accent, os.getpid(), app_txt.get("times_up") or "",
                    number=ov_number, mode=ov_mode, gate=gate_dir,
                    gate_label=app_txt.get("gate_start") or "Süreyi başlat" if use_gate else None,
                    gate_title=(g.get("name") or "") if use_gate else None,
                    gate_dur=_fmt_minutes(total_secs, app_txt.get("min_unit") or "dk") if use_gate else None,
                    gate_hwnd=None if loading else getattr(self, "_game_hwnd", None),
                    strip=show_overlay, next_text=ov_next,
                    gate_wait=_gate_text(app_txt, lang, "gate_loading") if loading else None,
                    gate_cancel=_gate_text(app_txt, lang, "gate_cancel") if loading else None)
                flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                ov["p"] = subprocess.Popen(args, creationflags=flags)
                self._active_overlay = ov["p"]
            except Exception:
                import traceback
                self._log_exc("overlay", traceback.format_exc())

        if use_gate:
            spawn_overlay(loading=True)
            mark("overlay_spawned")

        def abort(err):
            # süreç başlatılamadı: önceden açılan kapıyı sahipsiz bırakma
            p = ov["p"]
            if p is not None and p.poll() is None:
                try:
                    p.terminate()
                except Exception:
                    pass
            if gate_dir:
                shutil.rmtree(gate_dir, ignore_errors=True)
            return err

        # oyun süreci kapıdan SONRA başlar: büyük exe'lerde CreateProcess (antivirüs taraması) ~0.5 sn
        # sürebiliyor; kapı bu sırada zaten açılıyor
        if g.get("web"):
            proc = self._launch_web(g)
            if proc is None:
                return abort({"ok": False, "error": "Web oyunu açılamadı (tarayıcı/dizin yok)"})
        else:
            try:
                _allow_foreground()
                proc = subprocess.Popen(cmd, cwd=os.path.dirname(exe_path))
            except Exception as e:
                return abort({"ok": False, "error": str(e)})
        mark("game_spawned")

        self._game_hwnd = None
        web_httpd = self._active_web_server  # this launch's server (None for exe)
        self._active_process = proc
        self._active_game_id = gameId
        # HER başlatmaya AYRI durdurma bayrağı: eskiden tek Event set()+clear() ediliyordu;
        # clear() o kadar hızlı geliyordu ki önceki oyunun zamanlayıcısı durduğunu hiç
        # görmüyor, eski oyun ölünce YENİ oyunun sayaç overlay'ini kapatıyordu.
        stop_ev = threading.Event()
        self._timer_stop = stop_ev

        # push the launched game to the voting screen (if server running)
        # NOTE: no cover — voter page only needs the name; large cover dataURLs
        # bloat /api/current and stall phones.
        # was_listed: başlatma tutmazsa (çöktü/iptal) telefon listesini önceki hâline döndürmek için
        was_listed = bool(self._voting is not None and gameId in getattr(self._voting, "launched_games", {}))
        if self._voting is not None and self._voting.is_running:
            g = self._games.get(gameId, {})
            try:
                self._voting.set_current({"id": gameId, "name": g.get("name") or gameId})
            except Exception:
                pass


        def timer_run():
            def kill_own_overlay():
                # yalnız BU başlatmanın overlay'ini kapat (yeni oyununkine dokunma)
                p = ov["p"]
                if p is not None and p.poll() is None:
                    try:
                        p.terminate()
                    except Exception:
                        pass

            def withdraw_vote_listing():
                # oyun hiç görünmedi: telefonlarda "şimdi sunuluyor" kalmasın, oy listesine yeni
                # girdiyse çıksın (arayüz de bu oyunu sunulmuş saymaz)
                vs = self._voting
                if vs is not None and vs.is_running:
                    try:
                        vs.withdraw_launch(gameId, drop=not was_listed)
                    except Exception:
                        pass

            def log_timing(extra=""):
                self._last_launch_timing = list(timing)
                self._log_exc("launch", f"{gameId} engine={engine} " + " ".join(
                    f"{n}={ms}ms" for n, ms in timing) + (" " + extra if extra else ""))

            def cleanup_web():
                # kiosk kilidini yalnız HÂLÂ bu başlatma güncelse kaldır (yeni oyununkine dokunma)
                if self._timer_stop is stop_ev:
                    self._kiosk_release()
                if web_httpd:
                    self._stop_web_server(web_httpd)

            # arayüz için: oyun yükleniyor (kapı "Oyun açılıyor…" der); pencere gelince timer:waiting
            if not stop_ev.is_set():
                self._emit("game:loading", {"remaining": total_secs, "engine": engine})
            # kiosk kilidi yükleme sırasında da açık (kapı perdesi Alt+Tab ile atlanmasın); Esc serbest
            if kiosk_on and not stop_ev.is_set():
                self._kiosk_engage()
                mark("kiosk")

            # kapıdaki Esc (gate_dir/cancel) pencere beklemesini de keser
            wait_ev = stop_ev
            cancel_file = os.path.join(gate_dir, "cancel") if gate_dir else None
            if cancel_file:
                wait_ev = threading.Event()

                def watch_cancel():
                    while not wait_ev.is_set():
                        if stop_ev.is_set() or os.path.exists(cancel_file):
                            wait_ev.set()
                            return
                        time.sleep(0.05)
                threading.Thread(target=watch_cancel, daemon=True).start()

            # oyunun ana penceresini bekle (100 ms aralıkla; eski sabit 1 sn bekleme yok)
            found = self._wait_for_window(proc, timeout=60, stop_ev=wait_ev)
            if wait_ev is not stop_ev:
                wait_ev.set()          # izleyici iş parçacığı sonlansın
            mark("window" if found else "no_window")

            if cancel_file and os.path.exists(cancel_file) and not stop_ev.is_set():
                # organizatör yüklenirken Esc'e bastı: oyunu kapat, sunum biter
                if proc.poll() is None:
                    self._kill_pid(proc.pid)
                self._emit("game:closed", {"cancelled": True})
                withdraw_vote_listing()
                kill_own_overlay()
                cleanup_web()
                shutil.rmtree(gate_dir, ignore_errors=True)
                log_timing("cancelled")
                return
            if not found and (stop_ev.is_set() or proc.poll() is not None):
                if not stop_ev.is_set():
                    # oyun penceresi hiç açılmadan süreç bitti (çöktü / eksik DLL / anında çıktı):
                    # arayüz bunu normal "bitti" sanıp oyunu "sunuldu" işaretliyordu → failed bayrağı
                    self._emit("game:closed", {"failed": True})
                    withdraw_vote_listing()
                kill_own_overlay()
                cleanup_web()
                if gate_dir:
                    shutil.rmtree(gate_dir, ignore_errors=True)
                log_timing("closed_before_window")
                return
            # zaman aşımı ama süreç yaşıyor (pencere bulunamadı): kapı yine etkinleşir; süre bitince
            # oyun yine kapatılır → hiçbir şey sahipsiz kalmaz (eskiden game:closed deyip süreci bırakıyordu)

            hwnd = getattr(self, "_game_hwnd", None) if found else None
            # TAM EKRAN (2/2): pencere monitörü kaplamıyorsa kenarlıksız tam ekrana zorla (arka planda,
            # birkaç kez yeniden denetler; z-sırasına dokunmaz → kapı/şerit üstte kalır)
            # Web oyunu: Chromium --start-fullscreen zaten tam ekran; kendi geçişi sırasında (1 px eksik
            # ara durum) müdahale etmeyelim
            if force_fs and hwnd and engine != "web":
                self._start_fullscreen_enforcer(proc, stop_ev, engine, gameId)

            gate_req = threading.Event()
            my_gate = {"stop": stop_ev, "req": gate_req, "dir": gate_dir} if use_gate else None
            if not stop_ev.is_set():
                self._gate = my_gate

            def clear_gate():   # yalnız KENDİ kapımı temizle (yeni oyununkine dokunma)
                if self._gate is my_gate:
                    self._gate = None

            if gate_dir:
                _write_atomic(os.path.join(gate_dir, "ready"), str(hwnd or ""))
                mark("gate_ready")
            elif show_overlay and not stop_ev.is_set():
                spawn_overlay(loading=False)     # kapısız (startGate=False): şerit pencereyle birlikte
                mark("overlay_spawned")
            log_timing()

            t0 = time.time()
            if use_gate:
                self._emit("timer:waiting", {"remaining": total_secs})
                started_file = os.path.join(gate_dir, "started")
                t0 = None
                while not stop_ev.is_set():
                    if os.path.exists(started_file):
                        try:
                            t0 = float(open(started_file, encoding="utf-8").read().strip())
                        except (OSError, ValueError):
                            t0 = None
                        if t0 is not None:
                            break
                    if gate_req.is_set():
                        t0 = my_gate.get("t0") or time.time()
                        break
                    if proc.poll() is not None:     # oyun kapı beklerken kapandı/çöktü
                        clear_gate()
                        self._emit("game:closed", {})
                        kill_own_overlay()
                        cleanup_web()
                        shutil.rmtree(gate_dir, ignore_errors=True)
                        return
                    time.sleep(0.1)
                if t0 is not None and not stop_ev.is_set():
                    _bring_to_front(getattr(self, "_game_hwnd", None))
            clear_gate()
            if gate_dir:
                # kapı arayüzden açıldıysa start.req'i overlay okusun diye dizini hemen silme
                threading.Timer(3.0, lambda d=gate_dir: shutil.rmtree(d, ignore_errors=True)).start()

            if not stop_ev.is_set():
                self._emit("timer:started", {"remaining": total_secs})
            # duvar saatine göre say: toplam süre tam (yavaş tik/uyku kaydırmaz)
            end_at = (t0 or time.time()) + total_secs
            remaining = total_secs
            while remaining > 0 and not stop_ev.is_set():
                self._emit("timer:tick", {"remaining": remaining})
                if stop_ev.wait(max(0.0, min(1.0, end_at - time.time() - (remaining - 1)))):
                    break
                remaining = max(0, int(-(-(end_at - time.time()) // 1)))
                if proc.poll() is not None:
                    self._emit("game:closed", {})
                    kill_own_overlay()
                    cleanup_web()
                    return

            if stop_ev.is_set():
                kill_own_overlay()
                cleanup_web()
                return

            self._emit("timer:tick", {"remaining": 0})
            self._emit("timer:timesup", {"mode": on_timeup, "delay": kill_delay})

            if on_timeup == "kill":
                # gecikme boyunca "Durdur"/yeni oyun gelirse beklemeyi kes
                if not stop_ev.wait(kill_delay):
                    if proc.poll() is None:
                        self._kill_pid(proc.pid)
                    self._emit("game:closed", {})
                kill_own_overlay()
                cleanup_web()
                return

            # "warn" / "return": oyun AÇIK kalır. warn'da oyun üstündeki "SÜRE BİTTİ"
            # uyarısı birkaç sn görünür; sonra sunucu (web oyunu) oyun kapanana dek yaşar.
            if on_timeup == "warn":
                stop_ev.wait(6)
            kill_own_overlay()
            while not stop_ev.is_set() and proc.poll() is None:
                stop_ev.wait(1)
            if not stop_ev.is_set():
                self._emit("game:closed", {})
            cleanup_web()

        threading.Thread(target=timer_run, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------- başlatma yardımcıları

    def _overlay_cmd(self):
        """Overlay alt sürecinin komut başı: frozen exe kendini `--overlay` ile; dev'de python main.py."""
        args = [sys.executable]
        if sys.executable.lower().endswith(("python.exe", "pythonw.exe")):
            args.append(sys.argv[0])
        args.append("--overlay")
        return args

    def _prewarm_overlay(self):
        """Uygulama açılışında overlay alt sürecini bir kez pencere göstermeden çalıştır (--warmup):
        exe/DLL'ler disk önbelleğine girer, antivirüs ilk taramayı şimdi yapar → ilk sunumda kapı
        soğuk açılıştaki ~1.9 sn yerine ~0.5 sn'de görünür. Hata olursa sessizce vazgeçer."""
        try:
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            subprocess.Popen(self._overlay_cmd() + ["--warmup"], creationflags=flags,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

    def _force_fullscreen_for(self, gameId, launcher=None):
        """Bu oyunda tam ekran zorlansın mı: launcher.forceFullscreen (varsayılan açık) VE oyun bazında
        game_overrides.json → {id: {"noForceFullscreen": true}} yoksa."""
        if launcher is None:
            launcher = (self._load_config().get("launcher", {}) or {})
        if not bool(launcher.get("forceFullscreen", True)):
            return False
        entry = self._load_overrides().get(gameId)
        return not (isinstance(entry, dict) and entry.get("noForceFullscreen"))

    GAME_OPTIONS = ("noForceFullscreen",)

    def setGameOption(self, gameId, key, value):
        """Oyun bazında seçenek (kalıcı, game_overrides.json). Şimdilik: "noForceFullscreen" (bool) —
        bu oyunu tam ekrana zorlama (motor bayrağı da eklenmez)."""
        if key not in self.GAME_OPTIONS:
            return {"ok": False, "error": "unknown_option"}
        if not gameId:
            return {"ok": False, "error": "Game not found"}
        ov = self._load_overrides()
        entry = ov.get(gameId) if isinstance(ov.get(gameId), dict) else {}
        if value:
            entry[key] = True
        else:
            entry.pop(key, None)
        if entry:
            ov[gameId] = entry
        else:
            ov.pop(gameId, None)
        try:
            self._save_overrides(ov)
        except OSError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "gameId": gameId, key: bool(value)}

    # ------------------------------------------------------------- liste dışı
    def _excluded_ids(self):
        return {gid for gid, e in self._load_overrides().items()
                if isinstance(e, dict) and e.get("excluded")}

    def _sync_excluded(self):
        if self._voting is not None and self._voting.is_running:
            try:
                self._voting.set_excluded(self._excluded_ids())
            except Exception:
                pass

    def setGameExcluded(self, gameId, value=True):
        """Oyunu liste dışı bırak / geri al (kalıcı, game_overrides.json → {id: {"excluded": true}}).
        Liste dışı oyun programda, sıra numaralarında, telefon oy listesinde ve sonuçlarda yer almaz.
        Dosyalarına ve verilmiş oylarına DOKUNULMAZ; geri alınınca eski sırasına oylarıyla döner.
        Geri almada güncel oyun listesi de döner (arayüz ikinci kez taramasın)."""
        if not isinstance(gameId, str) or not gameId:
            return {"ok": False, "error": "Game not found"}
        ov = self._load_overrides()
        entry = ov.get(gameId) if isinstance(ov.get(gameId), dict) else {}
        if value:
            entry["excluded"] = True
        else:
            entry.pop("excluded", None)
        if entry:
            ov[gameId] = entry
        else:
            ov.pop(gameId, None)
        try:
            self._save_overrides(ov)
        except OSError as e:
            return {"ok": False, "error": str(e)}
        out = {"ok": True, "gameId": gameId, "excluded": bool(value)}
        if value:
            self._games.pop(gameId, None)
        else:
            try:
                out["games"] = self.scanGames()
            except Exception:
                pass
        self._sync_excluded()
        if not value and self._voting is not None and self._voting.is_running and gameId in self._games:
            # daha önce sunulduysa telefon oy listesine geri gelsin
            try:
                pres = ((self._load_config().get("presentation") or {}).get("presented")) or []
                if gameId in pres:
                    self._voting.add_presented([{"id": gameId, "name": self._games[gameId].get("name") or gameId}])
            except Exception:
                pass
        try:
            self._push_presentation_numbers()
        except Exception:
            pass
        return out

    def getGameOptions(self, gameId):
        entry = self._load_overrides().get(gameId)
        entry = entry if isinstance(entry, dict) else {}
        return {k: bool(entry.get(k)) for k in self.GAME_OPTIONS}

    def _proc_pids(self, proc):
        """Sürecin ve tüm alt süreçlerinin pid'leri; süreç yoksa None (launcher → asıl oyun exe'si)."""
        pids = {proc.pid}
        try:
            import psutil
            for child in psutil.Process(proc.pid).children(recursive=True):
                pids.add(child.pid)
        except ImportError:
            pass
        except Exception:
            return None
        return pids

    def _start_fullscreen_enforcer(self, proc, stop_ev, engine, gameId):
        """Arka planda FS.enforce: oyun ana penceresini birkaç sn boyunca denetler, kaplamıyorsa zorlar.
        Oyun pencereyi yeniden yaratırsa yenisi izlenir (ve kapı/odak için _game_hwnd güncellenir)."""
        def get_hwnd():
            pids = self._proc_pids(proc)
            cur = FS.find_main_window(pids) if pids else None
            if cur and self._timer_stop is stop_ev:
                self._game_hwnd = cur
            return cur

        def run():
            try:
                res = FS.enforce(get_hwnd, lambda: stop_ev.is_set() or proc.poll() is not None)
                self._last_fullscreen = {"gameId": gameId, "engine": engine, "results": res}
                self._log_exc("fullscreen", f"{gameId} engine={engine} " + ",".join(res))
            except Exception:
                import traceback
                self._log_exc("fullscreen", traceback.format_exc())
        threading.Thread(target=run, daemon=True).start()

    def shutdown(self):
        """Pencere kapanınca çağrılır (main.py). Eskiden hiçbir şey kapatılmıyordu:
        bekleyen oylar (≤1.5 sn) diske yazılmadan kaybolabiliyor, Funnel yönlendirmesi
        ölü porta açık kalıyor, sunulan oyun + oyun üstü sayaç ekranda sahipsiz kalıyordu.
        Her adım ayrı korunur; biri hata verse de diğerleri çalışır."""
        steps = []
        def step(name, fn):
            try:
                fn()
                steps.append(name)
            except Exception:
                import traceback
                self._log_exc("shutdown:" + name, traceback.format_exc())
        def game():
            self._timer_stop.set()
            self._kiosk_release()
            self._kill_overlay()
            # önce süreç (tarayıcı) öldürülür, SONRA sunucu/profil: canlı Chromium profili silinemiyordu
            # (temp'te jamdeck_web_* birikiyordu) ve rmtree denemesi kapanışı ~1.5–4 sn geciktiriyordu
            if self._active_process and self._active_process.poll() is None:
                self._kill_pid(self._active_process.pid)
            self._stop_web_server()
        step("game", game)
        def voting():
            if self._voting is not None and self._voting.is_running:
                self._voting.stop()      # bekleyen oyları diske yazar
        step("voting", voting)
        def tunnel():
            if self._tunnel:
                port = (self._voting_info or {}).get("port") if isinstance(self._voting_info, dict) else None
                self._tunnel = None
                self._tun().funnel_stop(port)   # SENKRON: süreç kapanmadan bitmeli
        step("tunnel", tunnel)
        step("countdown", self.stopCountdownServer)
        return steps

    def _kiosk_engage(self):
        try:
            try:
                from backend.kiosk import KioskLock
            except ImportError:
                from kiosk import KioskLock
            self._kiosk_release()
            self._kiosk = KioskLock()
            self._kiosk.start()
        except Exception:
            import traceback
            self._log_exc("kiosk", traceback.format_exc())

    def _kiosk_release(self):
        k = self._kiosk
        self._kiosk = None
        if k is not None:
            try:
                k.stop()
            except Exception:
                pass

    def startTimer(self):
        """Arayüzden "Süreyi başlat": bekleyen başlatma kapısını aç, süreyi şimdi başlat."""
        gate = self._gate
        if not gate or gate["stop"].is_set():
            return {"ok": False, "error": "no_gate"}
        gate.setdefault("t0", time.time())
        if gate.get("dir"):
            try:   # başlama anı dosyada: şerit api ile aynı andan saysın
                with open(os.path.join(gate["dir"], "start.req"), "w", encoding="utf-8") as f:
                    f.write(repr(gate["t0"]))
            except OSError:
                pass
        gate["req"].set()
        return {"ok": True}

    def stopGame(self):
        self._timer_stop.set()
        self._kiosk_release()
        self._kill_overlay()
        # önce süreç (tarayıcı) öldürülür, SONRA sunucu/profil: canlı Chromium profili silinemiyordu
        # (temp'te jamdeck_web_* birikiyordu) ve rmtree denemesi kapanışı ~1.5–4 sn geciktiriyordu
        if self._active_process and self._active_process.poll() is None:
            self._kill_pid(self._active_process.pid)
        self._stop_web_server()

        self._emit("game:closed", {})
        return {"ok": True}

    # ------------------------------------------------------------------ web games

    def _launch_web(self, g):
        """Serve a web/HTML5 build locally and open it in a controllable kiosk
        browser window. Returns the browser process (killed on time-up) or None."""
        browser = _find_browser()
        if not browser:
            return None
        index_dir = g.get("index_dir") or _find_web_index(g["folder"])
        if not index_dir:
            return None
        try:
            from backend.web_server import serve_folder
        except Exception:
            from web_server import serve_folder
        httpd, port = serve_folder(index_dir)
        # tek dosyalık web oyunlarında giriş dosyası index.html değildir (ör. "Arıza.html")
        entry = g.get("index_file") or "index.html"
        url = f"http://127.0.0.1:{port}/{urllib.parse.quote(entry)}"
        tmp = tempfile.mkdtemp(prefix="jamdeck_web_")
        try:
            _allow_foreground()
            proc = subprocess.Popen([
                browser, f"--app={url}", "--start-fullscreen", "--new-window",
                "--no-first-run", "--no-default-browser-check",
                "--autoplay-policy=no-user-gesture-required",
                f"--user-data-dir={tmp}",
            ])
        except Exception:
            try:
                httpd.shutdown()
            except Exception:
                pass
            shutil.rmtree(tmp, ignore_errors=True)
            return None
        self._active_web_server = httpd
        self._active_web_profile = tmp
        return proc

    def _stop_web_server(self, server=None):
        """Shut down the running web-game server. With no arg, stops the current
        one and cleans its temp browser profile; with an explicit server, only
        stops that instance (used by a finishing timer thread, race-safe)."""
        srv = server or self._active_web_server
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:
                pass
        if server is None or server is self._active_web_server:
            self._active_web_server = None
            if self._active_web_profile:
                _remove_dir_eventually(self._active_web_profile)
                self._active_web_profile = None

    # ------------------------------------------------------------------ voting (LAN)

    def _voting_cfg(self):
        return self._load_config().get("voting", copy.deepcopy(DEFAULT_CONFIG["voting"]))

    def startVoting(self):
        # KRİTİK: tüm gövde try/except ile sarılı → ne olursa olsun JS'e {ok,error}
        # döner (asla reject/exception sızdırmaz). Aksi halde PyWebView köprüsünde
        # yutulan hata "Başlat"ı sonsuza dek asardı (frozen build'de gözlendi).
        try:
            try:
                from backend.voting_server import VotingServer
            except Exception:
                from voting_server import VotingServer
            cfg = self._voting_cfg()
            # voter sayfası organizatörün temasıyla servis edilir
            full_cfg = self._load_config()
            if voting_weights_all_zero(cfg):
                # her oyun 0 puan alırdı → başlatma; arayüz düğmeyi zaten kapatır, bu son savunma
                lang = (full_cfg.get("jam", {}) or {}).get("language", "tr")
                return {"ok": False, "error": "zero_weights",
                        "detail": i18n_section("app", lang).get("vote_zero_weights")
                        or "All group weights are 0, so every game would score 0."}
            theme = full_cfg.get("theme", {}) or {}
            lang = (full_cfg.get("jam", {}) or {}).get("language", "tr")
            # değiştirilmemiş varsayılan kategori/grup etiketlerini jam diline çevir
            localize_vote_defaults(cfg, lang)
            brand = {
                "jamName": (full_cfg.get("jam", {}) or {}).get("name", ""),
                "logo": (full_cfg.get("jam", {}) or {}).get("logo"),
                "colors": theme.get("colors", {}) or {},
                "radius": theme.get("radius"),
                "glow": theme.get("glow"),
                "language": lang,
            }
            if self._voting is not None and self._voting.is_running:
                self._voting.stop()
            self._voting = VotingServer()
            res = self._voting.start(port=int(cfg.get("port", 8770)), config=cfg, brand=brand)
            self._voting_info = res if res.get("ok") else {}
            if res.get("ok"):
                # NOT: Windows Firewall (LAN) kuralı KALDIRILDI — online oylama tünelden
                # (localhost) çalışır, loopback firewall'dan muaf → inbound kurala gerek yok.
                self._voting_info = res
                # Sunum sıra numaraları (telefon/QR'da aynı numara görünsün)
                self._push_presentation_numbers()
                # uygulama yeniden açıldı: kalıcı sunum ilerlemesindeki (presentation.presented)
                # oyunlar telefon oy listesine geri gelsin (oy almamış olsalar da)
                try:
                    saved = [g for g in (((full_cfg.get("presentation") or {}).get("presented")) or [])
                             if isinstance(g, str) and g]
                    pres = set(saved)
                    if pres:
                        # oyunlar henüz taranmadıysa (_games boş) kayıtlı sırayla; adlar taramadan gelir
                        ids = [gid for gid in self._effective_order() if gid in pres] or saved
                        self._voting.add_presented(
                            [{"id": gid, "name": (self._games.get(gid) or {}).get("name") or gid}
                             for gid in ids])
                except Exception:
                    pass
                self._sync_excluded()
                # if a game is already running, surface it immediately (name only)
                if self._active_game_id and self._active_game_id in self._games:
                    g = self._games[self._active_game_id]
                    try:
                        self._voting.set_current({"id": self._active_game_id,
                                                  "name": g.get("name") or self._active_game_id})
                    except Exception:
                        pass
            return res
        except Exception as e:
            import traceback
            self._log_exc("startVoting", traceback.format_exc())
            return {"ok": False, "error": "start_failed", "detail": str(e)}

    def stopVoting(self):
        self._stop_tunnel()
        if self._voting is not None:
            try:
                self._voting.stop()
            except Exception:
                pass
        self._voting_info = {}
        return {"ok": True}

    # ---------------------------------------------------- internet voting (Tailscale Funnel)
    def _tun(self):
        try:
            from backend import tunnel as tun
        except Exception:
            import tunnel as tun
        return tun

    def _stop_tunnel(self):
        had = self._tunnel
        self._tunnel = None
        port = None
        if isinstance(self._voting_info, dict):
            self._voting_info.pop("publicUrl", None)
            port = self._voting_info.get("port")
        # funnel kapatmayı UI'ı BLOKLAMADAN, ve yalnız gerçekten açıldıysa yap
        # (tailscale komutları yavaş/takılabilir → 'Durdur' butonu beklemesin)
        if had:
            def _off():
                try:
                    self._tun().funnel_stop(port)   # yalnız kendi yönlendirmemiz
                except Exception:
                    pass
            threading.Thread(target=_off, daemon=True).start()

    def getInternetVotingState(self):
        """Tailscale hazır mı? UI 'İnternet oylaması' açılmadan durumu gösterir."""
        try:
            return self._tun().tailscale_state()
        except Exception as e:
            return {"installed": False, "loggedIn": False, "url": None, "msg": str(e)}

    def startInternetVoting(self):
        """Yerel oylama sunucusunu Tailscale Funnel ile SABİT bir public adrese açar
        (https://makine.tailnet.ts.net — asla değişmez). Sonucu tunnel:ready{url} /
        tunnel:error{error,detail} olayıyla bildirir (asenkron)."""
        if self._voting is None or not self._voting.is_running:
            return {"ok": False, "error": "not_running"}
        if isinstance(self._voting_info, dict) and self._voting_info.get("publicUrl"):
            return {"ok": True, "url": self._voting_info["publicUrl"], "already": True}
        port = int(self._voting_info.get("port") or 8770)
        tun = self._tun()

        def run():
            try:
                # 1) Tailscale kurulu değilse launcher indirip kurar (tek UAC onayı)
                if not tun.tailscale_state()["installed"]:
                    self._emit("tunnel:progress", {"stage": "install", "pct": -1})
                    tun.ensure_tailscale(progress_cb=lambda pct: self._emit(
                        "tunnel:progress", {"stage": "install", "pct": pct}))
                # 2) Tailscale programı kapalıysa servis "NoState"te kalır → başlat
                tun.ensure_tailscale_running()
                # 3) giriş yoksa login akışını tetikle + organizatörün girişini bekle
                if not tun.tailscale_state()["loggedIn"]:
                    self._emit("tunnel:progress", {"stage": "login", "pct": -1})
                    tun.tailscale_up()
                    deadline = time.time() + 180
                    while time.time() < deadline:
                        time.sleep(3)
                        if tun.tailscale_state()["loggedIn"]:
                            break
                    else:
                        self._emit("tunnel:error", {"error": "tailscale_not_logged_in",
                                                    "detail": "login timeout"})
                        return
                # bağlanma sürerken oylama durdurulduysa funnel'ı hiç başlatma
                if self._voting is None or not self._voting.is_running:
                    return
                # 4) Funnel → sabit public adres
                self._emit("tunnel:progress", {"stage": "connect", "pct": -1})
                url = tun.funnel_start(port)
                self._tunnel = True
                if isinstance(self._voting_info, dict):
                    self._voting_info["publicUrl"] = url
                self._emit("tunnel:ready", {"url": url})
            except Exception as e:
                self._stop_tunnel()
                if e.__class__.__name__ == "FunnelNotEnabled":
                    self._emit("tunnel:error", {"error": "funnel_not_enabled",
                                                "enableUrl": getattr(e, "enable_url", ""),
                                                "detail": getattr(e, "detail", "")})
                else:
                    msg = str(e)
                    code = msg.split(":", 1)[0].strip()
                    self._emit("tunnel:error", {"error": code, "detail": msg})

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    def stopInternetVoting(self):
        self._stop_tunnel()
        return {"ok": True}

    def openUrl(self, url):
        """Verilen URL'yi varsayılan tarayıcıda aç (Funnel etkinleştirme linki vb.)."""
        try:
            import webbrowser
            if isinstance(url, str) and url.startswith("http"):
                webbrowser.open(url)
                return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}
        return {"ok": False}

    def getVotingStatus(self):
        closed = self._vs_mod().load_voting_closed()
        if self._voting is not None and self._voting.is_running:
            info = dict(self._voting_info)
            info["running"] = True
            info["closed"] = closed
            return info
        return {"running": False, "closed": closed}

    # ------------------------------------------------- sonuçlandırma = oylamayı kapat
    def finalizeVoting(self):
        """"Oylamayı kapat ve sonuçlandır": yeni oy alınmaz (sıralama tören sırasında
        değişmez). Kalıcıdır (sunucu yeniden başlasa da kapalı kalır); reopenVoting açar."""
        return self._set_voting_closed(True)

    def reopenVoting(self):
        # tüm grup ağırlıkları 0 iken oylama açılmaz (masaüstü + telefondan yönetim "vote.open")
        if voting_weights_all_zero(self._voting_cfg()):
            return {"ok": False, "error": "zero_weights"}
        return self._set_voting_closed(False)

    def _set_voting_closed(self, closed):
        try:
            if self._voting is not None and self._voting.is_running:
                self._voting.set_closed(closed)
            else:
                self._vs_mod().save_voting_closed(closed)
            return {"ok": True, "closed": bool(closed)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------- sunum sırası (kalıcı)
    @staticmethod
    def _clean_order(order):
        out, seen = [], set()
        for gid in order if isinstance(order, list) else []:
            if isinstance(gid, str) and gid and len(gid) <= 400 and gid not in seen:
                seen.add(gid)
                out.append(gid)
            if len(out) >= 5000:
                break
        return out

    def _effective_order(self, order=None):
        """Arayüzle aynı kural: kayıtlı sıradaki oyunlar önce (o sırayla), son taramadaki
        yeni oyunlar sona (tarama sırasıyla), artık olmayanlar düşer."""
        if order is None:
            order = ((self._load_config().get("presentation") or {}).get("order")) or []
        scanned = [gid for gid in self._games.keys()]
        present = set(scanned)
        known = [gid for gid in self._clean_order(order) if gid in present]
        ks = set(known)
        return known + [gid for gid in scanned if gid not in ks]

    def _push_presentation_numbers(self, order=None):
        if self._voting is None or not self._voting.is_running:
            return
        try:
            eff = self._effective_order(order)
            teams = getattr(self, "_teams", {}) or {}
            self._voting.set_numbers({gid: i + 1 for i, gid in enumerate(eff)},
                                     teams={gid: teams.get(gid, "") for gid in eff})
        except Exception:
            pass

    def setPresentationOrder(self, order, teams=None):
        """Sunum programının düzenlenmiş sırasını kaydet ([] = varsayılan/tarama sırası).
        Oylar oyun KİMLİĞİNE bağlıdır; sıra yalnız gösterilen numarayı değiştirir.
        teams (isteğe bağlı): {oyun_id: takım} — telefon koçanında takım adı için."""
        if isinstance(teams, dict):
            self._teams = {str(k): str(v)[:200] for k, v in teams.items()
                           if isinstance(v, str) and v.strip()}
        clean = self._clean_order(order)
        try:
            cfg = self._load_config()
            pres = cfg.get("presentation") if isinstance(cfg.get("presentation"), dict) else {}
            pres["order"] = clean
            cfg["presentation"] = pres
            self.saveConfig(cfg)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        self._push_presentation_numbers(clean)
        return {"ok": True, "order": clean}

    def setUpcoming(self, gameId=None):
        """Ara kart: iki sunum arasında "Sıradaki" oyun (telefon sayfası da gösterebilir)."""
        if self._voting is None or not self._voting.is_running:
            return {"ok": True, "pushed": False}
        g = self._games.get(gameId) if gameId else None
        try:
            self._voting.set_upcoming({"id": gameId, "name": g.get("name") or gameId} if g else None)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "pushed": True}

    def setVotingConfig(self, voting):
        # persist into the saved config + live-update the running server
        cfg = self._load_config()
        cfg["voting"] = voting
        self.saveConfig(cfg)
        if self._voting is not None and self._voting.is_running:
            try:
                self._voting.set_config(voting)
            except Exception:
                pass
        return {"ok": True}

    def getVotingStats(self):
        """Canlı yük göstergesi (oylama ekranı 3 sn'de bir sorar)."""
        if self._voting is not None and self._voting.is_running:
            try:
                return {"ok": True, **self._voting.get_stats()}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": False, "error": "not_running"}

    def getAccessCodes(self):
        """Per-group access mode + one-time codes (claimed flags) + seat usage.
        Only meaningful while the server is running (codes live in the server)."""
        if self._voting is not None and self._voting.is_running:
            try:
                return {"ok": True, "groups": self._voting.get_access_codes()}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": False, "error": "not_running"}

    def releaseName(self, group, name):
        """İsim listesi: yanlış kişinin aldığı ismi serbest bırak (o cihazın bu
        gruptaki oyları silinir)."""
        if self._voting is not None and self._voting.is_running:
            try:
                return self._voting.release_name(group, name)
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": False, "error": "not_running"}

    def releaseAllNames(self, group):
        """İsim listesi: tüm isim bağlarını temizle (prova sonrası). Oylar kalır."""
        if self._voting is not None and self._voting.is_running:
            try:
                return self._voting.release_all_names(group)
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": False, "error": "not_running"}

    def regenerateCodes(self, group):
        """Mint a fresh set of one-time codes for a group (old codes + their
        device bindings become invalid)."""
        if self._voting is not None and self._voting.is_running:
            try:
                return self._voting.regenerate_codes(group)
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": False, "error": "not_running"}

    def getResults(self):
        if self._voting is not None and self._voting.is_running:
            try:
                res = self._voting.get_results()
                cg = self._voting.current_game
                # surface the active game to the in-app screen (strip heavy cover)
                res["current_game"] = {"id": cg["id"], "name": cg.get("name")} if cg else None
                res["running"] = True
                res["closed"] = bool(getattr(self._voting, "closed", False))
                return res
            except Exception as e:
                return {"error": str(e)}
        # Sunucu kapalı: yine de daha önce verilen oylar (votes.json) görünsün ki
        # organizatör sunucuyu başlatmadan inceleyip sıfırlayabilsin.
        try:
            from backend.voting_server import VotingServer
        except Exception:
            from voting_server import VotingServer
        try:
            cfg = self._voting_cfg()
            lang = (self._load_config().get("jam", {}) or {}).get("language", "tr")
            localize_vote_defaults(cfg, lang)
            srv = VotingServer()
            srv.config = cfg
            srv._load_votes()           # votes.json -> srv.votes (thread başlatmaz)
            srv.excluded = self._excluded_ids()
            closed = self._vs_mod().load_voting_closed()
            if not srv.votes:
                return {"games": [], "running": False, "current_game": None, "closed": closed}
            res = srv.get_results()
            res["running"] = False
            res["current_game"] = None
            res["closed"] = closed
            return res
        except Exception as e:
            return {"games": [], "running": False, "current_game": None, "error": str(e)}

    def exportResults(self):
        """Save the detailed technical results as a formatted .xlsx the organizer
        picks the location for. The pretty themed visual is built/exported on the
        frontend (SVG->PNG); this is the audit/technical file only."""
        import webview
        cfg = self._load_config()
        jam_cfg = cfg.get("jam", {}) or {}
        jam_name = (jam_cfg.get("name") or "JamDeck")
        safe = re.sub(r"[^\w\-]+", "_", jam_name).strip("_") or "JamDeck"

        srv = self._voting if (self._voting is not None and self._voting.is_running) else None
        if srv is None:
            try:
                try:
                    from backend.voting_server import VotingServer
                except Exception:
                    from voting_server import VotingServer
                vcfg = self._voting_cfg()
                localize_vote_defaults(vcfg, jam_cfg.get("language", "tr"))
                srv = VotingServer()
                srv.config = vcfg
                srv._load_votes()
                srv.excluded = self._excluded_ids()
                srv._load_access()      # isim→cihaz eşleşmeleri (Excel'de ad görünsün)
                if not srv.votes:
                    return {"ok": False, "error": "no_votes"}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        # Collect team / developer & itch.io URL from gamesDir metadata.json
        game_meta = {}
        games_dir = (cfg.get("paths") or {}).get("gamesDir", "")
        if games_dir and os.path.isdir(games_dir):
            for entry, fp in _game_dirs(games_dir):   # entry = oyun id'si ('gel/oyun' dahil)
                team, url = "", ""
                mp = os.path.join(fp, "metadata.json")
                if os.path.exists(mp):
                    try:
                        with open(mp, "r", encoding="utf-8") as mf:
                            md = json.load(mf)
                        team = ORG.meta_team(md)
                        if not team and isinstance(md.get("authors"), dict):
                            team = ", ".join(md["authors"].keys())
                        url = md.get("url") or md.get("game_url") or ""
                    except Exception:
                        pass
                if entry in self._games and not team:
                    team = self._games[entry].get("team", "") or ""
                game_meta[entry] = {"team": team, "url": url}

        try:
            result = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=f"{safe}_Sonuclar.xlsx",
                file_types=("Excel Workbook (*.xlsx)",),
            )
            if not result:
                return {"ok": False, "cancelled": True}
            path = result if isinstance(result, str) else result[0]
            if not path.lower().endswith(".xlsx"):
                path += ".xlsx"
            srv.export_xlsx(path, game_meta=game_meta, jam_meta={"name": jam_name})
            return {"ok": True, "path": path}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------------------- ek puan
    def _vs_mod(self):
        try:
            from backend import voting_server as vs
        except Exception:
            import voting_server as vs
        return vs

    def getBonus(self):
        try:
            return {"ok": True, "bonus": self._vs_mod().load_bonus()}
        except Exception as e:
            return {"ok": False, "error": str(e), "bonus": {}}

    def setBonus(self, game_id, points, note="", name=""):
        try:
            r = self._vs_mod().set_bonus(game_id, points, note, name)
            if r.get("ok") and self._voting is not None and self._voting.is_running:
                try:
                    self._voting._bump()   # canlı sonuç ekranları yenilensin
                except Exception:
                    pass
            return r
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def resetBonus(self):
        try:
            return self._vs_mod().reset_bonus()
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def resetVotes(self):
        """Clear all collected votes. Works whether the server is running (clears
        the live server's memory + file) or stopped (empties votes.json on disk),
        so leftover test votes can be wiped before an event starts."""
        if self._voting is not None and self._voting.is_running:
            try:
                res = self._voting.reset_votes()
                if res.get("ok"):
                    self._set_voting_closed(False)   # temiz sayfa: oylama yeniden açık
                    # yeni etkinlik = yeni telefon bağlantıları: masaüstü QR'ları getVotingStatus'tan tazeler
                    if isinstance(self._voting_info, dict):
                        self._voting_info.update(self._voting.link_info())
                    res = {**res, "links": True}
                return res
            except Exception as e:
                return {"ok": False, "error": str(e)}
        # server stopped: clear the persisted file directly
        try:
            from backend.voting_server import VOTES_FILE, reset_link_tokens
        except Exception:
            from voting_server import VOTES_FILE, reset_link_tokens
        try:
            with open(VOTES_FILE, "w", encoding="utf-8") as f:
                f.write("[]")
        except IOError as e:
            return {"ok": False, "error": str(e)}
        reset_link_tokens()   # sonraki başlatmada yeni bağlantılar
        self._set_voting_closed(False)
        return {"ok": True}

    # ------------------------------------------------------------- güncelleme
    # GitHub Releases tabanlı kendi kendini güncelleme. Mantık backend/updater.py'de
    # (pywebview'siz test edilir); burada sadece köprü + thread + emit var.

    def getAppInfo(self):
        try:
            from backend.version import APP_VERSION, UPDATE_REPO
        except ImportError:
            from version import APP_VERSION, UPDATE_REPO
        return {
            "version": APP_VERSION,
            "frozen": bool(getattr(sys, "frozen", False)),
            "repo": UPDATE_REPO,
        }

    def checkUpdate(self):
        try:
            from backend import updater
            from backend.version import APP_VERSION, UPDATE_REPO, is_newer
        except ImportError:
            import updater
            from version import APP_VERSION, UPDATE_REPO, is_newer
        r = updater.check_github(UPDATE_REPO)
        r["current"] = APP_VERSION
        r["hasUpdate"] = bool(r.get("ok") and r.get("latest") and is_newer(r["latest"], APP_VERSION))
        return r

    def downloadUpdate(self, asset_url):
        try:
            from backend import updater
        except ImportError:
            import updater

        def run():
            try:
                self._emit("update:progress", {"pct": 0, "mb": 0, "totalMb": 0})
                updater.download_asset(
                    asset_url,
                    progress_cb=lambda pct, mb, total: self._emit(
                        "update:progress", {"pct": pct, "mb": mb, "totalMb": total}),
                )
                self._update_zip = str(updater.ZIP_PATH)
                self._emit("update:ready", {})
            except Exception as e:
                self._emit("update:error", {"error": str(e) or "network"})

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    def pickUpdateZip(self):
        import webview
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG, allow_multiple=False,
            file_types=("Zip Arşivi (*.zip)",),
        )
        if result and result[0]:
            self._update_zip = result[0]
            return {"ok": True, "path": result[0]}
        return {"ok": False, "cancelled": True}

    def applyUpdate(self):
        try:
            from backend import updater
        except ImportError:
            import updater
        if not getattr(sys, "frozen", False):
            return {"ok": False, "error": "dev_mode"}
        zip_path = getattr(self, "_update_zip", None)
        if not zip_path or not os.path.exists(zip_path):
            return {"ok": False, "error": "no_zip"}
        try:
            src = updater.stage_zip(zip_path)
        except ValueError:
            return {"ok": False, "error": "bad_zip"}
        except Exception as e:
            return {"ok": False, "error": str(e)}
        install_dir = Path(sys.executable).parent
        updater.backup_state(install_dir)
        # yeniden başlatılacak exe: YENİ sürümdeki ad (exe adı değişse de çalışır)
        new_exe = install_dir / (updater.find_exe(src) or Path(sys.executable).name)
        bat = updater.write_apply_bat(
            os.getpid(), src, install_dir, new_exe, zip_path=zip_path)
        updater.launch_bat(bat)

        def shutdown():
            time.sleep(0.7)
            # destroy ayrı thread'de: pywebview ana döngüsüyle kilitlenirse bile
            # os._exit KOŞULSUZ çalışır (kilitlenme yaşandı — bat sonsuz beklemişti;
            # bat tarafında da 30 sn'lik zorla-kapat sibobu var)
            def _destroy():
                try:
                    if self._window:
                        self._window.destroy()
                except Exception:
                    pass
            threading.Thread(target=_destroy, daemon=True).start()
            time.sleep(1.2)
            os._exit(0)

        threading.Thread(target=shutdown, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------- telefondan yönetim
    # Organizatör telefonundan sunum/oylama/tören/sayaç yönetimi. Panel oylama sunucusunun
    # /admin yollarında çalışır (backend/admin_panel.py: token, eşleştirme, oturum, hız sınırı).
    # Eşleştirme: telefon kendi ekranında kod görür, organizatör masaüstünde onaylar
    # (adminApprove — YALNIZ pywebview köprüsü; HTTP'de onay ucu yoktur). Masaüstünde sır yok.
    # İş parçacığı modeli: HTTP isteği kendi iş parçacığında _admin_exec'i çağırır.
    #  - Oylamayı kapat/aç doğrudan çağrılır (finalizeVoting/reopenVoting) — pywebview
    #    köprüsü de bu yöntemleri ayrı iş parçacıklarından çağırır; aynı güvenlik düzeyi.
    #  - Sunum/sahne/tören/sayaç durumu masaüstü arayüzündedir (sıra, sunuldu/ertelendi,
    #    seçili oyun, sahne görünümü): komut "admin:cmd" olayıyla (aynı _emit kanalı,
    #    timer iş parçacıklarının da kullandığı evaluate_js) masaüstüne gider, arayüz
    #    düğmelerin çağırdığı işlevlerin AYNISINI çalıştırır, adminAck ile sonucu döndürür.
    #    Böylece masaüstü telefondaki her değişikliği anında yansıtır.
    #  - Aynı anda tek komut (AdminPanel.begin_command); çift dokunma / iki telefon yarışmaz.
    #  - Dosya yolu, komut, ayar, indirme, güncelleme, sıfırlama alan HİÇBİR eylem yok.
    _ADMIN_FORWARD = frozenset({
        "present.start", "timer.start", "present.finish", "present.close", "present.select",
        "present.skip", "present.undefer", "present.order", "stage.show", "cer.start", "cer.next", "cer.prev",
        "cer.exit", "cer.all", "results.open", "cd.start", "cd.stop"})
    _ADMIN_DIRECT = frozenset({"vote.close", "vote.open"})
    _ADMIN_CONFIRM = frozenset({"present.close", "vote.close", "cd.stop"})
    _ADMIN_VIEWS = ("present", "qr", "countdown", "off")
    _ADMIN_ERR_RE = re.compile(r"^[a-z_]{1,40}$")

    def _admin(self):
        p = getattr(self, "_admin_p", None)
        if p is None:
            try:
                from backend.admin_panel import AdminPanel
            except ImportError:
                from admin_panel import AdminPanel
            p = AdminPanel(DATA_DIR, log_path=str(DATA_DIR / "app.log"), emit=self._emit)
            p.executor = self._admin_exec
            self._admin_p = p
        self._admin_register(p)
        return p

    def _admin_register(self, p):
        """Paneli oylama sunucusu modülüne kaydet (çalışan sunucunun modülü dahil)."""
        mods = []
        try:
            mods.append(self._vs_mod())
        except Exception:
            pass
        if self._voting is not None:
            m = sys.modules.get(type(self._voting).__module__)
            if m is not None and m not in mods:
                mods.append(m)
        for m in mods:
            if hasattr(m, "set_admin_panel") and m.get_admin_panel() is not p:
                m.set_admin_panel(p)

    def adminInfo(self):
        """Masaüstü "Telefondan yönetim" kartı: açık mı, bağlantı (QR; sır değil), bekleyen
        bağlanma istekleri (kod + cihaz özeti), bağlı cihazlar."""
        p = self._admin()
        info = p.info()
        running = self._voting is not None and self._voting.is_running
        vi = self._voting_info if isinstance(self._voting_info, dict) else {}
        url = local = None
        if info.get("token"):
            if vi.get("publicUrl"):
                url = "%s/admin/%s" % (str(vi["publicUrl"]).rstrip("/"), info["token"])
            if running and vi.get("port"):
                local = "http://127.0.0.1:%d/admin/%s" % (int(vi["port"]), info["token"])
        info.pop("token", None)
        return {**info, "running": running, "url": url, "localUrl": local}

    def adminSetEnabled(self, on):
        p = self._admin()
        if on:
            p.enable()
        else:
            p.disable()
        return self.adminInfo()

    def adminRegenerate(self):
        self._admin().regenerate()
        return self.adminInfo()

    def adminApprove(self, reqId):
        """Bekleyen bağlanma isteğini onayla (organizatör kendi telefonundaki kodla eşleşeni)."""
        r = self._admin().approve(reqId)
        return {**self.adminInfo(), "result": r}

    def adminReject(self, reqId):
        r = self._admin().reject(reqId)
        return {**self.adminInfo(), "result": r}

    def adminRejectAll(self):
        r = self._admin().reject_all()
        return {**self.adminInfo(), "result": r}

    def adminKick(self, deviceId):
        """Bağlı bir cihazı çıkar; eski çerezi anında geçersiz olur."""
        r = self._admin().kick(deviceId)
        return {**self.adminInfo(), "result": r}

    def adminReport(self, state):
        """Masaüstü arayüzünün anlık sunum/sahne durumu (telefona gider)."""
        p = getattr(self, "_admin_p", None)
        if p is None or not p.enabled:
            return {"ok": False}
        return p.set_desk_state(state)

    def adminAck(self, cmdId, result):
        p = getattr(self, "_admin_p", None)
        if p is None:
            return {"ok": False}
        return p.ack(cmdId, result)

    def _admin_clean(self, action, args, desk):
        """Eylem + parametre doğrulaması. Temiz argümanlar ya da (None, hata) döner.
        Yalnız tanınan anahtarlar kopyalanır; gelen başka hiçbir alan iletilmez."""
        def gid(v):
            if isinstance(v, str) and 0 < len(v) <= 400 and v in self._games:
                return v
            return None
        def num(v, lo, hi):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                return None
            if isinstance(v, int) and not (lo <= v <= hi):
                return None              # dev tamsayı: float() OverflowError → "internal" + kayıtsız
            v = float(v)
            return v if (v == v and lo <= v <= hi) else None
        if action in self._ADMIN_CONFIRM and args.get("confirm") is not True:
            return None, "confirm"
        out = {}
        if action in ("present.start", "present.select", "present.skip", "present.undefer"):
            g = gid(args.get("gameId"))
            if g is None:
                return None, "unknown_game"
            out["gameId"] = g
            if action == "present.start" and args.get("minutes") is not None:
                m = num(args.get("minutes"), 0.5, 60)
                if m is None:
                    return None, "bad_minutes"
                out["minutes"] = round(m * 2) / 2
        elif action == "present.order":
            order = args.get("order")
            if not isinstance(order, list) or not order or len(order) > 5000:
                return None, "bad_order"
            if any(gid(x) is None for x in order) or len(set(order)) != len(order):
                return None, "bad_order"
            shown = [g.get("id") for g in (desk.get("games") or []) if isinstance(g, dict)]
            if not shown or set(shown) != set(order) or len(shown) != len(order):
                return None, "bad_order"
            out["order"] = list(order)
        elif action == "stage.show":
            v = args.get("view")
            if v not in self._ADMIN_VIEWS:
                return None, "bad_view"
            out["view"] = v
            # QR sahnesinde hangi grubun kodu (jüri/seyirci/ekip…): yalnız ayarlı bir grup anahtarı
            grp = args.get("group")
            if grp is not None:
                groups = ((self._load_config().get("voting") or {}).get("groups") or {})
                if v != "qr" or not isinstance(grp, str) or grp not in groups:
                    return None, "bad_group"
                out["group"] = grp
        elif action == "cer.start":
            d = args.get("depth")
            if isinstance(d, bool) or not isinstance(d, int) or not (1 <= d <= 100):
                return None, "bad_depth"
            out["depth"] = d
        elif action == "cd.start":
            if args.get("hours") is not None:
                h = num(args.get("hours"), 1, 168)
                if h is None:
                    return None, "bad_hours"
                out["hours"] = round(h * 2) / 2
        return out, None

    def _admin_exec(self, action, args, sess, ip):
        """HTTP iş parçacığından: beyaz liste + doğrulama + yürütme + denetim kaydı."""
        p = self._admin()
        if not isinstance(action, str) or (action not in self._ADMIN_FORWARD
                                           and action not in self._ADMIN_DIRECT):
            p.audit("cmd.unknown", sess, ip, "rejected")
            return {"ok": False, "error": "unknown_action", "_status": 400}
        desk, desk_ts, _ = p.desk_state()
        clean, err = self._admin_clean(action, args, desk)
        if err:
            p.audit("cmd." + action, sess, ip, err)
            return {"ok": False, "error": err, "_status": 400}
        cid = p.begin_command()
        if cid is None:
            return {"ok": False, "error": "busy", "_status": 409}
        try:
            res = self._admin_run(p, cid, action, clean, desk, desk_ts)
        except Exception:
            import traceback
            self._log_exc("admin:" + action, traceback.format_exc())
            res = {"ok": False, "error": "internal"}
        finally:
            p.end_command(cid)
        err = res.get("error")
        out = {"ok": bool(res.get("ok"))}
        if not out["ok"]:
            out["error"] = err if isinstance(err, str) and self._ADMIN_ERR_RE.match(err) else "failed"
        p.audit("cmd." + action, sess, ip, "ok" if out["ok"] else out["error"])
        return out

    def _admin_run(self, p, cid, action, args, desk, desk_ts):
        if action in ("vote.close", "vote.open"):
            if self._voting is None or not self._voting.is_running:
                return {"ok": False, "error": "not_running"}
            if action == "vote.close":
                if not (self._voting.get_results().get("games") or []):
                    return {"ok": False, "error": "no_votes"}
                r = self.finalizeVoting()
            else:
                r = self.reopenVoting()
            if r.get("ok"):
                self._voting._admin_res = None   # panel durumu bir sonraki okumada tazelensin
                self._emit("admin:sync", {"closed": action == "vote.close"})
            return r
        # masaüstüne iletilen eylemler: arayüz açık ve yakın zamanda durum bildirmiş olmalı
        if not self._window or not desk_ts or time.time() - desk_ts > 15:
            return {"ok": False, "error": "no_desktop"}
        if action == "present.start" and desk.get("liveId"):
            return {"ok": False, "error": "live"}
        self._emit("admin:cmd", {"id": cid, "action": action, "args": args})
        r = p.wait_ack(cid)
        return r if isinstance(r, dict) else {"ok": False, "error": "timeout"}

    # ------------------------------------------------------------- countdown
    # Sayaç sayfası: tarayıcı sekmesi / OBS Browser Source için lokal HTTP.
    # Sayfa /config.json'u poll ettiğinden launcher'daki değişiklikler canlı yansır.

    def _countdown_state(self):
        cfg = self._load_config()
        jam = cfg.get("jam", {})
        lang = jam.get("language", "tr")
        cd = dict(cfg.get("countdown", {}) or {})
        # startAt saat dilimsiz yerel saattir ("2026-12-11T18:00", datetime-local). Sayfa onu
        # tarayıcının saat diliminde çözüyordu: LAN'daki yayın PC'si / telefon başka saat
        # diliminde ya da saati kaymışsa sayaç saatlerce yanlış gösteriyordu. Mutlak an (bu
        # bilgisayarın saat dilimiyle) + sunucu saati + bu bilgisayarın UTC farkı gönderilir.
        start_ms = None
        try:
            if cd.get("startAt"):
                dt = datetime.datetime.fromisoformat(str(cd["startAt"]).replace("Z", "+00:00"))
                start_ms = int(dt.timestamp() * 1000)
        except (ValueError, OverflowError, OSError):
            start_ms = None
        now = time.time()
        cd["startMs"] = start_ms
        cd["serverNow"] = int(now * 1000)
        off = datetime.datetime.fromtimestamp(start_ms / 1000 if start_ms else now).astimezone().utcoffset()
        cd["tzOffsetMin"] = int(off.total_seconds() // 60) if off is not None else 0
        return {
            "countdown": cd,
            # theme: jam teması ("Tema: …" satırı; boşsa satır yok)
            # ad / slogan Kurulum'dan gizlenebilir (showName / showTagline)
            "jam": {"name": "" if jam.get("showName") is False else jam.get("name"), "logo": jam.get("logo"),
                    "language": lang,
                    "theme": "" if jam.get("showTagline") is False else jam_theme_text(jam)},
            # mode: arayüzün GERÇEK açık/koyu modu (sayfa artık zeminden tahmin etmez)
            "theme": {"colors": cfg.get("theme", {}).get("colors", {}),
                      "mode": resolve_ui_mode(cfg.get("theme"))},
            # launcher'daki arka plan efekti tarayıcı/OBS sayfasına da yansısın
            "effect": cfg.get("effect", {}),
            # tek kaynak i18n.json'dan çözülmüş sayaç metinleri (pre/main/done/empty)
            "cdtext": i18n_section("countdown", lang),
        }

    def startCountdownServer(self):
        try:
            from backend.countdown_page import start_countdown_server
        except ImportError:
            from countdown_page import start_countdown_server
        try:
            from backend.voting_server import get_lan_ip
        except ImportError:
            from voting_server import get_lan_ip
        lan = bool((self._load_config().get("countdown", {}) or {}).get("lan", False))
        # erişim modu değiştiyse (yerel <-> LAN) sunucuyu yeni adrese yeniden aç
        if getattr(self, "_cd_httpd", None) and getattr(self, "_cd_lan", None) != lan:
            self.stopCountdownServer()
        if not getattr(self, "_cd_httpd", None):
            try:
                self._cd_httpd, self._cd_port = start_countdown_server(
                    self._countdown_state, lan=lan, on_action=self._cd_win_action)
                self._cd_lan = lan
            except Exception as e:
                return {"ok": False, "error": str(e)}
        ip = "127.0.0.1"
        if lan:
            try:
                ip = get_lan_ip()
            except Exception:
                pass
        url = f"http://{ip}:{self._cd_port}/"
        return {"ok": True, "url": url, "transparentUrl": url + "?transparent=1", "lan": lan}

    # ------------------------------------------------------------- ayrı sayaç penceresi
    def openCountdownWindow(self):
        """Sayaç sahnesini AYRI pencerede aç: organizatör ikinci ekrana sürükler, F11 (ya da fareyle
        çıkan düğme) pencereyi bulunduğu ekranda tam ekran yapar. Pencere yerel sayaç sayfasını
        gösterir; ayarlar oradan canlı yansır. Zaten açıksa öne getirilir."""
        import secrets
        import webview
        r = self.startCountdownServer()
        if not r.get("ok"):
            return r
        w = getattr(self, "_cd_window", None)
        if w is not None:
            try:
                w.restore()
                w.show()
                return {"ok": True, "reused": True}
            except Exception:
                self._cd_window = None
        self._cd_win_token = secrets.token_urlsafe(16)
        self._cd_win_fs = False
        try:
            w = webview.create_window(
                title="JamDeck — Sayaç",
                url=f"http://127.0.0.1:{self._cd_port}/?win={self._cd_win_token}",
                width=1280, height=720, min_size=(480, 270),
                resizable=True, text_select=False, background_color="#0c0d11")
        except Exception as e:
            return {"ok": False, "error": str(e)}
        self._cd_window = w
        try:
            w.events.closed += self._cd_win_closed
        except Exception:
            pass
        return {"ok": True}

    def _cd_win_closed(self, *a):
        self._cd_window = None
        self._cd_win_fs = False
        self._cd_win_token = None

    def _close_countdown_window(self, *a):
        """Ana pencere kapanırken sayaç penceresi de kapansın (uygulama arkada asılı kalmasın)."""
        w = getattr(self, "_cd_window", None)
        self._cd_win_closed()
        if w is not None:
            try:
                w.destroy()
            except Exception:
                pass

    def _cd_win_action(self, name, token):
        """Sayaç sayfasından gelen pencere eylemi. Anahtar yalnız bizim açtığımız pencerede var."""
        import hmac
        tok = getattr(self, "_cd_win_token", None)
        w = getattr(self, "_cd_window", None)
        if not tok or w is None or not hmac.compare_digest(str(token), tok):
            return False
        if name == "fullscreen" or (name == "exitfullscreen" and getattr(self, "_cd_win_fs", False)):
            w.toggle_fullscreen()
            self._cd_win_fs = not getattr(self, "_cd_win_fs", False)
            return True
        return name == "exitfullscreen"

    def stopCountdownServer(self):
        httpd = getattr(self, "_cd_httpd", None)
        if httpd:
            try:
                httpd.shutdown()
                httpd.server_close()   # portu hemen serbest bırak
            except Exception:
                pass
            self._cd_httpd = None
        return {"ok": True}

    def openCountdownPage(self):
        if not getattr(self, "_cd_httpd", None):
            r = self.startCountdownServer()
            if not r.get("ok"):
                return r
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{self._cd_port}/")
        return {"ok": True}

    def _kill_overlay(self):
        if getattr(self, "_active_overlay", None) and self._active_overlay.poll() is None:
            try:
                self._active_overlay.terminate()
            except Exception:
                pass

    def _kill_pid(self, pid):
        try:
            import psutil
            parent = psutil.Process(pid)
            procs = parent.children(recursive=True) + [parent]
            for p in procs:
                try:
                    p.kill()
                except psutil.NoSuchProcess:
                    pass
            # gerçekten çıkmalarını kısa bekle: dosya kilitleri (tarayıcı profili) bırakılsın
            psutil.wait_procs(procs, timeout=2)
        except Exception:
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], creationflags=subprocess.CREATE_NO_WINDOW)
            except:
                pass

    def _wait_for_window(self, proc, timeout=60, stop_ev=None):
        """Oyunun ANA penceresi görünene dek bekle → self._game_hwnd, öne alınır. Dönüş: bulundu mu.

        Hız: 100 ms aralıkla yoklar (eski: 500 ms + bulduktan sonra sabit 1 sn bekleme → ortalama
        ~1.25 sn boşa). Seçim: oyun ağacının (launcher → asıl exe) görünür, sahipsiz, araç olmayan en
        büyük üst düzey penceresi; konsol/açılış görseli sayılmaz. Hata/mesaj kutusu (#32770) yalnız
        3 sn boyunca tek pencere kalırsa kabul edilir (asıl pencere sonra gelebilir)."""
        if stop_ev is None:
            stop_ev = self._timer_stop
        if sys.platform != "win32":
            return not stop_ev.wait(3)

        start = time.monotonic()
        dialog_since = None
        while time.monotonic() - start < timeout:
            if proc.poll() is not None or stop_ev.is_set():
                return False
            pids = self._proc_pids(proc)
            if pids is None:
                return False
            hwnd = None
            try:
                hwnd = FS.find_main_window(pids)
                if not hwnd:
                    dlg = FS.find_main_window(pids, allow_dialog=True)
                    if dlg:
                        dialog_since = dialog_since or time.monotonic()
                        if time.monotonic() - dialog_since >= 3:
                            hwnd = dlg
                    else:
                        dialog_since = None
            except Exception:
                hwnd = None
            if hwnd:
                self._game_hwnd = hwnd
                _bring_to_front(hwnd)
                return True
            stop_ev.wait(0.1)
        return False
