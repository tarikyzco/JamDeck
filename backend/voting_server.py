import os
import re
import json
import math
import glob
import gzip
import hmac
import html
import time
import base64
import hashlib
import shutil
import socket
import secrets
import threading
import unicodedata
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
try:
    from backend.voter_page import VOTER_PAGE, CODES_PAGE, INVALID_PAGE, HUB_PAGE
except ImportError:
    from voter_page import VOTER_PAGE, CODES_PAGE, INVALID_PAGE, HUB_PAGE

MODULE_DIR = os.path.dirname(os.path.abspath(__file__))   # paket içi (salt-okunur) kaynaklar

# Telefondan yönetim paneli (backend/admin_panel.AdminPanel). Uygulama (api) kaydeder;
# None ya da panel kapalıyken /admin/* her durumda düz 404 döner (varlığını sızdırmaz).
_ADMIN_PANEL = None


def set_admin_panel(panel):
    global _ADMIN_PANEL
    _ADMIN_PANEL = panel


def get_admin_panel():
    return _ADMIN_PANEL


def data_dir():
    """Yazılabilir veri yolu (%LOCALAPPDATA%\\JamDeck\\data) — frozen build'de
    _internal'a YAZILMAZ (eski MODULE_DIR yolu .exe'de yazma hatası → hang verirdi)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "JamDeck", "data")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return d


DATA_DIR = data_dir()
VOTES_FILE = os.path.join(DATA_DIR, "votes.json")
ACCESS_FILE = os.path.join(DATA_DIR, "access.json")
# Admin ek puanları (oylardan AYRI; "Oylamayı Sıfırla" silmez):
# {game_id: {"points": >=0 (100 üzerinden), "note": str, "name": str}}
BONUS_FILE = os.path.join(DATA_DIR, "bonus.json")
# Oylama durumu: {"closed": bool} — "Oylamayı kapat ve sonuçlandır" kalıcıdır (uygulama /
# sunucu yeniden başlasa da kapalı kalır); "Oylamayı yeniden aç" ya da oyları sıfırlamak açar.
VOTING_STATE_FILE = os.path.join(DATA_DIR, "voting_state.json")
# Telefon bağlantıları (QR): {"voter": {grup: token}, "board": {grup: token}} — etkinlik boyunca SABİT.
# Uygulama/sunucu yeniden başlayınca aynı token'lar kullanılır (telefonlar QR'ı yeniden okutmaz);
# yalnız "Oylamayı sıfırla" yenilerini üretir. /api/results token'ı ve telefondan yönetim eşleştirmesi
# BURAYA girmez (her çalıştırmada yeni kalır).
LINKS_FILE = os.path.join(DATA_DIR, "links.json")
_LINK_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{22,128}$")   # token_urlsafe(16) = 22 karakter
_LINKS_LOCK = threading.Lock()


_LOGO_RE = re.compile(r"^data:(image/(?:png|jpeg|webp|gif|svg\+xml))((?:;[\w-]+=[\w-]+)*)(;base64)?,(.*)$",
                      re.S | re.I)
LOGO_MAX_BYTES = 6 * 1024 * 1024


def parse_logo(data_url):
    """data:image/…;base64,… → (mime, bayt, özet). Tanınmayan tür / bozuk / aşırı büyük → None."""
    if not isinstance(data_url, str) or not data_url or len(data_url) > LOGO_MAX_BYTES * 2:
        return None
    m = _LOGO_RE.match(data_url.strip())
    if not m:
        return None
    try:
        raw = (base64.b64decode(m.group(4), validate=True) if m.group(3)
               else urllib.parse.unquote_to_bytes(m.group(4)))
    except (ValueError, TypeError):
        return None
    if not raw or len(raw) > LOGO_MAX_BYTES:
        return None
    return m.group(1).lower(), raw, hashlib.sha256(raw).hexdigest()[:12]


def load_link_tokens():
    """Kalıcı bağlantı token'ları; dosya yok/bozuk/biçimsiz değer → yok sayılır (yenisi üretilir).
    Bozuk dosya kanıt için kenara alınır (access.json ile aynı)."""
    out = {"voter": {}, "board": {}, "hub": ""}
    try:
        with open(LINKS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return out
    except (ValueError, UnicodeDecodeError):
        try:
            os.replace(LINKS_FILE, "%s.corrupt-%d" % (LINKS_FILE, int(time.time())))
        except OSError:
            pass
        return out
    except OSError:
        return out
    if not isinstance(data, dict):
        return out
    seen = set()
    for kind in ("voter", "board"):
        part = data.get(kind)
        if not isinstance(part, dict):
            continue
        for g, tok in part.items():
            if isinstance(g, str) and isinstance(tok, str) and _LINK_TOKEN_RE.match(tok) and tok not in seen:
                out[kind][g] = tok
                seen.add(tok)
    hub = data.get("hub")                      # tek QR'ın (rol menüsü) token'ı
    if isinstance(hub, str) and _LINK_TOKEN_RE.match(hub) and hub not in seen:
        out["hub"] = hub
    return out


def save_link_tokens(links):
    """Atomik (+fsync): yarım yazılmış dosya dağıtılmış QR'ları sessizce geçersiz kılmasın."""
    tmp = "%s.%d.tmp" % (LINKS_FILE, threading.get_ident())
    with _LINKS_LOCK:
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"voter": dict(links.get("voter") or {}), "board": dict(links.get("board") or {}),
                           "hub": str(links.get("hub") or "")},
                          f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, LINKS_FILE)
            return True
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False


def reset_link_tokens():
    """Sunucu kapalıyken "Oylamayı sıfırla": kayıtlı bağlantıları sil → sonraki başlatmada yenileri."""
    with _LINKS_LOCK:
        try:
            os.remove(LINKS_FILE)
        except FileNotFoundError:
            pass
        except OSError:
            return False
    return True


def competition_ranks(keys):
    """Azalan sıradaki puan anahtarları → standart yarışma sıralaması (1, 2, 2, 4).
    Anahtarlar zaten GÖSTERİLEN yuvarlanmış değer olmalı (eşitlik ona göre)."""
    ranks = []
    for i, k in enumerate(keys):
        ranks.append(ranks[-1] if i and k == keys[i - 1] else i + 1)
    return ranks


def rank_key(weighted, scale):
    """Sıralamada "eşit" ölçütü: Excel'de gösterilen sonuç puanı (/100, 5 basamak). Ekranda aynı
    görünen iki oyun asla farklı sıra almaz."""
    try:
        return round(float(weighted or 0) * 100.0 / float(scale or 10), 5)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0


def load_voting_closed():
    try:
        with open(VOTING_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return bool(isinstance(data, dict) and data.get("closed"))
    except (OSError, ValueError):
        return False


def save_voting_closed(closed):
    tmp = f"{VOTING_STATE_FILE}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"closed": bool(closed)}, f)
    os.replace(tmp, VOTING_STATE_FILE)


# bonus.json oku-değiştir-yaz kilidi: pywebview köprü çağrıları ayrı thread'lerde
# gelir; get_results her poll'da bu dosyayı okur. Kilitsizken Windows'ta okuma
# boş dönebiliyor / os.replace PermissionError veriyordu (ek puan sessizce kaybolur).
_BONUS_LOCK = threading.RLock()


def load_bonus():
    with _BONUS_LOCK:
        try:
            with open(BONUS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
    out = {}
    for gid, b in (data or {}).items() if isinstance(data, dict) else []:
        if not isinstance(b, dict):      # elle bozulmuş girdi sonuçları çökertmesin
            continue
        try:
            pts = max(0.0, float(b.get("points", 0) or 0))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(pts) or pts > 100000:
            continue
        note = str(b.get("note", "") or "")
        if pts > 0 or note:
            out[str(gid)] = {"points": pts, "note": note, "name": str(b.get("name", "") or "")}
    return out


def save_bonus(data):
    tmp = f"{BONUS_FILE}.{threading.get_ident()}.tmp"
    with _BONUS_LOCK:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, BONUS_FILE)


def set_bonus(game_id, points, note="", name=""):
    """Bir oyunun ek puanını yaz (eksi yok; 0 ve boş not = kaldır)."""
    gid = str(game_id or "").strip()
    if not gid:
        return {"ok": False, "error": "no_game"}
    try:
        pts = float(points or 0)
    except (TypeError, ValueError):
        return {"ok": False, "error": "bad_points"}
    if pts < 0 or pts != pts or pts > 100000:
        return {"ok": False, "error": "bad_points"}
    note = str(note or "").strip()[:300]
    with _BONUS_LOCK:
        data = load_bonus()
        if pts == 0 and not note:
            data.pop(gid, None)
        else:
            data[gid] = {"points": round(pts, 2), "note": note, "name": str(name or "")[:200]}
        save_bonus(data)
    return {"ok": True, "bonus": data.get(gid)}


def reset_bonus():
    with _BONUS_LOCK:
        save_bonus({})
    return {"ok": True}

# eski sürüm dosyalarını (backend yanı) yeni veri dizinine bir kez taşı
for _old, _new in ((os.path.join(MODULE_DIR, "votes.json"), VOTES_FILE),
                   (os.path.join(MODULE_DIR, "access.json"), ACCESS_FILE)):
    try:
        if os.path.exists(_old) and not os.path.exists(_new) \
                and os.path.abspath(_old) != os.path.abspath(_new):
            shutil.copy2(_old, _new)
    except OSError:
        pass

import sys as _sys
_I18N_CACHE = None


def _load_i18n():
    """Tek kaynak frontend/i18n.js (lang -> {app, voter, countdown}); JSON gövdesi ayıklanır."""
    global _I18N_CACHE
    if _I18N_CACHE is None:
        base = getattr(_sys, "_MEIPASS", os.path.dirname(MODULE_DIR))
        try:
            with open(os.path.join(base, "frontend", "i18n.js"), encoding="utf-8") as f:
                txt = f.read()
            _I18N_CACHE = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
        except Exception:
            _I18N_CACHE = {}
    return _I18N_CACHE


_LANG_NAMES = {"tr": "Türkçe", "en": "English", "fr": "Français", "de": "Deutsch",
               "es": "Español", "pt": "Português", "ja": "日本語"}


def voter_i18n_block(lang):
    """Voter/Codes sayfasına gömülecek JS: Türkçe (varsayılan) ve İngilizce +
    varsayılan kategori/grup etiketleri. Seçim cihazda (localStorage) hatırlanır."""
    data = _load_i18n()
    langs = [l for l in _LANG_NAMES if l in data] or ["tr"]
    if lang not in langs:
        lang = "tr" if "tr" in langs else langs[0]
    # anahtar bazında İngilizce yedek: sayfada yedek yok (eksik anahtar "undefined" yazar)
    en_v = (data.get("en") or {}).get("voter", {})
    voter = {l: {**en_v, **((data[l] or {}).get("voter", {}))} for l in langs}
    vd = {l: (data[l] or {}).get("vote_defaults", {"cat": {}, "grp": {}}) for l in langs}
    meta = [{"code": l, "name": _LANG_NAMES.get(l, l)} for l in langs]

    def js(o):
        return json.dumps(o, ensure_ascii=False).replace("</", "<\\/")

    return ("const LANG_DEFAULT=%s; const I18N=%s; const VD=%s; const LANGS=%s; "
            "let LANG=(function(){try{var s=localStorage.getItem('jamdeck_voter_lang');"
            "return (s&&I18N[s])?s:LANG_DEFAULT;}catch(e){return LANG_DEFAULT;}})(); "
            "let S=I18N[LANG]||I18N[LANG_DEFAULT]; "
            "const VD_SETS=(function(){var c={},g={};for(var l in VD){var v=VD[l]||{},"
            "cc=v.cat||{},gg=v.grp||{};for(var i in cc){(c[i]=c[i]||[]).push(cc[i]);}"
            "for(var i in gg){(g[i]=g[i]||[]).push(gg[i]);}}return{cat:c,grp:g};})(); "
            "function localCatLabel(id,lbl){var s=VD_SETS.cat[id];if(s&&s.indexOf(lbl)>=0){"
            "var cur=(VD[LANG]||{}).cat||{};return cur[id]||lbl;}return lbl;} "
            "function localGrpLabel(id,lbl){var s=VD_SETS.grp[id];if(s&&s.indexOf(lbl)>=0){"
            "var cur=(VD[LANG]||{}).grp||{};return cur[id]||lbl;}return lbl;}"
            % (js(lang), js(voter), js(vd), js(meta)))

# Human-friendly code alphabet — no easily-confused chars (no O/0/I/1/L).
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LEN = 4


def _is_private_lan(ip):
    """True for typical home/office Wi-Fi ranges (NOT Tailscale 100.x / VPN)."""
    if ip.startswith("192.168.") or ip.startswith("10."):
        return True
    if ip.startswith("172."):
        try:
            return 16 <= int(ip.split(".")[1]) <= 31
        except (IndexError, ValueError):
            return False
    return False


def get_all_ipv4():
    """All non-loopback IPv4 addresses of this machine (Wi-Fi, Ethernet, Tailscale...)."""
    ips = []
    # 1) source IP of the default route (most likely the active interface)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    # 2) everything bound to the hostname
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return [ip for ip in ips if not ip.startswith("127.")]


def get_lan_ip() -> str:
    """Best single LAN IP: prefer real private Wi-Fi/LAN over Tailscale/VPN."""
    ips = get_all_ipv4()
    lan = [ip for ip in ips if _is_private_lan(ip)]
    if lan:
        return lan[0]
    return ips[0] if ips else "127.0.0.1"

_TR_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def norm_name(s):
    """İsim karşılaştırma anahtarı: büyük/küçük harf, Türkçe harf (ş/s, ı/i…),
    noktalama ve fazla boşluk farkı yok sayılır. "  AHMET  Yılmaz" == "ahmet yilmaz"."""
    s = str(s or "").replace("İ", "i").replace("I", "ı").lower().translate(_TR_FOLD)
    s = unicodedata.normalize("NFKD", s)
    # görünmez biçim karakterleri (yumuşak tire, sıfır genişlikli boşluk, BOM) atılır:
    # Word/Excel'den yapıştırılan listede isim "aynı görünüp" eşleşmiyordu
    s = "".join(c for c in s if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return " ".join(re.sub(r"[^\w\s]", " ", s).split())


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    # Windows'ta SO_REUSEADDR, ZATEN DİNLENEN porta ikinci bind'e izin verir: başka bir
    # program / ikinci JamDeck 8770'i tutarken "başladı" denir ama port paylaşılır ve
    # telefon istekleri rastgele diğer sürece gider. Windows'ta münhasır bağlan
    # (SO_EXCLUSIVEADDRUSE) → bind hata verir, start() sıradaki porta geçer.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()
    # Bağlantı kuyruğu (listen backlog). socketserver varsayılanı 5'tir: QR'ı aynı
    # anda okutan / oy gönderen kalabalıkta 6. eşzamanlı bağlantı REDDEDİLİR
    # (ECONNREFUSED → funnel arkasında 502). Yük testi: varsayılanla 100 eşzamanlı
    # istekte %55 ret; 1024 ile 0 ret.
    request_queue_size = 1024


# İstek gövdesi üst sınırı (oy/erişim JSON'u ~200 bayt; 16 KB bol pay). Daha büyüğü
# reddedilir → kötü niyetli dev gövdeyle bellek şişirme engellenir.
MAX_BODY = 16 * 1024
MAX_ID_LEN = 128   # voterId / game_id / kod / PIN için makul üst sınır
TOKEN_BYTES = 16   # seçmen / pano / sonuç token'ları: 128 bit
# voterId biçimi: telefon sayfası "v_" + onaltılık üretir. Serbest metin (=FORMÜL, <etiket>)
# Excel dışa aktarımına ve masaüstü listelerine taşınıyordu → kaynağında reddedilir.
VOTER_ID_RE = re.compile(r"[A-Za-z0-9_.:\-]{1,%d}" % MAX_ID_LEN)

# Erişim kapısı (PIN / kod / isim) kaba kuvveti: istek sınırı voterId başına olduğundan her
# denemede yeni voterId üreten bir betik 4 haneli PIN'i ~2 sn'de buluyordu. Başarısız
# denemeler GERÇEK istemci IP'si başına sayılır; eşik aşılınca pencere dolana dek o IP'den
# gelen erişim denemeleri (doğru olanlar dahil — yoksa saldırgan bedavaya dener) 429 alır.
# Eşik cömert: aynı NAT'taki (etkinlik Wi-Fi'si) dalgın yazımlar kolay doldurmaz.
ACCESS_FAIL_MAX = 20
ACCESS_FAIL_WINDOW = 60.0
_ACCESS_FAIL_ERRORS = ("bad_pin", "bad_code", "bad_name")

_CSP_SCRIPT_RE = re.compile(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", re.S | re.I)
_CSP_STYLE_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)


def page_csp(page, frame_ancestors="'none'", style_attrs=False):
    """Sunucunun verdiği HTML için sıkı CSP: yalnız BU sayfadaki satır içi <script>/<style>
    blokları (sha256 özetiyle) çalışır; enjekte edilen betik/olay özniteliği çalışmaz. Özet
    (nonce değil) → sayfa önbelleği bozulmaz. 'unsafe-inline' yalnız CSP1 tarayıcılar için
    yedektir (özet varken CSP2+ onu yok sayar). style_attrs=True: style="…" özniteliği
    üreten sayfa (sayaç) için stillerde özet kullanılmaz."""
    if isinstance(page, bytes):
        page = page.decode("utf-8")

    def src(rx):
        h = " ".join("'sha256-%s'" % base64.b64encode(
            hashlib.sha256(m.encode("utf-8")).digest()).decode() for m in rx.findall(page))
        return ("'unsafe-inline' " + h) if h else "'none'"   # blok yoksa hiçbir satır içi kod
    parts = ["default-src 'none'",
             "script-src " + src(_CSP_SCRIPT_RE),
             "style-src " + ("'unsafe-inline'" if style_attrs else src(_CSP_STYLE_RE)),
             "img-src 'self' data:", "font-src 'self'", "connect-src 'self'",
             "base-uri 'none'", "form-action 'none'"]
    if frame_ancestors:
        parts.append("frame-ancestors " + frame_ancestors)
    return "; ".join(parts)


# ---------------------------------------------------------------- voter theme
# Voter page shares the desktop app's CSS variable palette; the organizer's
# theme is injected into the /*__THEME__*/ slot inside :root (overrides the
# Frostbite defaults baked into the template).

_THEME_VAR_MAP = {
    "bg": "--bg", "bg2": "--bg-2", "surface": "--surface", "surface2": "--surface-2",
    "border": "--border", "accent": "--accent", "accent2": "--accent-2",
    "accentInk": "--accent-ink", "text": "--text", "textMuted": "--text-muted",
    "success": "--success", "warning": "--warning", "error": "--error",
}
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}$")


def _hex_is_light(hex_color):
    c = hex_color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except ValueError:
        return False
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 > 0.5


def theme_light_css(brand):
    """Açık modda AÇIK accent (Studio beyazı, Mono…) zeminle aynı renge düşüyordu:
    Gönder düğmesi ve seçili puan görünmüyordu (kontrast ~1.03). Accent açıksa açık
    modda koyulaştırılır, üstündeki yazı beyaz olur."""
    a = ((brand or {}).get("colors") or {}).get("accent")
    if isinstance(a, str) and _HEX_RE.match(a.strip()) and _hex_is_light(a.strip()):
        return "--accent:color-mix(in srgb, %s 35%%, #0b1020);--accent-ink:#ffffff;" % a.strip()
    return ""


def theme_css(brand):
    """CSS variable overrides for the voter page from {colors, radius, glow}."""
    brand = brand or {}
    colors = brand.get("colors") or {}
    lines = []
    for key, var in _THEME_VAR_MAP.items():
        v = colors.get(key)
        if isinstance(v, str) and _HEX_RE.match(v.strip()):
            lines.append(f"{var}:{v.strip()};")
    # accent üstü metin rengi verilmemişse accent parlaklığından türet
    if "accentInk" not in colors and isinstance(colors.get("accent"), str) \
            and _HEX_RE.match(colors["accent"].strip()):
        ink = "#10131c" if _hex_is_light(colors["accent"]) else "#ffffff"
        lines.append(f"--accent-ink:{ink};")
    radius = brand.get("radius")
    if isinstance(radius, (int, float)):
        r = max(0, min(40, int(radius)))
        lines.append(f"--radius:{r}px;--radius-sm:{max(2, round(r * 0.55))}px;")
    glow = brand.get("glow")
    if isinstance(glow, (int, float)):
        lines.append(f"--glow-a:{max(0, min(60, round(float(glow) * 30)))}%;")
    return "".join(lines)

class VotingServer:
    def __init__(self):
        self.current_game = None
        self.launched_order = []   # game ids in launch order
        self.launched_games = {}   # id -> name (votes stay open for all of these)
        self.excluded = set()      # liste dışı bırakılan oyunlar: oy listesinde ve sonuçlarda yok (oylar SİLİNMEZ)
        self.config = {}
        self.votes = []
        self._vote_index = {}      # (group,game_id,voter) -> votes listesi indeksi (O(1) upsert)
        self._dirty = False        # kaydedilmemiş oy var mı (biriktirilmiş yazma)
        self._flush_thread = None
        self._state_ver = 0        # /api/current ETag'i: yalnız oyun/config değişince artar (oylar artırmaz)
        self._seen = {}            # voter_id -> son görülme ts (dinamik poll için aktif kişi sayısı)
        self.tokens = {}
        self.admin_token = ""
        self.httpd = None
        self._thread = None
        self.running = False
        self._lock = threading.Lock()
        self._save_lock = threading.Lock()   # disk yazımlarını sıralar (ana kilidin DIŞINDA)
        self._page_cache = {}                # (tür, token, poll_ms) -> (ham, gzip) HTML
        # canlı yük göstergesi: saniye -> [istek, hata] (son 60 sn tutulur)
        self._traffic = {}
        self._traffic_lock = threading.Lock()
        self._votes_total = 0                # bu oturumda kabul edilen oy POST'u
        # access control (Faz 2): per-group one-time codes + authorized voters
        # codes: grp->[{code,voter,ts}]; authorized: grp->[voterId];
        # names: grp->{isimAnahtarı: [voterId,...]} (isim listesiyle giriş)
        self.access = {"codes": {}, "authorized": {}, "names": {}}
        self._rate = {}  # ip -> [timestamps] for per-IP rate limiting
        self._acc_fail = {}  # gerçek IP -> [başarısız erişim denemesi ts] (PIN/kod/isim kaba kuvveti)
        self.brand = {}  # {jamName, colors, radius, glow} — voter sayfası teması
        self.closed = False      # sonuçlandırıldı → yeni oy kabul edilmez (kalıcı: VOTING_STATE_FILE)
        self.numbers = {}        # oyun id -> Sunum programındaki sıra no (telefonda aynı numara)
        self.teams = {}          # oyun id -> takım/geliştirici adı (telefon koçanı)
        self.upcoming = None     # ara kart: {"id","name"} iki sunum arasında sıradaki oyun

    def start(self, port=8770, config=None, brand=None):
        if config is None:
            config = {
                "scale": 10,
                "categories": [
                    {"id": "overall", "label": "Genel", "weight": 30, "enabled": True},
                    {"id": "fun", "label": "Eğlence", "weight": 25, "enabled": True},
                    {"id": "theme", "label": "Tema Uyumu", "weight": 15, "enabled": True},
                    {"id": "originality", "label": "Özgünlük", "weight": 12, "enabled": True},
                    {"id": "art", "label": "Görsel/Sanat", "weight": 10, "enabled": True},
                    {"id": "audio", "label": "Ses/Müzik", "weight": 8, "enabled": True},
                ],
                "groups": {
                    "jury": {"enabled": True, "weight": 60, "label": "Jüri"},
                    "audience": {"enabled": True, "weight": 25, "label": "Seyirci"},
                    "team": {"enabled": True, "weight": 15, "label": "Ekip"}
                }
            }
        self.config = config
        self.brand = brand or {}
        self._page_cache = {}
        self.current_game = None
        self.launched_order = []
        self.launched_games = {}
        self.tokens = {}
        self.board_tokens = {}
        # /api/results token'ı (128 bit) her başlatmada yeni — QR'a girmez, kalıcı değil.
        self.admin_token = secrets.token_urlsafe(TOKEN_BYTES)

        # Seçmen + kod panosu token'ları (128 bit) etkinlik boyunca SABİT: links.json'dan okunur,
        # eksik grup için üretilip kaydedilir. Kod panosu AYRI token'la açılır: eskiden /k/<seçmen
        # token'ı> ve /api/codes?t=<seçmen token'ı> → seçmen bağlantısını bilen herkes tüm erişim
        # kodlarını görüp alabiliyordu (kod kapısı etkisizdi). Pano token'ı seçmen sayfasına/
        # yanıtlarına hiç girmez; yalnız masaüstü gösterir.
        links = load_link_tokens()
        used = set(links["voter"].values()) | set(links["board"].values())
        changed = False
        # Tek QR: herkes aynı kodu okutur, açılan menüden grubunu seçer (/j/<hub token'ı>).
        self.hub_token = links.get("hub") or ""
        if self.hub_token:
            used.add(self.hub_token)
        else:
            self.hub_token = links["hub"] = self._new_token(used)
            changed = True
        for group_name in config.get("groups", {}):
            for kind, table in (("voter", self.tokens), ("board", self.board_tokens)):
                tok = links[kind].get(group_name)
                if not tok:
                    tok = self._new_token(used)
                    links[kind][group_name] = tok
                    changed = True
                table[tok] = group_name
        if changed:
            save_link_tokens(links)

        self._load_votes()
        # Uygulama kapanıp açıldı / oylama yeniden başlatıldı: telefonların oy listesi (sunulan oyunlar)
        # yalnız bellekteydi → yeniden başlatınca boşalıyor, telefonlar önceki oyunlara oy veremiyordu
        # (unknown_game). Oy almış her oyun sunulmuştur: listeyi kayıtlı oylardan geri kur (ilk oy sırasıyla).
        for v in sorted(self.votes, key=lambda v: v.get("ts") or 0):
            gid = v.get("game_id")
            if isinstance(gid, str) and gid and gid not in self.launched_games:
                self.launched_order.append(gid)
                self.launched_games[gid] = str(v.get("game_name") or gid)
        self._load_access()
        self._sync_codes()
        self.closed = load_voting_closed()

        # 127.0.0.1'e bind: online oylama Tailscale Funnel ile localhost'tan servis edilir.
        # 0.0.0.0 (tüm arayüzler) Windows güvenlik duvarı pop-up'ını tetikler; bu pop-up
        # PyWebView penceresinin ARKASINDA kalıp socket bind'i bloklayarak "Başlat"ı asardı.
        for attempt in range(10):
            try:
                self.httpd = ThreadingHTTPServer(("127.0.0.1", port), self._create_handler())
                break
            except OSError:
                port += 1
        else:
            return {"ok": False, "error": "No available port found"}

        self.running = True
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()
        self._flush_thread = threading.Thread(target=self._flush_loop, daemon=True)
        self._flush_thread.start()

        lan_ip = get_lan_ip()
        self.port = port
        self._lan_ip = lan_ip

        # all candidate IPs + the raw group->token map so the UI can rebuild
        # links against a different IP (Tailscale/VPN/multi-adapter setups)
        all_ips = get_all_ipv4() or [lan_ip]
        if lan_ip in all_ips:
            all_ips = [lan_ip] + [ip for ip in all_ips if ip != lan_ip]

        return {
            "ok": True,
            "ip": lan_ip,
            "ips": all_ips,
            "port": port,
            **self.link_info(),
            "admin_token": self.admin_token
        }

    @staticmethod
    def _new_token(used):
        while True:
            tok = secrets.token_urlsafe(TOKEN_BYTES)
            if tok not in used:
                used.add(tok)
                return tok

    def link_info(self):
        """Masaüstüne giden bağlantı alanları (start yanıtı ve sıfırlama sonrası aynı biçim)."""
        with self._lock:
            ip, port = getattr(self, "_lan_ip", "127.0.0.1"), getattr(self, "port", 0)
            return {
                "urls": {g: f"http://{ip}:{port}/v/{tok}" for tok, g in self.tokens.items()},
                "group_tokens": {g: tok for tok, g in self.tokens.items()},
                "board_tokens": {g: tok for tok, g in self.board_tokens.items()},   # kod panosu: /k/<pano token'ı>
                "hub_token": getattr(self, "hub_token", ""),                       # tek QR: /j/<hub token'ı>
            }

    def _rotate_links_locked(self):
        """Yeni etkinlik ("Oylamayı sıfırla"): tüm seçmen + pano bağlantıları yenilenir, eskileri anında 404.
        self._lock altında çağrılır."""
        tokens = getattr(self, "tokens", None) or {}
        boards = getattr(self, "board_tokens", None) or {}     # hiç başlatılmamış sunucu
        groups = list(dict.fromkeys(list(tokens.values()) + list(boards.values())
                                    + list((getattr(self, "config", None) or {}).get("groups", {}))))
        used = set(tokens) | set(boards)
        if getattr(self, "hub_token", ""):
            used.add(self.hub_token)
        links = {"voter": {}, "board": {}, "hub": ""}
        self.tokens, self.board_tokens = {}, {}
        self.hub_token = links["hub"] = self._new_token(used)
        for g in groups:
            for kind, table in (("voter", self.tokens), ("board", self.board_tokens)):
                tok = self._new_token(used)
                links[kind][g] = tok
                table[tok] = g
        self._page_cache = {}
        save_link_tokens(links)

    def stop(self):
        if self.httpd and self.running:
            self.running = False
            # bekleyen oyları kaybetmeden son kez diske yaz
            self._flush_dirty()
            self.httpd.shutdown()
            try:
                self.httpd.server_close()   # portu hemen serbest bırak (yeniden Başlat için)
            except OSError:
                pass
            if self._thread:
                self._thread.join()
            self.httpd = None
        return {"ok": True}

    # ----------------------------------------------------------- canlı yük
    TARGET_RPS = 45.0   # dinamik poll'un hedeflediği toplam istek/sn (funnel güvenli bölge)

    def _record(self, status):
        sec = int(time.time())
        bad = status == 429 or status >= 500
        with self._traffic_lock:
            b = self._traffic.get(sec)
            if b is None:
                b = self._traffic[sec] = [0, 0]
                for old in [k for k in self._traffic if k < sec - 60]:
                    del self._traffic[old]
            b[0] += 1
            if bad:
                b[1] += 1

    def get_stats(self, window=10):
        """Organizatör ekranı için anlık yük: aktif kişi, istek/sn (son `window` sn
        ortalaması), son 60 sn hata (429/5xx), önerilen poll aralığı ve yük oranı
        (istek/sn ÷ hedef). Sunucu-dışı (funnel 502) hataları buradan görünmez."""
        now = int(time.time())
        with self._traffic_lock:
            reqs = sum(v[0] for k, v in self._traffic.items() if now - window <= k < now)
            errs = sum(v[1] for k, v in self._traffic.items() if k >= now - 60)
        rps = reqs / float(window)
        return {
            "active": len(self._seen),
            "rps": round(rps, 1),
            "errors60": errs,
            "pollMs": self._poll_ms(),
            "targetRps": self.TARGET_RPS,
            "load": round(rps / self.TARGET_RPS, 2),
            "votesAccepted": self._votes_total,
        }

    def _bump(self):
        """/api/current durum sürümünü artır → açık pollar bir sonraki seferde 200 (taze) alır."""
        self._state_ver += 1

    def set_current(self, game):
        self.current_game = game
        if game and game.get("id"):
            gid = game["id"]
            with self._lock:
                if gid not in self.launched_games:
                    self.launched_order.append(gid)
                self.launched_games[gid] = game.get("name", gid)
        self._bump()

    def withdraw_launch(self, gid, drop=True):
        """Başlatma tutmadı (oyun penceresi gelmeden kapandı / yüklenirken iptal): oyun telefonlarda
        "şimdi sunuluyor" kalmasın. drop=True ve oy almamışsa oy listesinden de çıkar (bu başlatmayla
        listeye girmişti; seyirci görmediği oyuna oy veremesin)."""
        with self._lock:
            if self.current_game and self.current_game.get("id") == gid:
                self.current_game = None
            if drop and gid in self.launched_games and not any(v.get("game_id") == gid for v in self.votes):
                self.launched_games.pop(gid, None)
                self.launched_order = [g for g in self.launched_order if g != gid]
        self._bump()

    def set_excluded(self, ids):
        """Liste dışı oyunlar: telefon oy listesinden düşer, sonuç hesabına girmez.
        Verilmiş oylar votes.json'da kalır; oyun geri alınırsa oylarıyla döner."""
        ids = {str(i) for i in (ids or []) if i}
        with self._lock:
            if ids == self.excluded:
                return
            self.excluded = ids
            for gid in ids:
                self.launched_games.pop(gid, None)
            self.launched_order = [g for g in self.launched_order if g not in ids]
        self._bump()

    def add_presented(self, games):
        """Daha önce sunulmuş oyunları telefon oy listesine ekle (güncel oyunu DEĞİŞTİRMEDEN).
        games: [{"id","name"}] sunum sırasıyla. Uygulama yeniden açılınca kalıcı sunum ilerlemesinden çağrılır."""
        added = False
        with self._lock:
            for g in games or []:
                gid = g.get("id") if isinstance(g, dict) else None
                if isinstance(gid, str) and gid and gid not in self.launched_games and gid not in self.excluded:
                    self.launched_order.append(gid)
                    self.launched_games[gid] = str(g.get("name") or gid)
                    added = True
        if added:
            self._bump()

    def set_closed(self, closed):
        """Oylamayı kapat (True) / yeniden aç (False). Kapalıyken /api/vote 'closed' döner."""
        save_voting_closed(closed)
        self.closed = bool(closed)
        self._bump()

    def set_numbers(self, numbers, teams=None):
        """Sunum sıra numaraları {oyun_id: no} (+ isteğe bağlı takım adları {oyun_id: takım}).
        Oylar kimliğe bağlıdır; bu yalnız gösterimdir."""
        if teams is not None:
            self.teams = {str(k): str(v)[:200] for k, v in teams.items() if v}
        clean = {}
        for gid, n in (numbers or {}).items():
            try:
                clean[str(gid)] = int(n)
            except (TypeError, ValueError):
                continue
        self.numbers = clean
        self._bump()

    def set_upcoming(self, game):
        self.upcoming = game if (game and game.get("id")) else None
        self._bump()

    def set_config(self, config):
        self.config = config
        self._page_cache = {}   # etiket/ölçek değişmiş olabilir → sayfaları yeniden üret
        self._sync_codes()
        self._bump()

    def get_results(self):
        with self._lock:
            scale = self.config.get("scale", 10)
            groups_config = self.config.get("groups", {})
            categories = [c for c in self.config.get("categories", []) if c.get("enabled", True)]
            cat_ids = [c["id"] for c in categories]
            cat_weight = {c["id"]: c.get("weight", 0) for c in categories}
            # "Son çarpan" kategorisi (ör. Tema Uyumu): ağırlıklı ortalamaya GİRMEZ;
            # oylardan çıkan puan, bu kategorinin ortalaması/scale ile ÇARPILIR (×0.1–×1.0).
            mult_id = next((c["id"] for c in categories if c.get("multiplier")), None)
            sum_ids = [cid for cid in cat_ids if cid != mult_id]

            # games[gid] = {id, name, by_group:{grp:{voters:set, cats:{cid:[scores]}}}}
            games = {}
            for v in self.votes:
                gid = v["game_id"]
                if gid in self.excluded:      # liste dışı: sıralamaya girmez
                    continue
                g = games.setdefault(gid, {"id": gid, "name": v.get("game_name", gid), "by_group": {}})
                bg = g["by_group"].setdefault(v["group"], {"voters": set(), "cats": {}})
                if v.get("voter") is not None:
                    bg["voters"].add(v["voter"])
                for cid, sc in (v.get("scores") or {}).items():
                    bg["cats"].setdefault(cid, []).append(sc)

            result_games = []
            for gid, g in games.items():
                groups_result = {}
                total_votes = 0
                for grp_name in groups_config:
                    bg = g["by_group"].get(grp_name)
                    if not bg:
                        groups_result[grp_name] = {"score": None, "count": 0, "categories": {}}
                        continue
                    count = len(bg["voters"])
                    total_votes += count
                    cat_res = {}
                    for cid in cat_ids:
                        lst = bg["cats"].get(cid, [])
                        cat_res[cid] = ({"avg": round(sum(lst) / len(lst), 10), "count": len(lst)}
                                        if lst else {"avg": None, "count": 0})
                    # group score = weight-normalized avg over enabled categories that got votes
                    tw = sum(cat_weight[cid] for cid in sum_ids if cat_res[cid]["avg"] is not None)
                    gscore = (sum(cat_res[cid]["avg"] * (cat_weight[cid] / tw)
                                  for cid in sum_ids if cat_res[cid]["avg"] is not None)
                              if tw > 0 else None)
                    groups_result[grp_name] = {
                        "score": round(gscore, 10) if gscore is not None else None,
                        "count": count, "categories": cat_res,
                    }

                # weighted total over enabled groups that have a score
                enabled = [(n, c) for n, c in groups_config.items()
                           if c.get("enabled", True) and groups_result[n]["score"] is not None]
                gw = sum(c["weight"] for _, c in enabled)
                weighted = (sum(groups_result[n]["score"] * (c["weight"] / gw) for n, c in enabled)
                            if gw > 0 else 0)

                # group-weighted per-category overall (for Excel / ranking image later)
                cat_overall = {}
                for cid in cat_ids:
                    parts = [(c["weight"], groups_result[n]["categories"][cid]["avg"])
                             for n, c in groups_config.items()
                             if c.get("enabled", True)
                             and groups_result[n]["categories"].get(cid, {}).get("avg") is not None]
                    ww = sum(w for w, _ in parts)
                    cat_overall[cid] = round(sum(a * (w / ww) for w, a in parts), 10) if ww > 0 else None

                # son çarpan: grup ağırlıklı tema ortalaması / scale. Tema oyu yoksa ceza yok (×1).
                base = weighted
                mult = None
                if mult_id is not None:
                    mavg = cat_overall.get(mult_id)
                    mult = round(mavg / scale, 10) if mavg is not None else None
                    weighted = base * (mult if mult is not None else 1.0)

                result_games.append({
                    "id": gid, "name": g["name"],
                    "weighted": round(weighted, 10),
                    "base_weighted": round(base, 10),
                    "multiplier": mult,
                    "groups": groups_result,
                    "category_overall": cat_overall,
                    "total_votes": total_votes,
                })

            # admin ek puanı: oylardan çıkan sonucun ÜSTÜNE eklenir (100 üzerinden girilir,
            # iç hesap 1–scale ölçeğinde → scale/100 ile çevrilir). 100'ü geçebilir.
            bonus = load_bonus()
            seen = set()
            for rg in result_games:
                pts = (bonus.get(rg["id"]) or {}).get("points", 0.0)
                rg["vote_weighted"] = rg["weighted"]
                rg["bonus"] = pts
                rg["weighted"] = round(rg["weighted"] + pts * scale / 100.0, 10)
                seen.add(rg["id"])
            for gid, b in bonus.items():   # oy almamış ama ek puanı olan oyun
                # liste dışı oyun ek puanıyla da sıralamaya girmez (oyları gibi ek puanı da saklı kalır)
                if gid in seen or gid in self.excluded or b["points"] <= 0:
                    continue
                result_games.append({
                    "id": gid, "name": b.get("name") or gid,
                    "weighted": round(b["points"] * scale / 100.0, 10),
                    "vote_weighted": 0.0, "base_weighted": 0.0, "multiplier": None, "bonus": b["points"],
                    "groups": {n: {"score": None, "count": 0, "categories": {}} for n in groups_config},
                    "category_overall": {cid: None for cid in cat_ids},
                    "total_votes": 0,
                })

            result_games.sort(key=lambda x: x["weighted"], reverse=True)
            # Eşit puan = aynı sıra (1, 2, 2, 4); "eşit" gösterilen yuvarlanmış değere göre (rank_key).
            # Masaüstü sonuç ekranı/sahne/tören/PNG ve Excel bu alanı kullanır.
            for rg, rk in zip(result_games, competition_ranks([rank_key(rg["weighted"], scale) for rg in result_games])):
                rg["rank"] = rk

            # KATILIM = oturum geneli TEKİL oy veren sayısı (kişi), oyların toplamı DEĞİL.
            # Tek cihaz 3 ayrı oyuna oy verse bile o grup için 1 kişi sayılır.
            session_voters = {}
            for v in self.votes:
                vid = v.get("voter")
                if vid is not None:
                    session_voters.setdefault(v.get("group"), set()).add(vid)
            participants = {g: len(s) for g, s in session_voters.items()}
            all_voter_ids = set()
            for s in session_voters.values():
                all_voter_ids |= s

            return {
                "scale": scale,
                "multiplier_category": mult_id,
                "groups": {n: {"enabled": c.get("enabled", True), "weight": c["weight"], "label": c["label"]}
                           for n, c in groups_config.items()},
                "categories": [{"id": c["id"], "label": c["label"], "weight": c.get("weight", 0),
                                "enabled": c.get("enabled", True),
                                "multiplier": bool(c.get("multiplier"))}
                               for c in self.config.get("categories", [])],
                "games": result_games,
                "participants": participants,            # grup -> tekil kişi sayısı
                "participants_total": len(all_voter_ids),  # toplam tekil kişi
                "current": self.current_game["id"] if self.current_game else None,
            }

    # ------------------------------------------------------------- xlsx export

    def export_xlsx(self, path, game_meta=None, jam_meta=None):
        """Write the detailed, formatted technical results workbook (openpyxl).

        7 sheets:
        1) Özet (ranked, per-group avgs, team & itch link)
        2) Kategori Kırılımı (game x category overall)
        3) Grup Kırılımı (per group: game x category + vote count)
        4) Ham Oylar (every raw vote, for audit)
        5) Özel Ödüller (top 3 per category and per group)
        6) Denetim (voter coverage, missing games, straight-lining/fast-vote flags)
        7) Metodoloji (jam info, export timestamp, group/category weights, totals)
        """
        import statistics
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        game_meta = game_meta or {}
        jam_meta = jam_meta or {}

        res = self.get_results()
        scale = res.get("scale", 10)
        groups_meta = res.get("groups", {})           # name -> {enabled,weight,label}
        group_names = [n for n, c in groups_meta.items() if c.get("enabled", True)]
        all_cats = res.get("categories", [])
        cats = [c for c in all_cats if c.get("enabled", True)]
        cat_ids = [c["id"] for c in cats]
        cat_weights = {c["id"]: float(c.get("weight", 0) or 0) for c in cats}
        games = res.get("games", [])                  # already sorted by weighted desc

        with self._lock:
            raw = list(self.votes)

        mult_cat = res.get("multiplier_category")
        share_den = sum(w for cid, w in cat_weights.items() if cid != mult_cat)

        def cat_share(cid):
            """Kategorinin oy puanındaki gerçek payı (0–1); çarpan kategorisi ortalamaya girmez."""
            if cid == mult_cat or share_den <= 0:
                return 0.0
            return cat_weights.get(cid, 0.0) / share_den

        # Compute per-vote weighted composite score (for game-level stats & voter audit)
        # (sonuçla aynı kural: ağırlığı 0 olan kategori ve son çarpan ortalamaya girmez;
        # eskiden 0 ağırlık 1 sayılıyor, çarpan da ortalamaya katılıyordu)
        def vote_composite(scores_dict):
            num, den = 0.0, 0.0
            for cid in cat_ids:
                if cid in scores_dict and scores_dict[cid] is not None and cid != mult_cat:
                    w = cat_weights.get(cid, 0.0)
                    if w <= 0:
                        continue
                    num += float(scores_dict[cid]) * w
                    den += w
            return (num / den) if den > 0 else None

        game_scores_all = {}   # gid -> [composite, ...]
        for v in raw:
            gid = v.get("game_id", "")
            sc = vote_composite(v.get("scores", {}) or {})
            if sc is not None:
                game_scores_all.setdefault(gid, []).append(sc)

        HEAD_FILL = PatternFill("solid", fgColor="1E293B")
        SUB_FILL = PatternFill("solid", fgColor="334155")
        HEAD_FONT = Font(bold=True, color="FFFFFF")
        LEAD_FILL = PatternFill("solid", fgColor="DCFCE7")
        LEAD_FONT = Font(bold=True, color="14532D")
        WARN_FILL = PatternFill("solid", fgColor="FEF3C7")
        WARN_FONT = Font(bold=True, color="92400E")
        thin = Side(style="thin", color="D0D0D0")
        BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
        CENTER = Alignment(horizontal="center", vertical="center")

        def glabel(n):
            return groups_meta.get(n, {}).get("label", n)

        def style_header(ws, row=1, fill=HEAD_FILL):
            for cell in ws[row]:
                cell.fill = fill
                cell.font = HEAD_FONT
                cell.alignment = CENTER
                cell.border = BORDER

        def autosize(ws, widths):
            for i, w in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(i)].width = w

        wb = Workbook()

        # ---- Sheet 1: Özet ------------------------------------------------
        ws = wb.active
        ws.title = "Özet"
        # sonuçlar 100 üzerinden (oylar 1–scale verilir; Ham Oylar sayfası ham değerleri tutar)
        def p100(v, nd=1):
            return None if v is None else round(float(v) * 100.0 / scale, nd)
        SCORE_FMT = "0.00000"   # sonuç puanları: virgülden sonra 5 basamak
        mult_id = res.get("multiplier_category")
        mult_label = next((c["label"] for c in cats if c["id"] == mult_id), mult_id)
        header = ["#", "Oyun", "Sonuç Puanı (/100)", "Oy Puanı (/100)", "Ek Puan", "Toplam Oy"]
        if mult_id:
            header += ["Çarpan Öncesi (/100)", f"{mult_label} Çarpanı"]
        header += [f"{glabel(n)} Ort." for n in group_names]
        header += ["Takım / Geliştirici", "itch.io Linki"]
        ws.append(header)
        # "#" = paylaşılan sıra (1, 2, 2, 4); "eşit" = bu sayfadaki 5 basamaklı sonuç puanı
        ranks = competition_ranks([rank_key(g.get("weighted"), scale) for g in games])
        for i, g in zip(ranks, games):
            gid = g.get("id", "")
            meta = game_meta.get(gid) or {}
            row = [i, g.get("name", gid), p100(g.get("weighted"), 5),
                   p100(g.get("vote_weighted", g.get("weighted")), 5), g.get("bonus", 0) or 0,
                   g.get("total_votes", 0)]
            if mult_id:
                m = g.get("multiplier")
                row += [p100(g.get("base_weighted"), 5), (round(m, 5) if m is not None else "oy yok (×1)")]
            for n in group_names:
                row.append(p100((g.get("groups", {}).get(n) or {}).get("score")))
            row += [meta.get("team", ""), meta.get("url", "")]
            ws.append(row)
            # Sonuç / Oy Puanı / Çarpan Öncesi (/ çarpan): 5 basamak göster
            for col in ([3, 4] + ([7, 8] if mult_id else [])):
                c = ws.cell(row=ws.max_row, column=col)
                if isinstance(c.value, (int, float)):
                    c.number_format = SCORE_FMT
            if i == 1:
                for cell in ws[ws.max_row]:
                    cell.fill = LEAD_FILL
                    cell.font = LEAD_FONT
        style_header(ws)
        ws.freeze_panes = "A2"
        autosize(ws, [5, 30, 18, 16, 10, 10] + ([18, 18] if mult_id else []) + [13] * len(group_names) + [22, 34])

        # ---- Sheet 2: Kategori Kırılımı (game x category overall) ---------
        ws = wb.create_sheet("Kategori Kırılımı")
        # ×pay = hesapta GERÇEKTEN kullanılan pay: ağırlık / (çarpan dışı etkin kategorilerin ağırlık
        # toplamı). Eskiden ağırlık/100 yazılıyordu: çarpan kategorisi toplamdan düşünce (varsayılan
        # 85) ya da ağırlıklar 100'e tamamlanmayınca dosyadaki katsayıyla yeniden hesap tutmuyordu.
        header = ["Oyun"] + [(f"{c['label']} (son çarpan)" if c.get("multiplier") else f"{c['label']} (×{cat_share(c['id']):.2f})") for c in cats]
        ws.append(header)
        for g in games:
            co = g.get("category_overall", {}) or {}
            ws.append([g.get("name", g.get("id"))] + [p100(co.get(c["id"])) for c in cats])
        style_header(ws)
        ws.freeze_panes = "B2"
        autosize(ws, [32] + [16] * len(cats))

        # ---- Sheet 3: Grup Kırılımı (per group: game x category + count) --
        ws = wb.create_sheet("Grup Kırılımı")
        header = ["Grup", "Oyun", "Grup Skoru", "Oy Sayısı"] + [c["label"] for c in cats]
        ws.append(header)
        for n in group_names:
            for g in games:
                bg = g.get("groups", {}).get(n) or {}
                gcats = bg.get("categories", {}) or {}
                row = [glabel(n), g.get("name", g.get("id")), p100(bg.get("score")), bg.get("count", 0)]
                for c in cats:
                    row.append(p100((gcats.get(c["id"]) or {}).get("avg")))
                ws.append(row)
        style_header(ws)
        ws.freeze_panes = "A2"
        autosize(ws, [12, 32, 12, 10] + [14] * len(cats))

        # ---- Sheet 4: Ham Oylar (audit) -----------------------------------
        ws = wb.create_sheet("Ham Oylar")
        header = ["Grup", "Oyun", "Voter", "Zaman"] + [c["label"] for c in cats]
        ws.append(header)
        raw_sorted = sorted(raw, key=lambda v: (v.get("group", ""), v.get("game_name", ""), v.get("ts", 0)))
        for v in raw_sorted:
            ts = v.get("ts")
            when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)) if ts else ""
            scores = v.get("scores", {}) or {}
            row = [glabel(v.get("group", "")), v.get("game_name", v.get("game_id", "")),
                   self.voter_name(v.get("group", ""), v.get("voter")) or v.get("voter", ""), when]
            row += [scores.get(cid) for cid in cat_ids]
            ws.append(row)
        style_header(ws)
        ws.freeze_panes = "A2"
        autosize(ws, [12, 32, 26, 19] + [12] * len(cats))

        # ---- Sheet 5: Özel Ödüller (Top 3 per category & per group) -------
        ws = wb.create_sheet("Özel Ödüller")
        ws.append(["Ödül / Kategori", "1. Sıra", "Puan (/100)", "2. Sıra", "Puan (/100)", "3. Sıra", "Puan (/100)"])

        def award_row(title, pairs):
            """Eşit puan (bu sayfada gösterilen 1 basamaklı /100 değer) = aynı sıra: o sıranın hücresine
            birlikte yazılır; atlanan sıra (1, 1, 3 → 2. yok) "—"."""
            ranked = sorted(pairs, key=lambda x: x[1], reverse=True)
            shown = [p100(v) for _, v in ranked]
            by_rank = {}
            for (name, _), rk, val in zip(ranked, competition_ranks(shown), shown):
                by_rank.setdefault(rk, ([], val))[0].append(str(name))
            row = [title]
            for k in (1, 2, 3):
                if k in by_rank:
                    row += [", ".join(by_rank[k][0]), by_rank[k][1]]
                else:
                    row += ["—", None]
            ws.append(row)

        for c in cats:
            cid = c["id"]
            award_row(f"En İyi {c['label']}",
                      [(g.get("name", g.get("id")), (g.get("category_overall") or {}).get(cid))
                       for g in games if (g.get("category_overall") or {}).get(cid) is not None])
        for n in group_names:
            award_row(f"{glabel(n)} Özel Ödülü",
                      [(g.get("name", g.get("id")), (g.get("groups", {}).get(n) or {}).get("score"))
                       for g in games if (g.get("groups", {}).get(n) or {}).get("score") is not None])
        style_header(ws)
        ws.freeze_panes = "A2"
        autosize(ws, [26, 26, 9, 26, 9, 26, 9])

        # ---- Sheet 6: Denetim (Voter coverage, missing games, anomalies) --
        ws = wb.create_sheet("Denetim")
        ws.append(["Grup", "Seçmen (Voter)", "Oy Verilen", "Eksik Oyun", "Ort. Puan (/100)", "Uyarı / Durum", "Eksik Oyunlar"])
        # yalnız oy almış oyunlar: salt ek puanlı oyun "eksik oy" saydırmasın
        all_game_ids = [g.get("id") for g in games if g.get("total_votes", 0) > 0]
        game_name_map = {g.get("id"): g.get("name", g.get("id")) for g in games}
        by_voter = {}
        for v in raw:
            key = (v.get("group", ""), v.get("voter", ""))
            by_voter.setdefault(key, []).append(v)

        for (grp, voter), vlist in sorted(by_voter.items()):
            voted_gids = {v.get("game_id") for v in vlist}
            missing = [game_name_map[gid] for gid in all_game_ids if gid not in voted_gids]
            all_vals = []
            comp_vals = []
            ts_list = []
            for v in vlist:
                sc = v.get("scores", {}) or {}
                for cid in cat_ids:
                    if cid in sc and sc[cid] is not None:
                        all_vals.append(float(sc[cid]))
                cval = vote_composite(sc)
                if cval is not None:
                    comp_vals.append(cval)
                if v.get("ts"):
                    ts_list.append(float(v["ts"]))
            avg_v = round(sum(comp_vals) / len(comp_vals), 2) if comp_vals else None
            flags = []
            if missing and len(all_game_ids) > 0:
                flags.append(f"Eksik oy ({len(voted_gids)}/{len(all_game_ids)})")
            if len(vlist) >= 2 and all_vals and (all(x == 1 for x in all_vals) or all(x == scale for x in all_vals)):
                flags.append("Tekdüze uç puan")
            if len(ts_list) >= 3:
                ts_sorted = sorted(ts_list)
                avg_gap = (ts_sorted[-1] - ts_sorted[0]) / (len(ts_sorted) - 1)
                if avg_gap < 3.0:
                    flags.append(f"Çok hızlı oy ({avg_gap:.1f}sn)")
            status_txt = ", ".join(flags) if flags else "Normal"
            ws.append([
                glabel(grp), self.voter_name(grp, voter) or voter, len(voted_gids), len(missing),
                p100(avg_v), status_txt, ", ".join(missing) if missing else "—"
            ])
            if flags:
                cell = ws.cell(row=ws.max_row, column=6)
                cell.fill = WARN_FILL
                cell.font = WARN_FONT
        style_header(ws)
        ws.freeze_panes = "A2"
        autosize(ws, [14, 24, 12, 12, 11, 30, 42])

        # ---- Ek Puanlar (admin) -------------------------------------------
        ws = wb.create_sheet("Ek Puanlar")
        ws.append(["Oyun", "Ek Puan", "Not"])
        name_of = {g.get("id"): g.get("name", g.get("id")) for g in games}
        for gid, b in sorted(load_bonus().items(), key=lambda kv: -kv[1]["points"]):
            ws.append([name_of.get(gid) or b.get("name") or gid, b["points"], b.get("note", "")])
        if ws.max_row == 1:
            ws.append(["— ek puan verilmedi —", None, None])
        style_header(ws)
        ws.freeze_panes = "A2"
        autosize(ws, [30, 10, 60])

        # ---- Sheet 7: Metodoloji (Meta info & scoring weights) ------------
        ws = wb.create_sheet("Metodoloji")
        ws.append(["Alan", "Değer"])
        style_header(ws, row=1)
        unique_voters = len({(v.get("group", ""), v.get("voter", "")) for v in raw})
        meta_rows = [
            ("Jam Adı", jam_meta.get("name") or self.brand.get("jamName") or "JamDeck"),
            ("Dışa Aktarma Zamanı", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())),
            ("Puan Skalası", f"Oylar 1 – {scale} verilir; sonuçlar 100 üzerinden gösterilir (Ham Oylar sayfası verilen oyları aynen tutar)"),
            ("Oylanan Oyun Sayısı", len(games)),
            ("Toplam Oy Kaydı", len(raw)),
            ("Tekil Seçmen Sayısı", unique_voters),
            ("Hesaplama Yöntemi", ("Grup ağırlıklı ortalama (her grupta kategori ağırlıklı ortalama)"
                                   + (f" × {mult_label} çarpanı ({mult_label} ortalaması / {scale}; ağırlıklı ortalamaya girmez)" if mult_id else "")
                                   + " + admin ek puanı (Ek Puanlar sayfası)")),
        ]
        for k, val in meta_rows:
            ws.append([k, val])

        ws.append([])
        # grup ağırlığı, o oyuna oy veren etkin grupların ağırlık toplamına bölünerek uygulanır → "%" değil
        ws.append(["Grup", "Durum", "Ağırlık", "Tekil Seçmen", "Toplam Oy"])
        style_header(ws, row=ws.max_row, fill=SUB_FILL)
        for n, gcfg in groups_meta.items():
            gv = [v for v in raw if v.get("group") == n]
            uv = len({v.get("voter") for v in gv})
            ws.append([
                gcfg.get("label", n),
                "Aktif" if gcfg.get("enabled", True) else "Kapalı",
                gcfg.get("weight", 0),
                uv,
                len(gv),
            ])

        ws.append([])
        # "Ağırlık" girilen tam sayıdır; hesapta kullanılan pay "Oy Puanındaki Pay" sütunudur
        ws.append(["Kategori", "Durum", "Ağırlık", "Oy Puanındaki Pay (%)"])
        style_header(ws, row=ws.max_row, fill=SUB_FILL)
        for c in all_cats:
            on = c.get("enabled", True)
            if on and c["id"] == mult_cat:
                share = f"son çarpan (ortalama / {scale})"
            else:
                share = round(cat_share(c["id"]) * 100, 2) if on else None
            ws.append([
                c.get("label", c.get("id")),
                "Aktif" if on else "Kapalı",
                c.get("weight", 0),
                share,
            ])
        autosize(ws, [26, 48, 14, 15, 12])

        # Formül enjeksiyonu: openpyxl "=" ile başlayan HER metni formül yazar. Seçmen/oyun/
        # takım adları dışarıdan gelir ("=HYPERLINK(…&A1)" düzenleyicinin Excel'inde canlı
        # formül oluyordu). Dosya bilerek hiç formül içermez → hepsi düz metne çevrilir.
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if c.data_type == "f":
                        c.data_type = "s"
        wb.save(path)
        return {"ok": True, "path": path, "games": len(games), "votes": len(raw)}

    @property
    def is_running(self) -> bool:
        return self.running

    def _load_votes(self):
        # ana dosya bozuksa .bak'tan kurtar (canlı etkinlikte veri kaybına karşı)
        for path in (VOTES_FILE, VOTES_FILE + ".bak"):
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        self.votes = json.load(f)
                    self._rebuild_index()
                    return
                except (json.JSONDecodeError, IOError):
                    continue
        self.votes = []
        self._rebuild_index()

    def _rebuild_index(self):
        self._vote_index = {(v.get("group"), v.get("game_id"), v.get("voter")): i
                            for i, v in enumerate(self.votes)}

    def _poll_ms(self):
        """Telefonların durum sorma aralığı (ms) — DİNAMİK: aktif kişi sayısına göre
        otomatik ayarlanır. Az kişi → hızlı (responsive); çok kişi → yavaş (yük düşük).
        Böylece toplam istek/sn ~sabit kalır (funnel sınırının altında) → kapasite artar.
        config.pollSeconds verilirse SABİT olur (override). Aralık: 2.5–25 sn."""
        cfg = (self.config or {})
        if cfg.get("pollSeconds"):
            try:
                return int(max(1.5, float(cfg["pollSeconds"])) * 1000)
            except (TypeError, ValueError):
                pass
        # CANLI STRES TESTİ DATASI (Tailscale Funnel): ≤50 req/s → %99.3-100;
        # ~70 req/s → %99.6 (nadir 502); ~90 req/s → çöküş (%54). Hedefi güvenli
        # bölgenin içine (45 req/s) koyuyoruz → ~%100, bol marj.
        n = len(self._seen)              # aktif voter (flush thread 30 sn'de bir budar)
        target_rps = self.TARGET_RPS
        ms = int(n / target_rps * 1000)
        # alt 2.5 sn (az kişide responsive), üst 25 sn (çok kişide yük düşük; ~1250 kişiye
        # kadar req/s 45 altında kalır, sonra hafif tırmanır ama 70'e (güvenli) ~1750'de ulaşır)
        return max(2500, min(25000, ms))

    def _flush_loop(self):
        """Biriktirilmiş kayıt: oylar her POST'ta değil, en fazla ~1.5 sn'de bir
        diske yazılır → yazma yolundaki O(n²)/disk darboğazı kalkar. Kilit kısa
        süre (tek dosya yazımı) tutulur; bu sıklıkta önemsiz."""
        while self.running:
            time.sleep(1.5)
            # Bu döngü ASLA ölmemeli: beklenmedik bir hata (disk dolu vb.) thread'i
            # sessizce öldürürse sonraki oylar diske hiç yazılmazdı.
            try:
                self._flush_dirty()
                now = time.time()
                # aktif-voter sayacını buda: 30 sn'dir sormayan ayrılmış sayılır (dinamik poll)
                if self._seen:
                    cutoff = now - 30
                    for v in [v for v, ts in list(self._seen.items()) if ts < cutoff]:
                        self._seen.pop(v, None)
                # rate-limit tablosunu buda (her cihaz bir anahtar → sınırsız büyümesin)
                if self._rate:
                    window = float((self.config.get("rateLimit") or {}).get("windowSec", 10))
                    with self._lock:
                        for k in [k for k, ts in self._rate.items() if not ts or now - ts[-1] > window]:
                            self._rate.pop(k, None)
                if self._acc_fail:
                    with self._lock:
                        for k in [k for k, q in self._acc_fail.items()
                                  if not q or now - q[-1] > ACCESS_FAIL_WINDOW]:
                            self._acc_fail.pop(k, None)
            except Exception:
                pass

    def _flush_dirty(self):
        """Kaydedilmemiş oy varsa diske yaz. Ana kilit YALNIZ anlık kopya için tutulur;
        JSON yazımı + fsync kilit DIŞINDA yapılır → yazma sürerken gelen oy/poll
        istekleri beklemez (eskiden binlerce oyda her 1.5 sn'de tüm istekler dururdu).
        Kilit sırası her yerde: _save_lock → _lock (kilitlenme olmaz)."""
        with self._save_lock:
            with self._lock:
                if not self._dirty:
                    return
                self._dirty = False
                data = [dict(v) for v in self.votes]   # sığ kopya: scores değiştirilmez, yeniden atanır
            if not self._write_votes(data):
                with self._lock:
                    self._dirty = True   # yazılamadı → bir sonraki turda yeniden dene

    def _save_votes(self):
        """Geriye dönük uyumluluk: mevcut oyların anlık kopyasını hemen yaz."""
        with self._save_lock:
            with self._lock:
                data = [dict(v) for v in self.votes]
            self._write_votes(data)

    def _write_votes(self, data):
        """Oyları çökmeye/bozulmaya dayanıklı kaydet: önce .tmp'ye yaz + fsync,
        eski sağlam dosyayı .bak'a kopyala (tek-adım geri — yanlış sıfırlamayı bile
        kurtarır), sonra atomik os.replace. Ayrıca zaman damgalı anlık görüntü.
        _save_lock tutularak çağrılır. Başarıda True."""
        try:
            tmp = VOTES_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
                f.flush()
                os.fsync(f.fileno())
            if os.path.exists(VOTES_FILE):
                try:
                    shutil.copy2(VOTES_FILE, VOTES_FILE + ".bak")
                except OSError:
                    pass
            os.replace(tmp, VOTES_FILE)   # atomik: yarım yazılmış dosya asla kalmaz
            self._snapshot_votes(data)
            return True
        except (OSError, TypeError, ValueError):
            return False

    def _snapshot_votes(self, data=None):
        """Dolu oy durumunun zaman damgalı yedeği (vote_backups/), en fazla 60 sn'de
        bir, son 30 kopya tutulur. Boş durum yedeklenmez (yanlış sıfırlama iyi
        anlık görüntüleri itip atmasın; geri alma için .bak zaten var)."""
        if data is None:
            data = self.votes
        if not data:
            return
        now = time.time()
        if now - getattr(self, "_last_snapshot", 0) < 60:
            return
        self._last_snapshot = now
        try:
            d = os.path.join(DATA_DIR, "vote_backups")
            os.makedirs(d, exist_ok=True)
            ts = time.strftime("%Y%m%d-%H%M%S")
            with open(os.path.join(d, "votes-%s.json" % ts), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            snaps = sorted(glob.glob(os.path.join(d, "votes-*.json")))
            for old in snaps[:-30]:
                try:
                    os.remove(old)
                except OSError:
                    pass
        except OSError:
            pass

    def reset_votes(self):
        """Wipe all collected votes (memory + votes.json) so the live counter /
        results start fresh. The current game is kept (a mid-session reset shouldn't
        blank out voters' active game); other launched games leave the phone list. Credential
        seats (pin authorizations + code claims) are left intact (use 'Regenerate'
        for those), but open-access auto-admit seats AND name-list claims ARE freed so a fresh event
        starts with an empty audience (open seats are participation, not a key).
        Telefon bağlantıları (seçmen + kod panosu) da YENİLENİR: yeni etkinlik = yeni QR; eskileri 404."""
        with self._save_lock:
            with self._lock:
                self._rotate_links_locked()
                self.votes = []
                self._vote_index = {}
                # Arayüz sıfırlamada sunumu da baştan alır: provada sunulan oyunlar telefon oy
                # listesinde kalırsa seyirci henüz görmediği oyunlara oy verebiliyordu. Yalnız
                # şu an sunulan oyun (varsa) listede kalır.
                cur = (self.current_game or {}).get("id")
                self.launched_order = [g for g in self.launched_order if g == cur]
                self.launched_games = {g: n for g, n in self.launched_games.items() if g == cur}
                self._dirty = False
                for gname, gcfg in self.config.get("groups", {}).items():
                    acc = gcfg.get("access", "open")
                    if acc == "open":
                        self.access["authorized"].pop(gname, None)
                    elif acc == "names":
                        # isim bağları da katılımdır (anahtar değil): prova telefonunun
                        # aldığı isim gerçek etkinlikte "isim kullanılıyor" demesin
                        self.access.setdefault("names", {}).pop(gname, None)
                        self.access["authorized"].pop(gname, None)
                self._state_ver += 1
                self._save_access()
            self._write_votes([])
        return {"ok": True}

    # ----------------------------------------------------------- access control

    def _load_access(self):
        self.access = {"codes": {}, "authorized": {}, "names": {}}
        if os.path.exists(ACCESS_FILE):
            try:
                with open(ACCESS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.access["codes"] = data.get("codes", {}) or {}
                    self.access["authorized"] = data.get("authorized", {}) or {}
                    self.access["names"] = data.get("names", {}) or {}
            except (json.JSONDecodeError, UnicodeDecodeError):
                # bozuk dosya sessizce ezilmesin: kanıt/elle kurtarma için kenara alınır
                try:
                    os.replace(ACCESS_FILE, "%s.corrupt-%d" % (ACCESS_FILE, int(time.time())))
                except OSError:
                    pass
            except OSError:
                pass

    def _save_access(self, durable=True):
        """Atomik: önce .tmp (+ fsync), sonra os.replace. Eskiden dosya yerinde yeniden
        yazılıyordu; yazım ortasında çökme/kapanma yarım JSON bırakıyor, sonraki açılışta
        _load_access onu sessizce boş sayıyor ve _sync_codes dağıtılmış kodların YERİNE yeni
        kodlar üretiyordu (PIN/isim yetkileri de gider). durable=False: yalnız açık+limitli
        koltuk (sıcak yol, ana kilit altında; fsync maliyeti ~3x) — süreç çökmesine karşı yine
        atomik, yalnız elektrik kesintisi dayanıklılığı yok; koltuk kimlik bilgisi değildir."""
        tmp = "%s.%d.tmp" % (ACCESS_FILE, threading.get_ident())
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.access, f, ensure_ascii=False, indent=2)
                f.flush()
                if durable:
                    os.fsync(f.fileno())
            os.replace(tmp, ACCESS_FILE)
        except (OSError, TypeError, ValueError):
            try:
                os.remove(tmp)
            except OSError:
                pass

    def _gen_code(self, existing):
        for _ in range(200):
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))
            if code not in existing:
                return code
        # extremely unlikely fallback: lengthen
        return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN + 2))

    def _sync_codes(self):
        """Ensure each 'codes'-mode group has exactly codeCount codes, preserving
        already-claimed ones. Groups not in codes mode keep their codes parked (so
        toggling back doesn't wipe claims) but they're unused."""
        groups = self.config.get("groups", {})
        with self._lock:
            for gname, gcfg in groups.items():
                if gcfg.get("access") != "codes":
                    continue
                want = max(0, int(gcfg.get("codeCount", 0) or 0))
                lst = self.access["codes"].setdefault(gname, [])
                existing = {c["code"] for c in lst}
                if len(lst) < want:
                    for _ in range(want - len(lst)):
                        code = self._gen_code(existing)
                        existing.add(code)
                        lst.append({"code": code, "voter": None, "ts": None})
                elif len(lst) > want:
                    # drop unclaimed codes first; never remove a claimed seat
                    unclaimed = [i for i, c in enumerate(lst) if not c.get("voter")]
                    to_remove = len(lst) - want
                    for i in reversed(unclaimed[-to_remove:] if to_remove <= len(unclaimed) else unclaimed):
                        lst.pop(i)
            self._save_access()

    def regenerate_codes(self, group):
        """Wipe a group's codes + authorizations and mint fresh ones (old codes
        and their device bindings become invalid)."""
        groups = self.config.get("groups", {})
        gcfg = groups.get(group)
        if not gcfg:
            return {"ok": False, "error": "unknown_group"}
        want = max(0, int(gcfg.get("codeCount", 0) or 0))
        with self._lock:
            existing = set()
            lst = []
            for _ in range(want):
                code = self._gen_code(existing)
                existing.add(code)
                lst.append({"code": code, "voter": None, "ts": None})
            self.access["codes"][group] = lst
            # clear authorizations gained via the old codes
            self.access["authorized"][group] = []
            self._save_access()
        return {"ok": True, "count": want}

    def get_access_codes(self):
        """Admin view: per-group access mode + codes (claimed flag, no voter ids)
        + seat usage counters."""
        groups = self.config.get("groups", {})
        out = {}
        with self._lock:
            for gname, gcfg in groups.items():
                access = gcfg.get("access", "open")
                codes = [{"code": c["code"], "claimed": bool(c.get("voter"))}
                         for c in self.access["codes"].get(gname, [])]
                authorized = list(self.access["authorized"].get(gname, []))
                voter_count = len({v["voter"] for v in self.votes
                                   if v["group"] == gname and v.get("voter")})
                names = []
                if access == "names":
                    claims = self.access["names"].get(gname, {})
                    taken = {}
                    for n in self._roster(gname):
                        key = norm_name(n)
                        i = taken.get(key, 0)
                        taken[key] = i + 1
                        names.append({"name": n, "claimed": i < len(claims.get(key, []))})
                    seats = len(names)
                    used = sum(1 for n in names if n["claimed"])
                elif access == "codes":
                    seats = len(codes)
                    used = sum(1 for c in codes if c["claimed"])
                elif access == "pin":
                    seats = int(gcfg.get("limit", 0) or 0)
                    used = len(authorized)
                else:  # open
                    limit = int(gcfg.get("limit", 0) or 0)
                    seats = limit
                    # limitli open: koltuk = rezerve edilmiş giriş; limitsiz: katılım
                    used = len(authorized) if limit > 0 else voter_count
                out[gname] = {"access": access, "codes": codes, "names": names,
                              "seats": seats, "used": used,
                              "limit": int(gcfg.get("limit", 0) or 0)}
        return out

    def _group_voter_count(self, group):
        return len({v["voter"] for v in self.votes if v["group"] == group and v.get("voter")})

    def _is_authed(self, group, voter):
        """Has this voter passed the gate for the group? Unlimited open groups
        need no gate; open groups WITH a capacity limit require a reserved seat
        (auto-admitted on first contact via _admit_open)."""
        gcfg = self.config.get("groups", {}).get(group, {})
        access = gcfg.get("access", "open")
        if access == "open" and int(gcfg.get("limit", 0) or 0) <= 0:
            return True
        if access == "names":
            # isim kapısı: yalnız GERÇEKTEN isim almış cihaz yetkili (eski PIN/kod
            # yetkisi grubu isim listesine çevirince kapıyı atlatmasın)
            return any(voter in lst for lst in self.access.get("names", {}).get(group, {}).values())
        return voter in self.access["authorized"].get(group, [])

    def _admit_open(self, group, voter):
        """Open-access seat reservation. For an open group WITH a capacity limit,
        reserve a seat for this voter on first contact (auto-admit, no PIN/code).
        Returns True if the voter holds/gets a seat, False if capacity is full.
        No-op (always True) for unlimited-open and for pin/codes groups."""
        gcfg = self.config.get("groups", {}).get(group, {})
        if gcfg.get("access", "open") != "open":
            return True  # pin/codes have their own gate
        limit = int(gcfg.get("limit", 0) or 0)
        if limit <= 0:
            return True  # unlimited
        if not voter:
            return False
        with self._lock:
            authd = self.access["authorized"].setdefault(group, [])
            if voter in authd:
                return True
            if len(authd) >= limit:
                return False
            authd.append(voter)
            self._state_ver += 1   # seat count changed → voter ETags refresh
            self._save_access(durable=False)
            return True

    def _seat_full(self, group, voter):
        """True if a NOT-yet-admitted voter cannot get a seat (capacity reached).
        Already-admitted voters are never 'full'. For open+limit and pin, a seat
        is a reserved admission; codes handle capacity at claim time."""
        gcfg = self.config.get("groups", {}).get(group, {})
        access = gcfg.get("access", "open")
        if access in ("codes", "names"):
            return False  # codes/names themselves are the seats; handled at claim time
        limit = int(gcfg.get("limit", 0) or 0)
        if limit <= 0:
            return False
        # pin and open(with limit): seat == reserved admission
        authd = self.access["authorized"].get(group, [])
        return (voter not in authd) and (len(authd) >= limit)

    def _access_wait(self, ip):
        """Bu IP erişim denemelerinden geçici olarak men edildiyse kalan saniye (yoksa 0)."""
        now = time.time()
        with self._lock:
            q = self._acc_fail.get(ip)
            if not q:
                return 0
            while q and now - q[0] > ACCESS_FAIL_WINDOW:
                q.pop(0)
            if len(q) >= ACCESS_FAIL_MAX:
                return max(1, int(ACCESS_FAIL_WINDOW - (now - q[0]) + 0.999))
            return 0

    def _access_failed(self, ip):
        now = time.time()
        with self._lock:
            if ip not in self._acc_fail and len(self._acc_fail) >= 5000:
                # tablo sınırlı: yalnız bayat kayıtlar atılır (tümünü silmek sayaçları sıfırlardı)
                for k in [k for k, q in self._acc_fail.items() if not q or now - q[-1] > ACCESS_FAIL_WINDOW]:
                    self._acc_fail.pop(k, None)
            self._acc_fail.setdefault(ip, []).append(now)

    def _rate_ok(self, key):
        """Per-key request throttle (key = voterId, IP'ye düşülebilir). voterId
        kullanmak funnel arkasında şarttır: orada tüm seyirci tek IP görünür, IP
        anahtarı 460 kişiyi tek kotaya sıkıştırırdı. voterId her cihaza kendi
        kotasını verir. Tek-oy garantisi bu değil, oy upsert'idir."""
        rl = self.config.get("rateLimit", {})
        if not rl or not rl.get("enabled", True):
            return True
        if not key:
            return True
        window = float(rl.get("windowSec", 10))
        max_hits = int(rl.get("max", 8))
        now = time.time()
        with self._lock:
            hits = [t for t in self._rate.get(key, []) if now - t < window]
            if len(hits) >= max_hits:
                self._rate[key] = hits
                return False
            hits.append(now)
            self._rate[key] = hits
        return True

    def render_page(self, kind, token, group):
        """Voter (/v/) ya da kod panosu (/k/) HTML'i → (ham, gzip, CSP). Önbellekli:
        sayfa ~100 KB (gömülü i18n + görseller); QR'ı aynı anda okutan yüzlerce kişi
        için her istekte yeniden üretip sıkıştırmak yerine bir kez üretilir. Gömülü
        ilk poll aralığı 2.5 sn'lik basamaklara yuvarlanır (önbellek birkaç girdide
        kalır); sayfa ilk yanıttan sonra X-Poll-Ms başlığına uyar."""
        pms = self._poll_ms()
        pms_q = int(-(-pms // 2500) * 2500)
        key = (kind, token, pms_q)
        hit = self._page_cache.get(key)
        if hit is not None:
            return hit
        grp_cfg = self.config.get("groups", {}).get(group, {})
        label = grp_cfg.get("label", group)
        brand = self.brand or {}
        jam_name = str(brand.get("jamName") or "JamDeck")
        tpl = VOTER_PAGE if kind == "v" else CODES_PAGE
        page = (tpl
                .replace("__LOGO__", self._logo_html())
                .replace("__LABEL__", html.escape(str(label)))
                .replace("__SCALE__", str(int(self.config.get("scale", 10) or 10)))
                .replace("__JAM__", html.escape(jam_name))   # Tabela: büyük harfe çevirme yok (TR İ/ı bozuluyordu)
                .replace("/*__THEME__*/", theme_css(brand))
                .replace("/*__THEME_LIGHT__*/", theme_light_css(brand))
                .replace("__POLL_MS__", str(pms_q))
                .replace("/*__I18N__*/", voter_i18n_block(brand.get("language", "tr"))))
        if kind == "k":
            # pano → oy sayfası düğmesi seçmen token'ını bilir (ters yön sızmaz: seçmen
            # sayfası pano token'ını hiç görmez). Token'lar URL-güvenli alfabeden.
            vtok = next((t for t, g in self.tokens.items() if g == group), "")
            page = page.replace("__VTOKEN__", vtok)
        raw = page.encode("utf-8")
        out = (raw, gzip.compress(raw, 6), page_csp(page))
        if len(self._page_cache) > 64:   # emniyet: sınırsız büyümesin
            self._page_cache = {}
        self._page_cache[key] = out
        return out

    def brand_logo(self):
        """Jam logosu (ayarlardaki data URL) → (mime, bayt, kısa özet) ya da None. Telefon sayfaları
        onu /brand/logo adresinden alır: her sayfaya gömmek yüz KB'lık sayfayı MB'lara çıkarırdı."""
        src = (self.brand or {}).get("logo")
        hit = getattr(self, "_logo_cache", None)
        if hit is not None and hit[0] == src:
            return hit[1]
        out = parse_logo(src)
        self._logo_cache = (src, out)
        return out

    def _logo_html(self):
        logo = self.brand_logo()
        return ('<img class="jam-logo" src="/brand/logo?v=%s" alt="">' % logo[2]) if logo else ""

    def hub_groups(self):
        """Rol menüsünde görünecek gruplar: açık olanlar, ayarlardaki sırayla."""
        with self._lock:
            by_group = {g: tok for tok, g in self.tokens.items()}
        out = []
        for g, cfg in (self.config.get("groups", {}) or {}).items():
            if not isinstance(cfg, dict) or not cfg.get("enabled", True) or g not in by_group:
                continue
            out.append({"id": g, "label": str(cfg.get("label", g)), "tok": by_group[g],
                        "access": str(cfg.get("access", "open"))})
        return out

    def hub_signed_in(self, voter):
        """Rol menüsü için: bu cihaz kapılı gruplardan (kod / PIN / isim) hangilerine ZATEN girmiş.
        Yalnız okur: koltuk ayırmaz, kimseyi yetkilendirmez. Açık gruplar listede yer almaz."""
        return [g["id"] for g in self.hub_groups()
                if g["access"] in ("codes", "pin", "names") and self._is_authed(g["id"], voter)]

    def render_hub_page(self):
        """Tek QR'ın açtığı rol menüsü. → (html, None) | (None, tek grubun token'ı) | (None, None)."""
        groups = self.hub_groups()
        if not groups:
            return None, None
        if len(groups) == 1:              # tek grup açık: menü gereksiz, doğrudan oy sayfası
            return None, groups[0]["tok"]
        brand = self.brand or {}
        jam_name = str(brand.get("jamName") or "JamDeck")
        page = (HUB_PAGE
                .replace("__LOGO__", self._logo_html())
                .replace("__LABEL__", html.escape(jam_name))
                .replace("__JAM__", html.escape(jam_name))
                .replace("__GROUPS__", json.dumps(groups, ensure_ascii=False).replace("</", "<\\/"))
                .replace("/*__THEME__*/", theme_css(brand))
                .replace("/*__THEME_LIGHT__*/", theme_light_css(brand))
                .replace("/*__I18N__*/", voter_i18n_block(brand.get("language", "tr"))))
        return page, None

    def render_invalid_page(self):
        """Bilinmeyen/eski /v/ ya da /k/ bağlantısı için küçük Tabela sayfası (404 ile)."""
        hit = self._page_cache.get(("invalid",))
        if hit is not None:
            return hit
        brand = self.brand or {}
        page = (INVALID_PAGE
                .replace("__LABEL__", "JamDeck")
                .replace("__JAM__", html.escape(str(brand.get("jamName") or "JamDeck")))
                .replace("/*__THEME__*/", theme_css(brand))
                .replace("/*__I18N__*/", voter_i18n_block(brand.get("language", "tr"))))
        self._page_cache[("invalid",)] = page
        return page

    # ------------------------------------------------------- telefondan yönetim
    def render_admin_page(self, nonce, csrf=""):
        """Yönetim paneli HTML'i (her yanıtta yeni CSP nonce'u → önbelleksiz)."""
        try:
            from backend.admin_page import render_admin_page
        except ImportError:
            from admin_page import render_admin_page
        brand = self.brand or {}
        data = _load_i18n()
        langs = [l for l in _LANG_NAMES if l in data] or ["tr"]
        en_a = (data.get("en") or {}).get("admin", {})
        strings = {l: {**en_a, **((data[l] or {}).get("admin", {}))} for l in langs}
        meta = [{"code": l, "name": _LANG_NAMES.get(l, l)} for l in langs]
        return render_admin_page(nonce=nonce, jam=str(brand.get("jamName") or "JamDeck"),
                                 theme=theme_css(brand), theme_light=theme_light_css(brand),
                                 lang=brand.get("language", "tr"), strings=strings, langs=meta, csrf=csrf)

    _ADMIN_RES_TTL = 2.0

    def admin_state(self, panel):
        """Telefon panelinin durumu: masaüstü anlık görüntüsü + sunucu tarafı oylama verisi.
        Sonuçlar 2 sn önbellekli (birkaç telefon saniyede bir sorsa da hesap tekrarlanmaz).
        Puan/sıralama GÖNDERİLMEZ — yalnız katılım sayıları."""
        desk, desk_ts, ver = panel.desk_state()
        now = time.time()
        cache = getattr(self, "_admin_res", None)
        if cache is None or now - cache[0] > self._ADMIN_RES_TTL:
            try:
                r = self.get_results()
            except Exception:
                r = {}
            per_game = {g["id"]: int(g.get("total_votes") or 0) for g in (r.get("games") or [])}
            groups = {n: {"label": str(c.get("label", n))[:40], "n": int((r.get("participants") or {}).get(n, 0))}
                      for n, c in (r.get("groups") or {}).items() if c.get("enabled", True)}
            cache = (now, {"perGame": per_game, "groups": groups,
                           "people": int(r.get("participants_total") or 0),
                           "ranked": len(r.get("games") or [])})
            self._admin_res = cache
        res = cache[1]
        stats = self.get_stats()
        live = desk.get("liveId") if isinstance(desk, dict) else None
        return {
            "ok": True, "ver": ver, "desk": desk,
            "deskAge": round(now - desk_ts, 1) if desk_ts else None,
            "voting": {"running": bool(self.running), "closed": bool(self.closed),
                       "active": stats.get("active", 0), "votes": stats.get("votesAccepted", 0),
                       "people": res["people"], "groups": res["groups"], "ranked": res["ranked"],
                       "liveVotes": res["perGame"].get(live, 0) if live else 0},
            "devices": panel.device_count(),
            "jam": str((self.brand or {}).get("jamName") or "JamDeck")[:120],
            "now": now,
        }

    def _roster(self, group):
        gcfg = self.config.get("groups", {}).get(group, {})
        return [str(n).strip() for n in (gcfg.get("names") or []) if str(n).strip()]

    def voter_name(self, group, voter):
        """İsimle girilmiş gruplarda voterId → listedeki isim (yoksa None)."""
        if not voter:
            return None
        claims = self.access.get("names", {}).get(group, {})
        roster = {norm_name(n): n for n in self._roster(group)}
        for key, voters in claims.items():
            if voter in voters:
                return roster.get(key) or key
        return None

    def release_all_names(self, group):
        """Prova sonrası / yeni etkinlik: grubun TÜM isim bağlarını temizle.
        Oylar silinmez (onlar için "Oylamayı Sıfırla")."""
        with self._lock:
            claims = self.access["names"].pop(group, {}) or {}
            voters = {v for lst in claims.values() for v in lst}
            authd = self.access["authorized"].get(group, [])
            self.access["authorized"][group] = [v for v in authd if v not in voters]
            self._state_ver += 1
            self._save_access()
        return {"ok": True, "released": len(voters)}

    def release_name(self, group, name):
        """Organizatör: ismi serbest bırak. O isimle giren cihaz(lar)ın yetkisi ve
        bu gruptaki oyları silinir; isim yeniden kullanılabilir (yanlış kişi
        aldıysa gerçek kişi kendi telefonuyla girer)."""
        key = norm_name(name)
        removed = False
        with self._lock:
            voters = self.access["names"].get(group, {}).pop(key, [])
            if voters:
                authd = self.access["authorized"].get(group, [])
                self.access["authorized"][group] = [v for v in authd if v not in voters]
                before = len(self.votes)
                self.votes = [v for v in self.votes
                              if not (v.get("group") == group and v.get("voter") in voters)]
                if len(self.votes) != before:
                    self._rebuild_index()
                    removed = True
                self._state_ver += 1
                self._save_access()
        if removed:
            # kilit DIŞINDA yaz: _save_votes kendi içinde _lock alır (iç içe → kilitlenme)
            self._save_votes()
        return {"ok": True, "released": len(voters)}

    def claim_access(self, group, voter, code=None, pin=None, name=None):
        """Gate entry for pin/codes/names groups. Returns {ok} or {ok:False, error}."""
        gcfg = self.config.get("groups", {}).get(group, {})
        access = gcfg.get("access", "open")
        if access == "open":
            return {"ok": True}
        if not voter:
            return {"ok": False, "error": "missing_voter"}
        with self._lock:
            authd = self.access["authorized"].setdefault(group, [])
            if access != "names" and voter in authd:
                return {"ok": True}  # idempotent
            if access == "pin":
                want = str(gcfg.get("pin", "") or "")
                got = str(pin or "")
                if not want or not secrets.compare_digest(got, want):
                    return {"ok": False, "error": "bad_pin"}
                limit = int(gcfg.get("limit", 0) or 0)
                if limit > 0 and len(authd) >= limit:
                    return {"ok": False, "error": "full"}
                authd.append(voter)
                self._save_access()
                return {"ok": True}
            if access == "names":
                if any(voter in lst for lst in self.access["names"].get(group, {}).values()):
                    return {"ok": True}  # bu cihaz zaten bir isim almış
                key = norm_name(name)
                if not key:
                    return {"ok": False, "error": "bad_name"}
                # aynı isim listede N kez varsa N cihaz girebilir
                seats = sum(1 for n in self._roster(group) if norm_name(n) == key)
                if seats == 0:
                    return {"ok": False, "error": "bad_name"}
                claims = self.access["names"].setdefault(group, {}).setdefault(key, [])
                if voter not in claims:
                    if len(claims) >= seats:
                        return {"ok": False, "error": "name_used"}
                    claims.append(voter)
                if voter not in authd:
                    authd.append(voter)
                self._state_ver += 1
                self._save_access()
                return {"ok": True}
            if access == "codes":
                got = str(code or "").strip().upper()
                if not got:
                    return {"ok": False, "error": "bad_code"}
                lst = self.access["codes"].setdefault(group, [])
                match = next((c for c in lst if c["code"] == got), None)
                if match is None:
                    return {"ok": False, "error": "bad_code"}
                if match.get("voter") and match["voter"] != voter:
                    return {"ok": False, "error": "code_used"}
                match["voter"] = voter
                match["ts"] = time.time()
                if voter not in authd:
                    authd.append(voter)
                self._save_access()
                return {"ok": True}
        return {"ok": False, "error": "bad_request"}

    def _create_handler(self):
        server = self
        class Handler(BaseHTTPRequestHandler):
            # Sürüm sızdırma yok (varsayılan "BaseHTTP/0.6 Python/3.x.y").
            server_version = "JamDeck"
            sys_version = ""
            # Soket zaman aşımı (slowloris): başlığını/gövdesini bitirmeyen bağlantı bir iş
            # parçacığını sonsuza dek tutuyordu (ThreadingMixIn → sınırsız iş parçacığı).
            # Oy/erişim istekleri ~200 bayt; 20 sn en yavaş mobil ağa bile bol pay.
            timeout = 20

            def log_message(self, format, *args):
                pass

            def send_response(self, code, message=None):
                server._record(code)   # canlı yük göstergesi
                super().send_response(code, message)

            def _send_json(self, data, status=200, etag=None, poll_ms=None):
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Expose-Headers", "ETag, X-Poll-Ms")
                if etag:
                    self.send_header("ETag", etag)
                if poll_ms:
                    self.send_header("X-Poll-Ms", str(poll_ms))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_304(self, etag, poll_ms=None):
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Expose-Headers", "ETag, X-Poll-Ms")
                if poll_ms:
                    self.send_header("X-Poll-Ms", str(poll_ms))
                self.send_header("Content-Length", "0")
                self.end_headers()

            def _page_headers(self, csp):
                """Sunucunun verdiği her HTML sayfası: sıkı CSP + çerçevelenemez + MIME
                koklama yok + bağlantıdaki token Referer ile sızmaz."""
                self.send_header("Content-Security-Policy", csp)
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")

            def _send_html(self, html_content, status=200):
                body = html_content.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self._page_headers(page_csp(html_content))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_page(self, raw, gz, csp):
                use_gz = "gzip" in (self.headers.get("Accept-Encoding") or "").lower()
                body = gz if use_gz else raw
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self._page_headers(csp)
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Vary", "Accept-Encoding")
                if use_gz:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_404(self, msg="404 Not Found"):
                body = msg.encode("utf-8")
                self.send_response(404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self):
                if urllib.parse.urlparse(self.path).path.startswith("/admin"):
                    self._send_404()   # admin yollarında CORS ön-uçuşu YOK
                    return
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()

            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path.rstrip("/")
                query = urllib.parse.parse_qs(parsed.query)

                if path == "/admin" or path.startswith("/admin/"):
                    self._admin_route("GET", path)
                    return

                if path == "" or path == "/":
                    self._send_html("""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Voting Server</title><style>body{background:#111;color:#eee;font-family:sans-serif;padding:2rem;max-width:600px;margin:auto}a{color:#00f2ff}li{margin:1rem 0}</style></head><body><h1>🎮 Oylama Sunucusu</h1><p>Bu sunucuya oy vermek için aşağıdaki bağlantıları kullanın:</p><ul><li><strong>Jüri:</strong> jüri bağlantısı</li><li><strong>Seyirci:</strong> seyirci bağlantısı</li><li><strong>Ekip:</strong> ekip bağlantısı</li></ul><p>Bağlantıları yöneticiden alın.</p></body></html>""")
                    return

                if path.startswith("/fonts/"):
                    try:
                        from backend.fonts import send_font
                    except ImportError:
                        from fonts import send_font
                    send_font(self, path)
                    return

                if path == "/brand/logo":
                    logo = server.brand_logo()
                    if not logo:
                        self._send_404()
                        return
                    mime, raw, _tag = logo
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    # adres özetle sürümlenir (?v=…) → uzun süre önbellekte kalabilir. SVG doğrudan
                    # açılırsa içindeki betik çalışmasın: kum havuzu + hiçbir kaynağa izin yok.
                    self.send_header("Cache-Control", "public, max-age=604800, immutable")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; sandbox")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                # Rol menüsü: "bu telefonla giriş yapıldı" işareti (menü kilit yerine bunu gösterir)
                if path == "/api/hub":
                    token = (query.get("t") or [""])[0]
                    voter = (query.get("voter") or [""])[0]
                    with server._lock:
                        hub = getattr(server, "hub_token", "") or ""
                    if not token or not hub or not hmac.compare_digest(token.encode("utf-8"), hub.encode("utf-8")):
                        self._send_json({"ok": False}, 403)
                        return
                    if not voter or not VOTER_ID_RE.fullmatch(voter):
                        self._send_json({"ok": False, "error": "bad_voter"}, 400)
                        return
                    self._send_json({"ok": True, "signed_in": server.hub_signed_in(voter)})
                    return

                # Tek QR: rol menüsü (jüri / seyirci / ekip) → seçilen grubun oy sayfası
                if path.startswith("/j/"):
                    token = path[3:]
                    with server._lock:
                        hub = getattr(server, "hub_token", "") or ""
                    if not token or not hub or not hmac.compare_digest(token.encode("utf-8"), hub.encode("utf-8")):
                        self._send_html(server.render_invalid_page(), status=404)
                        return
                    page, only = server.render_hub_page()
                    if page is not None:
                        self._send_html(page)
                    elif only:
                        self.send_response(302)
                        self.send_header("Location", "/v/" + only)
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Referrer-Policy", "no-referrer")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                    else:
                        self._send_html(server.render_invalid_page(), status=404)
                    return

                if path.startswith("/v/"):
                    token = path[3:]
                    with server._lock:
                        group = server.tokens.get(token)
                    if group is None:
                        self._send_html(server.render_invalid_page(), status=404)
                        return
                    self._send_page(*server.render_page("v", token, group))
                    return

                # Kod panosu: gruba paylaşılan tek link; kullanılan kodlar canlı düşer
                if path.startswith("/k/"):
                    token = path[3:]
                    with server._lock:
                        group = server.board_tokens.get(token)
                    if group is None:              # seçmen token'ı da 404 (eski /k/<seçmen>)
                        self._send_html(server.render_invalid_page(), status=404)
                        return
                    self._send_page(*server.render_page("k", token, group))
                    return

                if path == "/api/codes":
                    tokens = query.get("t", [])
                    with server._lock:
                        group = server.board_tokens.get(tokens[0]) if tokens else None
                    if group is None:                  # yalnız pano token'ı; seçmen token'ı 404
                        self._send_json({"ok": False}, 404)
                        return
                    grp_cfg = server.config.get("groups", {}).get(group, {})
                    access = grp_cfg.get("access", "open")
                    with server._lock:
                        codes = [{"code": c["code"], "claimed": bool(c.get("voter"))}
                                 for c in server.access["codes"].get(group, [])]
                    self._send_json({
                        "ok": True,
                        "label": grp_cfg.get("label", group),
                        "access": access,
                        "codes": codes if access == "codes" else [],
                    })
                    return

                if path == "/api/current":
                    tokens = query.get("t", [])
                    if not tokens:
                        self._send_json({"ok": False}, 403)
                        return
                    token = tokens[0]
                    with server._lock:
                        group = server.tokens.get(token)
                    if group is None:
                        self._send_json({"ok": False}, 403)
                        return
                    groups_config = server.config.get("groups", {})
                    grp_cfg = groups_config.get(group, {})
                    enabled = grp_cfg.get("enabled", True)
                    label = grp_cfg.get("label", group)
                    scale = server.config.get("scale", 10)
                    access = grp_cfg.get("access", "open")
                    voter = (query.get("voter") or [None])[0]
                    if voter and not VOTER_ID_RE.fullmatch(voter):
                        self._send_json({"ok": False, "error": "bad_voter"}, 400)
                        return
                    if voter:
                        server._seen[voter] = time.time()   # dinamik poll: aktif kişi sayacı
                        server._admit_open(group, voter)    # open+limit: ilk temasta koltuk rezerve et
                    pms = server._poll_ms()                  # bu yanıttaki önerilen poll aralığı
                    authed = server._is_authed(group, voter) if voter else (access == "open")
                    full = server._seat_full(group, voter) if voter else False
                    # ETag: durum değişmediyse (oylama sürerken) 304 → sunucu neredeyse sıfır iş yapar
                    etag = '"%d-%s-%d-%d"' % (server._state_ver, group, 1 if authed else 0, 1 if full else 0)
                    if self.headers.get("If-None-Match") == etag:
                        self._send_304(etag, poll_ms=pms)
                        return
                    game_data = None
                    with server._lock:
                        cg = server.current_game
                    nums = server.numbers
                    if cg:
                        game_data = {"id": cg["id"], "name": cg["name"]}
                        if cg.get("cover"):
                            game_data["cover"] = cg["cover"]
                        if cg["id"] in nums:
                            game_data["no"] = nums[cg["id"]]
                    cats = [{"id": c["id"], "label": c["label"]}
                            for c in server.config.get("categories", [])
                            if c.get("enabled", True)]
                    with server._lock:
                        teams = server.teams
                        games_list = [dict({"id": gid, "name": server.launched_games[gid]},
                                           **({"no": nums[gid]} if gid in nums else {}),
                                           **({"team": teams[gid]} if teams.get(gid) else {}))
                                      for gid in server.launched_order]
                    up = server.upcoming
                    upcoming = None
                    if up and not (cg and cg.get("id") == up.get("id")):
                        upcoming = {"id": up["id"], "name": up.get("name") or up["id"]}
                        if up["id"] in nums:
                            upcoming["no"] = nums[up["id"]]
                    self._send_json({
                        "ok": True,
                        "group": group,
                        "label": label,
                        "scale": scale,
                        "categories": cats,
                        "game": game_data,
                        "games": games_list,
                        "current": cg["id"] if cg else None,
                        "enabled": enabled,
                        "access": access,
                        "authed": authed,
                        "full": full,
                        "closed": bool(server.closed),
                        "upcoming": upcoming,
                    }, etag=etag, poll_ms=pms)
                    return

                if path == "/api/results":
                    tokens = query.get("t", [])
                    if not tokens or not server.admin_token or not hmac.compare_digest(
                            str(tokens[0]).encode("utf-8"), str(server.admin_token).encode("utf-8")):
                        self._send_json({"ok": False}, 403)
                        return
                    results = server.get_results()
                    self._send_json(results)
                    return

                self._send_404()

            # ------------------------------------------------ telefondan yönetim (/admin)
            # Güvenlik: panel kapalı/kilitli ya da yanlış token → düz 404 (varlığı sızmaz).
            # Oturum çerezi HttpOnly + SameSite=Strict + Path=/admin (+ https'te Secure);
            # API: çerez + X-JamDeck-Admin başlığı + Origin==Host (CSRF); CORS yok;
            # no-store / no-referrer / frame-ancestors 'none'; sayfa dış kaynak yüklemez.
            def _admin_ip(self):
                """Gerçek istemci IP'si. Sunucu yalnız 127.0.0.1'e bağlıdır; Tailscale Funnel
                vekili X-Forwarded-For'u SONA ekler → en sağdaki değer vekilin gördüğü IP'dir
                (istemcinin kendi yazdığı sahte XFF solda kalır). Doğrudan yerel bağlantıda
                XFF yoksa eş adresi."""
                peer = self.client_address[0] if self.client_address else "?"
                if peer in ("127.0.0.1", "::1", "localhost"):
                    xff = self.headers.get("X-Forwarded-For") or ""
                    parts = [p.strip() for p in xff.split(",") if p.strip()]
                    if parts:
                        return parts[-1][:64]
                return str(peer)[:64]

            def _admin_https(self):
                return ((self.headers.get("X-Forwarded-Proto") or "").strip().lower() == "https"
                        or bool(self.headers.get("Tailscale-Funnel-Request")))

            def _admin_cookie(self):
                """Tek jd_admin çerezi. Birden fazlaysa (aynı kökendeki/başka porttaki bir betiğin
                daha dar Path ile yerleştirdiği gölge çerez) hiçbiri kullanılmaz: hangisinin
                gerçek olduğu bilinemez."""
                vals = []
                for h in self.headers.get_all("Cookie") or []:
                    for part in h.split(";"):
                        k, _, v = part.strip().partition("=")
                        if k == "jd_admin":
                            vals.append(v.strip())
                return vals[0] if len(vals) == 1 else None

            def _admin_common_headers(self, ctype, length, csp):
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(length))
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.send_header("Pragma", "no-cache")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cross-Origin-Opener-Policy", "same-origin")
                self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                self.send_header("Content-Security-Policy", csp)

            def _admin_json(self, data, status=200, cookie=None):
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self._admin_common_headers("application/json; charset=utf-8", len(body),
                                           "default-src 'none'; frame-ancestors 'none'")
                if cookie:
                    self.send_header("Set-Cookie", cookie)
                self.end_headers()
                self.wfile.write(body)

            def _admin_cookie_hdr(self, sid, clear=False):
                c = "jd_admin=%s; Path=/admin; HttpOnly; SameSite=Strict" % ("" if clear else sid)
                if clear:
                    c += "; Max-Age=0"
                if self._admin_https():
                    c += "; Secure"
                return c

            def _admin_page(self, set_sid=None, csrf=""):
                nonce = secrets.token_urlsafe(16)
                body = server.render_admin_page(nonce, csrf).encode("utf-8")
                self.send_response(200)
                csp = ("default-src 'none'; script-src 'nonce-%s'; style-src 'self' 'unsafe-inline'; "
                       "font-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
                       "form-action 'none'; frame-ancestors 'none'" % nonce)
                self._admin_common_headers("text/html; charset=utf-8", len(body), csp)
                if set_sid:
                    self.send_header("Set-Cookie", self._admin_cookie_hdr(set_sid))
                self.end_headers()
                self.wfile.write(body)

            def _admin_same_origin(self):
                host = (self.headers.get("Host") or "").strip().lower()
                origin = (self.headers.get("Origin") or "").strip().lower()
                if not host or not origin or origin == "null":
                    return False
                try:
                    u = urllib.parse.urlparse(origin)
                except ValueError:
                    return False
                if u.scheme not in ("http", "https") or u.netloc != host or u.path not in ("", "/"):
                    return False
                if self._admin_https() and u.scheme != "https":
                    return False
                return True

            def _admin_read_body(self, limit=32 * 1024):
                try:
                    n = int(self.headers.get("Content-Length", 0))
                except (TypeError, ValueError):
                    return None
                if n <= 0 or n > limit:
                    return None
                ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if ctype != "application/json":
                    return None
                raw = getattr(self, "_admin_raw", None)
                if raw is None or len(raw) != n:
                    return None
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    return None
                return data if isinstance(data, dict) else None

            def _admin_drain(self, limit=32 * 1024, cap=256 * 1024):
                """POST gövdesini yanıttan ÖNCE oku: erken reddedilen (401/403/404) isteklerde
                okunmamış veri kalırsa Windows bağlantıyı RST ile koparır ve istemci yanıtı göremez.
                Sınırı aşan gövde atılır (en çok cap); daha büyüğünde bağlantı kapatılır."""
                self._admin_raw = None
                try:
                    n = int(self.headers.get("Content-Length", 0))
                except (TypeError, ValueError):
                    n = 0
                if n <= 0:
                    return
                if n > cap:
                    self.close_connection = True
                    return
                try:
                    raw = self.rfile.read(n)
                except OSError:
                    self.close_connection = True
                    return
                if n <= limit:
                    self._admin_raw = raw

            def _admin_route(self, method, path):
                if method == "POST":
                    self._admin_drain()
                panel = _ADMIN_PANEL
                if panel is None or not panel.enabled:
                    self._send_404()
                    return
                ip = self._admin_ip()
                sid = self._admin_cookie()
                sess = panel.session(sid) if sid else None
                if not panel.rate_ok(ip, sess):
                    self._admin_json({"ok": False, "error": "rate"}, 429)
                    return
                is_api = path == "/admin/api" or path.startswith("/admin/api/")

                # --- sayfa ---------------------------------------------------
                if method == "GET" and not is_api:
                    # Sayfa (ve içindeki CSRF değeri) yalnız üst düzey gezinmeye verilir. Aynı
                    # kökendeki bir betik (ör. oy sayfasında XSS) fetch('/admin/') ile çerezi
                    # taşıyan isteği atabilir ama Sec-Fetch-* başlıklarını taklit edemez →
                    # değeri okuyamaz → API'ye geçerli başlık koyamaz. (Sec-Fetch göndermeyen
                    # eski tarayıcılarda başlık yok sayılır: eski davranış.)
                    sf_mode = (self.headers.get("Sec-Fetch-Mode") or "").strip().lower()
                    sf_dest = (self.headers.get("Sec-Fetch-Dest") or "").strip().lower()
                    if (sf_mode and sf_mode != "navigate") or (sf_dest and sf_dest != "document"):
                        self._send_404()
                        return
                    if path in ("/admin", "/admin/"):
                        # token adresten silindikten sonra yenileme: yalnız geçerli çerezle
                        if sess is None:
                            self._send_404()
                            return
                        self._admin_page(csrf=sess.get("csrf"))
                        return
                    token = path[len("/admin/"):]
                    if "/" in token or not panel.check_token(token):
                        panel.audit_denied("page.token", ip)
                        self._send_404()
                        return
                    if sess is not None:          # zaten oturum var: yenisini açma
                        self._admin_page(csrf=sess.get("csrf"))
                        return
                    new_sid = panel.new_session(ip, self.headers.get("User-Agent") or "")
                    new_sess = panel.session(new_sid)
                    panel.audit("page.token", new_sess, ip, "session")
                    self._admin_page(set_sid=new_sid, csrf=(new_sess or {}).get("csrf"))
                    return

                # --- API: oturum yoksa düz 404 (panel kapalıyken verilen yanıtla aynı): oturumsuz
                # bir yabancı panelin AÇIK olduğunu 401/403 farkından çıkaramaz.
                if sess is None:
                    self._send_404()
                    return
                # --- API: CSRF denetimi --------------------------------------
                if not panel.csrf_ok(sess, self.headers.get("X-JamDeck-Admin") or ""):
                    self._admin_json({"ok": False, "error": "forbidden"}, 403)
                    return
                sfs = (self.headers.get("Sec-Fetch-Site") or "").lower()
                if sfs and sfs not in ("same-origin", "none"):
                    self._admin_json({"ok": False, "error": "forbidden"}, 403)
                    return
                if method == "POST" and not self._admin_same_origin():
                    self._admin_json({"ok": False, "error": "forbidden"}, 403)
                    return

                if method == "GET" and path == "/admin/api/state":
                    if not sess["authed"]:
                        # onaysız: yalnız kendi eşleştirme durumu (kod bu oturumun kendi kodu)
                        self._admin_json(dict({"ok": False, "error": "pair"}, **panel.pair_status(sess)), 401)
                        return
                    self._admin_json(server.admin_state(panel))
                    return

                if method != "POST":
                    self._send_404()
                    return
                data = self._admin_read_body()
                if data is None:
                    self._admin_json({"ok": False, "error": "bad_request"}, 400)
                    return

                if path == "/admin/api/pair":
                    # bağlanma isteği: kod + yalnız bu yanıtta dönen istek anahtarı
                    res = panel.request_pair(sid, ip)
                    status = 200 if res.get("ok") else (429 if res.get("error") in ("cooldown", "busy") else 409)
                    self._admin_json(res, status)
                    return
                if path == "/admin/api/claim":
                    # masaüstünde onaylanan isteği sahiplen: anahtar doğruysa oturum kimliği döner
                    res = panel.claim(sid, data.get("key"), ip)
                    new_sid = res.pop("sid", None)
                    self._admin_json(res, 200 if res.get("ok") else 409,
                                     cookie=self._admin_cookie_hdr(new_sid) if new_sid else None)
                    return
                if path == "/admin/api/logout":
                    panel.audit("auth.logout", sess, ip, "ok")
                    panel.drop(sid)
                    self._admin_json({"ok": True}, cookie=self._admin_cookie_hdr("", clear=True))
                    return
                if path == "/admin/api/cmd":
                    if not sess["authed"]:
                        self._admin_json({"ok": False, "error": "pair"}, 401)
                        return
                    action = data.get("action")
                    args = data.get("args") or {}
                    execu = getattr(panel, "executor", None)
                    if not isinstance(action, str) or not isinstance(args, dict) or execu is None:
                        self._admin_json({"ok": False, "error": "bad_request"}, 400)
                        return
                    try:
                        res = execu(action, args, sess, ip)
                    except Exception:
                        res = {"ok": False, "error": "internal"}
                    if not isinstance(res, dict):
                        res = {"ok": False, "error": "internal"}
                    code = res.pop("_status", 200 if res.get("ok") else 409)
                    if res.get("ok"):
                        res["state"] = server.admin_state(panel)
                    self._admin_json(res, code)
                    return
                self._send_404()

            def _read_json(self):
                """Gövdeyi güvenle oku: boyut sınırı, UTF-8 ve nesne (dict) zorunlu.
                Her türlü bozuklukta json.JSONDecodeError → çağıran 400 döner
                (eskiden liste/dev gövde/bozuk UTF-8 handler'ı çökertiyordu)."""
                try:
                    content_length = int(self.headers.get("Content-Length", 0))
                except (TypeError, ValueError):
                    raise json.JSONDecodeError("bad length", "", 0)
                if content_length <= 0 or content_length > MAX_BODY:
                    raise json.JSONDecodeError("bad length", "", 0)
                try:
                    raw = self.rfile.read(content_length)
                except OSError:              # soket zaman aşımı (yavaş gövde) / kopma
                    self.close_connection = True
                    raise json.JSONDecodeError("read timeout", "", 0)
                try:
                    data = json.loads(raw.decode("utf-8"))
                except UnicodeDecodeError:
                    raise json.JSONDecodeError("bad utf-8", "", 0)
                except RecursionError:       # 16 KB'lık "[[[[…" → işleyici yanıtsız çöküyordu
                    raise json.JSONDecodeError("too deep", "", 0)
                if not isinstance(data, dict):
                    raise json.JSONDecodeError("not an object", "", 0)
                for k in ("t", "voter", "game_id", "code", "pin"):
                    v = data.get(k)
                    if v is not None and (not isinstance(v, (str, int)) or len(str(v)) > MAX_ID_LEN):
                        raise json.JSONDecodeError("bad field", "", 0)
                v = data.get("voter")
                if v is not None and not VOTER_ID_RE.fullmatch(str(v)):
                    raise json.JSONDecodeError("bad voter", "", 0)
                return data

            def _client_ip(self):
                return self.client_address[0] if self.client_address else "?"

            def do_POST(self):
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path.rstrip("/")

                if path == "/admin" or path.startswith("/admin/"):
                    self._admin_route("POST", path)
                    return

                if path == "/api/access":
                    try:
                        data = self._read_json()
                    except json.JSONDecodeError:
                        self._send_json({"ok": False, "error": "invalid json"}, 400)
                        return
                    # rate limit: voterId başına (funnel arkasında herkes tek IP
                    # görünür → IP işe yaramaz; voterId her modda gerçek kimlik).
                    # voterId yoksa IP'ye düş (savunma amaçlı yedek).
                    if not server._rate_ok(data.get("voter") or self._client_ip()):
                        self._send_json({"ok": False, "error": "rate"}, 429)
                        return
                    token = data.get("t")
                    with server._lock:
                        group = server.tokens.get(token) if token else None
                    if group is None:
                        self._send_json({"ok": False, "error": "invalid token"}, 403)
                        return
                    grp_cfg = server.config.get("groups", {}).get(group, {})
                    if not grp_cfg.get("enabled", True):
                        self._send_json({"ok": False, "error": "group disabled"}, 403)
                        return
                    ip = self._admin_ip()            # funnel arkasında gerçek istemci (XFF en sağ)
                    wait = server._access_wait(ip)
                    if wait:
                        self._send_json({"ok": False, "error": "rate", "wait": wait}, 429)
                        return
                    res = server.claim_access(group, data.get("voter"),
                                              code=data.get("code"), pin=data.get("pin"),
                                              name=data.get("name"))
                    if not res.get("ok") and res.get("error") in _ACCESS_FAIL_ERRORS:
                        server._access_failed(ip)
                    # 200 even for ok:false — a mistyped code/PIN is normal voter
                    # flow, not an HTTP error (the body carries ok/error). Avoids
                    # console-error noise on the phone.
                    self._send_json(res)
                    return

                if path == "/api/vote":
                    try:
                        data = self._read_json()
                    except json.JSONDecodeError:
                        self._send_json({"ok": False, "error": "invalid json"}, 400)
                        return
                    # rate limit: voterId başına (funnel = tek IP; voterId gerçek
                    # kimlik). Tek-oy garantisi ZATEN upsert'te (grup,oyun,voter);
                    # bu yalnız tek cihazın istek selini/botu yavaşlatır.
                    if not server._rate_ok(data.get("voter") or self._client_ip()):
                        self._send_json({"ok": False, "error": "rate"}, 429)
                        return
                    token = data.get("t")
                    if not token:
                        self._send_json({"ok": False, "error": "missing token"}, 400)
                        return
                    with server._lock:
                        group = server.tokens.get(token)
                    if group is None:
                        self._send_json({"ok": False, "error": "invalid token"}, 403)
                        return
                    groups_config = server.config.get("groups", {})
                    grp_cfg = groups_config.get(group, {})
                    if not grp_cfg.get("enabled", True):
                        self._send_json({"ok": False, "error": "group disabled"}, 403)
                        return
                    # sonuçlandırıldı: oylama kapalı → sıralama tören sırasında değişmez
                    if server.closed:
                        self._send_json({"ok": False, "error": "closed"}, 409)
                        return
                    game_id = data.get("game_id")
                    scores = data.get("scores")
                    voter = data.get("voter")
                    if not game_id or not voter or not isinstance(scores, dict) or not scores:
                        self._send_json({"ok": False, "error": "missing fields"}, 400)
                        return
                    # open-access capacity: auto-reserve a seat on first contact
                    # (a direct POST without a prior /api/current still gets gated)
                    if not server._admit_open(group, voter):
                        self._send_json({"ok": False, "error": "full"}, 403)
                        return
                    # Faz 2 gate: pin/codes groups require prior /api/access authorization
                    if not server._is_authed(group, voter):
                        self._send_json({"ok": False, "error": "need_access"}, 403)
                        return
                    # capacity (pin): reject a brand-new voter once seats are full
                    if server._seat_full(group, voter):
                        self._send_json({"ok": False, "error": "full"}, 403)
                        return
                    scale = server.config.get("scale", 10)
                    valid_cats = {c["id"] for c in server.config.get("categories", [])
                                  if c.get("enabled", True)}
                    clean = {}
                    for cid, sc in scores.items():
                        if cid not in valid_cats:
                            continue
                        try:
                            sc = int(sc)
                        except (TypeError, ValueError, OverflowError):   # Infinity → çöküyordu
                            self._send_json({"ok": False, "error": "invalid score"}, 400)
                            return
                        if not (1 <= sc <= scale):
                            self._send_json({"ok": False, "error": "invalid score"}, 400)
                            return
                        clean[cid] = sc
                    if not clean:
                        self._send_json({"ok": False, "error": "no valid scores"}, 400)
                        return
                    with server._lock:
                        launched = dict(server.launched_games)
                    if game_id not in launched:
                        self._send_json({"ok": False, "error": "unknown_game"}, 409)
                        return
                    game_name = launched[game_id]
                    with server._lock:
                        # upsert by (group, game_id, voter) — O(1) index ile
                        key = (group, game_id, voter)
                        found = server._vote_index.get(key)
                        if found is not None and found < len(server.votes) \
                                and server.votes[found].get("voter") == voter:
                            server.votes[found]["scores"] = clean
                            server.votes[found]["ts"] = time.time()
                        else:
                            server._vote_index[key] = len(server.votes)
                            server.votes.append({
                                "group": group,
                                "game_id": game_id,
                                "game_name": game_name,
                                "scores": clean,
                                "voter": voter,
                                "ts": time.time()
                            })
                        server._dirty = True   # diske yazma flusher thread'e bırakılır
                        server._votes_total += 1
                    self._send_json({"ok": True})
                    return

                self._send_404()

        return Handler
