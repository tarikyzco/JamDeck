"""itch.io DIŞINDA barındırılan oyun dosyalarını indir (Google Drive, MediaFire, Yandex Disk, Dropbox, Mega).

Neden: jam'lerde ekiplerin bir kısmı dosyayı itch.io'ya yüklemez; sayfaya "Drive linki" koyar. itch-dl
bunları indiremez → klasör boş kalır ve organizatör elle uğraşmak zorunda kalır. Bu modül, dosyası
inmemiş bir oyunun sayfasındaki bağlantıları bulur ve dosyaları oyunun `files/` klasörüne indirir;
sonrası (arşiv açma/düzenleme) normal zincirdir.

Güvenlik sınırları:
  * yalnız https ve yalnız bilinen dosya barındırıcıları (aşağıdaki liste); rastgele siteler izlenmez,
  * kısaltılmış bağlantı yalnız bilinen kısaltıcılardan ve yalnız bilinen bir barındırıcıya çıkıyorsa,
  * oyun başına boyut/dosya sayısı tavanı, boş disk denetimi,
  * dosya adları temizlenir, hedef her zaman oyunun kendi `files/` klasörünün içidir,
  * hiçbir şey çalıştırılmaz; HTML hata sayfası dosya diye kaydedilmez.
"""
import base64
import json
import os
import re
import struct
import urllib.parse

try:
    from backend import organize as ORG
except ImportError:                                   # pragma: no cover
    import organize as ORG

MAX_GAME_BYTES = 6 * 1024 ** 3          # oyun başına tavan
MAX_FILES = 1500                        # Drive klasöründe dosya tavanı
MAX_LINKS = 4                           # oyun başına denenecek bağlantı
TIMEOUT = (15, 60)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JamDeck"}
SHORTENERS = {"bit.ly", "tinyurl.com", "kisa.link", "cutt.ly", "t.co", "is.gd", "goo.gl",
              "rebrand.ly", "shorturl.at", "t.ly", "tiny.cc", "bl.ink"}


class ExternalError(Exception):
    """code: unsupported | not_found | private | quota | too_big | no_space | network | cancelled | html"""

    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


# ---------------------------------------------------------------- bağlantı tanıma

def _host(url):
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def classify_url(url):
    """Döner: (tür, kimlik) ya da None. tür: gdrive_file|gdrive_folder|mediafire|yandex|dropbox|mega."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    sp = urllib.parse.urlsplit(url)
    if sp.scheme != "https":
        return None
    h, path, q = (sp.hostname or "").lower(), sp.path, urllib.parse.parse_qs(sp.query)
    if h in ("drive.google.com", "docs.google.com", "drive.usercontent.google.com"):
        m = re.search(r"/folders/([\w-]{10,})", path)
        if m:
            return ("gdrive_folder", m.group(1))
        m = re.search(r"/file/d/([\w-]{10,})", path)
        if m:
            return ("gdrive_file", m.group(1))
        if q.get("id") and re.fullmatch(r"[\w-]{10,}", q["id"][0]):
            return ("gdrive_folder" if "folderview" in path else "gdrive_file", q["id"][0])
        return None
    if h in ("mediafire.com", "www.mediafire.com"):
        return ("mediafire", url) if re.match(r"/(file|file_premium|download)/", path) or path.startswith("/?") or q else None
    if h in ("yadi.sk", "disk.yandex.com", "disk.yandex.ru", "disk.yandex.com.tr", "disk.yandex.by",
             "disk.yandex.kz", "disk.yandex.ua", "disk.360.yandex.ru", "disk.360.yandex.com"):
        return ("yandex", url)
    if h in ("dropbox.com", "www.dropbox.com"):
        return ("dropbox", url) if re.match(r"/(s|scl|sh)/", path) else None
    if h in ("mega.nz", "mega.co.nz"):
        m = re.match(r"/file/([\w-]+)$", path)
        if m and sp.fragment:
            return ("mega", (m.group(1), sp.fragment))
        m = re.match(r"!([\w-]+)!([\w-]+)$", sp.fragment or "")
        if m:
            return ("mega", (m.group(1), m.group(2)))
        return None
    return None


_URL_RE = re.compile(r"https://[^\s\"'<>)\]]+")


def page_links(html):
    """Oyun sayfasının AÇIKLAMA ve indirme bölümündeki bağlantılar (yorumlar/alt bilgi hariç), sırayla."""
    out = []
    try:
        from lxml import html as LH
        doc = LH.fromstring(html)
        nodes = doc.xpath("//div[contains(concat(' ',normalize-space(@class),' '),' formatted_description ')]"
                          " | //div[contains(concat(' ',normalize-space(@class),' '),' uploads ')]"
                          " | //div[contains(concat(' ',normalize-space(@class),' '),' upload_list_widget ')]")
        for n in nodes:
            out.extend(n.xpath(".//a/@href"))
            out.extend(_URL_RE.findall(n.text_content() or ""))
    except Exception:
        pass
    seen, res = set(), []
    for u in out:
        u = (u or "").strip().rstrip(".,;")
        if u and u not in seen:
            seen.add(u)
            res.append(u)
    return res


def resolve_short(session, url, hops=5):
    """Bilinen kısaltıcıyı izle; bilinen bir barındırıcıya çıkıyorsa o adresi döndür, değilse None."""
    for _ in range(hops):
        if classify_url(url):
            return url
        if _host(url) not in SHORTENERS or not url.startswith("https://"):
            return None
        try:
            r = session.get(url, allow_redirects=False, timeout=TIMEOUT, headers=UA, stream=True)
            loc = r.headers.get("Location")
            r.close()
        except Exception:
            return None
        if not loc:
            return None
        url = urllib.parse.urljoin(url, loc)
    return url if classify_url(url) else None


def candidate_links(session, meta, page_html=None):
    """Denenecek bağlantılar: önce itch'in 'External' yüklemeleri, sonra açıklamadaki bağlantılar."""
    raw = [u for u in ((meta or {}).get("external_downloads") or []) if isinstance(u, str)]
    raw += page_links(page_html) if page_html else []
    out = []
    for u in raw:
        if classify_url(u):
            good = u
        elif _host(u) in SHORTENERS:
            good = resolve_short(session, u)
        else:
            good = None
        if good and good not in out:
            out.append(good)
    return out[:MAX_LINKS]


# ---------------------------------------------------------------- indirme çekirdeği

def _cd_filename(resp):
    cd = resp.headers.get("Content-Disposition") or ""
    m = re.search(r"filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)", cd)
    if m:
        return urllib.parse.unquote(m.group(1))
    m = re.search(r'filename\s*=\s*"([^"]*)"', cd) or re.search(r"filename\s*=\s*([^;]+)", cd)
    if m:
        name = m.group(1).strip()
        try:                                    # sunucular UTF-8'i latin-1 diye yollar
            return name.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return name
    return ""


def safe_rel(name, fallback="download"):
    """Göreli dosya yolu → güvenli parçalar ('..', sürücü, ayraç yok)."""
    parts = [ORG._safe_component(p) for p in re.split(r"[\\/]+", name or "") if p not in ("", ".", "..")]
    parts = [p for p in parts if p]
    return parts or [fallback]


class _Budget:
    def __init__(self, dest_root, cancel, progress):
        self.left, self.files, self.cancel, self.progress = MAX_GAME_BYTES, 0, cancel, progress
        self.dest_root, self.written = dest_root, []

    def check_space(self, need):
        if need and need > self.left:
            raise ExternalError("too_big", str(need))
        free = ORG._free_bytes(self.dest_root)
        if free is not None and need and free < need + 512 * 1024 ** 2:
            raise ExternalError("no_space", str(need))


def _is_html(resp):
    return (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower() in ("text/html", "application/xhtml+xml")


def save_stream(resp, dest_dir, rel_name, budget, transform=None, expect_size=None):
    """Yanıt gövdesini dest_dir/rel_name'e yaz (önce .part, bitince yeniden adlandır).
    Boyut tutmazsa / iptal / tavan → yarım dosya silinir ve ExternalError."""
    if resp.status_code == 404:
        raise ExternalError("not_found")
    if resp.status_code in (401, 403):
        raise ExternalError("private")
    if resp.status_code >= 400:
        raise ExternalError("network", str(resp.status_code))
    if _is_html(resp) and not rel_name.lower().endswith((".html", ".htm")):
        raise ExternalError("html")                    # hata/onay sayfası, dosya değil
    total = expect_size
    if total is None and not resp.headers.get("Content-Encoding"):
        try:
            total = int(resp.headers.get("Content-Length") or 0) or None
        except ValueError:
            total = None
    budget.check_space(total or 0)
    budget.files += 1
    if budget.files > MAX_FILES:
        raise ExternalError("too_big", "files")
    parts = safe_rel(rel_name)
    path = os.path.join(dest_dir, *parts)
    if not os.path.abspath(path).startswith(os.path.abspath(dest_dir) + os.sep):
        raise ExternalError("unsupported", "path")
    os.makedirs(ORG.lp(os.path.dirname(path)), exist_ok=True)
    part = path + ".part"
    got = 0
    try:
        with open(ORG.lp(part), "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if budget.cancel():
                    raise ExternalError("cancelled")
                if not chunk:
                    continue
                got += len(chunk)
                if got > budget.left:
                    raise ExternalError("too_big")
                f.write(transform(chunk) if transform else chunk)
                budget.progress(os.path.basename(path), got, total)
        if total is not None and got != total:
            raise ExternalError("network", f"incomplete {got}/{total}")
        if got == 0:
            raise ExternalError("not_found", "empty")
        os.replace(ORG.lp(part), ORG.lp(path))
    except ExternalError:
        _rm(part)
        raise
    except Exception as e:                             # bağlantı koptu vb.
        _rm(part)
        raise ExternalError("network", repr(e)[:160])
    finally:
        resp.close()
    budget.left -= got
    budget.written.append(path)
    return path


def _rm(path):
    try:
        os.remove(ORG.lp(path))
    except OSError:
        pass


def _get(session, url, **kw):
    try:
        return session.get(url, timeout=TIMEOUT, headers=UA, **kw)
    except Exception as e:
        raise ExternalError("network", repr(e)[:160])


# ---------------------------------------------------------------- Google Drive

GDRIVE_DL = "https://drive.usercontent.google.com/download"
GDRIVE_FOLDER = "https://drive.google.com/embeddedfolderview"


def gdrive_confirm_form(html):
    """Büyük dosyalardaki 'virüs taraması yapılamadı' onay sayfası → (action, params) ya da None."""
    try:
        from lxml import html as LH
        doc = LH.fromstring(html)
        forms = doc.xpath("//form[@id='download-form']") or doc.xpath("//form[contains(@action,'download')]")
        if not forms:
            return None
        f = forms[0]
        params = {i.get("name"): i.get("value") or "" for i in f.xpath(".//input[@name]")}
        return (f.get("action") or GDRIVE_DL), params
    except Exception:
        return None


def _gdrive_html_error(text):
    low = (text or "").lower()
    if "quota" in low or "too many users" in low or "çok fazla kullanıcı" in low:
        return "quota"
    if "sign in" in low or "accounts.google.com" in low or "access denied" in low or "you need access" in low:
        return "private"
    return "html"


def gdrive_file(session, file_id, dest_dir, budget, name_hint=""):
    r = _get(session, GDRIVE_DL, params={"id": file_id, "export": "download", "confirm": "t"}, stream=True)
    if r.status_code < 400 and _is_html(r):
        text = r.text
        r.close()
        form = gdrive_confirm_form(text)
        if not form:
            raise ExternalError(_gdrive_html_error(text))
        action, params = form
        if _host(action) not in ("drive.usercontent.google.com", "drive.google.com", "docs.google.com"):
            raise ExternalError("html")
        r = _get(session, action, params=params, stream=True)
        if r.status_code < 400 and _is_html(r):
            text = r.text
            r.close()
            raise ExternalError(_gdrive_html_error(text))
    name = name_hint or _cd_filename(r) or file_id
    return save_stream(r, dest_dir, name, budget)


def gdrive_folder_entries(html):
    """embeddedfolderview HTML → [(tür 'file'|'folder', kimlik, ad)] (Docs/Sheets gibi türler atlanır)."""
    out = []
    try:
        from lxml import html as LH
        doc = LH.fromstring(html)
        for e in doc.xpath("//div[contains(@class,'flip-entry')][starts-with(@id,'entry-')]"):
            eid = e.get("id")[len("entry-"):]
            href = (e.xpath(".//a/@href") or [""])[0]
            title = "".join(e.xpath(".//div[contains(@class,'flip-entry-title')]//text()")).strip()
            if "/folders/" in href:
                out.append(("folder", eid, title))
            elif "/file/d/" in href or "uc?" in href or "open?id=" in href:
                out.append(("file", eid, title))
    except Exception:
        pass
    return out


def gdrive_folder(session, folder_id, dest_dir, budget, prefix="", depth=0):
    if depth > 6:
        return
    r = _get(session, GDRIVE_FOLDER, params={"id": folder_id})
    if r.status_code == 404:
        raise ExternalError("not_found")
    if r.status_code >= 400:
        raise ExternalError("private" if r.status_code in (401, 403) else "network", str(r.status_code))
    entries = gdrive_folder_entries(r.text)
    if not entries and depth == 0:
        raise ExternalError(_gdrive_html_error(r.text) if "flip-entry" not in r.text else "not_found", "empty folder")
    for kind, eid, title in entries:
        if budget.cancel():
            raise ExternalError("cancelled")
        rel = (prefix + "/" if prefix else "") + (title or eid)
        if kind == "folder":
            gdrive_folder(session, eid, dest_dir, budget, rel, depth + 1)
        else:
            gdrive_file(session, eid, dest_dir, budget, name_hint=rel)


# ---------------------------------------------------------------- MediaFire / Yandex / Dropbox

def mediafire_direct(html):
    """İndirme sayfası → doğrudan adres (yeni sayfalarda base64 'data-scrambled-url')."""
    try:
        from lxml import html as LH
        doc = LH.fromstring(html)
        for a in doc.xpath("//a[@id='downloadButton']") + doc.xpath("//a[contains(@class,'popsok')]"):
            scr = a.get("data-scrambled-url")
            if scr:
                try:
                    u = base64.b64decode(scr).decode("utf-8")
                except Exception:
                    u = ""
                if u.startswith("https://"):
                    return u
            href = a.get("href") or ""
            if href.startswith("https://") and "mediafire.com" in _host(href) and _host(href) != "www.mediafire.com":
                return href
    except Exception:
        pass
    m = re.search(r"https://download\d*\.mediafire\.com/[^\s\"'<>]+", html or "")
    return m.group(0) if m else None


def mediafire(session, url, dest_dir, budget):
    r = _get(session, url)
    if r.status_code == 404:
        raise ExternalError("not_found")
    direct = mediafire_direct(r.text)
    if not direct or not _host(direct).endswith("mediafire.com"):
        raise ExternalError("not_found" if "error.php" in r.url or "Invalid or Deleted" in r.text else "html")
    r2 = _get(session, direct, stream=True)
    name = _cd_filename(r2) or urllib.parse.unquote(urllib.parse.urlsplit(direct).path.rsplit("/", 1)[-1])
    return save_stream(r2, dest_dir, name, budget)


YANDEX_API = "https://cloud-api.yandex.net/v1/disk/public/resources/download"


def yandex(session, url, dest_dir, budget):
    r = _get(session, YANDEX_API, params={"public_key": url})
    if r.status_code == 404:
        raise ExternalError("not_found")
    try:
        href = r.json().get("href")
    except Exception:
        href = None
    if r.status_code >= 400 or not href or not href.startswith("https://"):
        raise ExternalError("private" if r.status_code in (401, 403) else "network", str(r.status_code))
    r2 = _get(session, href, stream=True)
    name = _cd_filename(r2) or urllib.parse.parse_qs(urllib.parse.urlsplit(href).query).get("filename", ["yandex-disk.zip"])[0]
    return save_stream(r2, dest_dir, name, budget)


def dropbox(session, url, dest_dir, budget):
    sp = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(sp.query) if k != "dl"] + [("dl", "1")]
    r = _get(session, urllib.parse.urlunsplit(sp._replace(query=urllib.parse.urlencode(q))), stream=True)
    name = _cd_filename(r) or urllib.parse.unquote(sp.path.rsplit("/", 1)[-1]) or "dropbox-download"
    return save_stream(r, dest_dir, name, budget)


# ---------------------------------------------------------------- Mega (tek dosya)

MEGA_API = "https://g.api.mega.co.nz/cs"


def _b64u(s):
    s = s.replace("-", "+").replace("_", "/")
    return base64.b64decode(s + "=" * (-len(s) % 4))


def mega_keys(key_b64):
    """Bağlantıdaki anahtar → (AES anahtarı 16 bayt, CTR başlangıç sayacı 16 bayt)."""
    raw = _b64u(key_b64)
    if len(raw) != 32:
        raise ExternalError("unsupported", "mega key")
    a = struct.unpack(">8I", raw)
    key = struct.pack(">4I", a[0] ^ a[4], a[1] ^ a[5], a[2] ^ a[6], a[3] ^ a[7])
    return key, struct.pack(">2I", a[4], a[5]) + b"\0" * 8


def mega_name(attr_b64, key):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    d = Cipher(algorithms.AES(key), modes.CBC(b"\0" * 16)).decryptor()
    raw = _b64u(attr_b64)
    raw += b"\0" * (-len(raw) % 16)
    txt = (d.update(raw) + d.finalize()).rstrip(b"\0")
    if not txt.startswith(b"MEGA"):
        return ""
    try:
        return str(json.loads(txt[4:].decode("utf-8", "replace")).get("n") or "")
    except ValueError:
        return ""


def mega(session, ident, dest_dir, budget):
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError:
        raise ExternalError("unsupported", "mega")
    handle, key_b64 = ident
    key, ctr = mega_keys(key_b64)
    try:
        r = session.post(MEGA_API, params={"id": "1"}, json=[{"a": "g", "g": 1, "ssl": 2, "p": handle}],
                         timeout=TIMEOUT, headers=UA)
        data = r.json()
    except Exception as e:
        raise ExternalError("network", repr(e)[:160])
    info = data[0] if isinstance(data, list) and data else data
    if isinstance(info, int) or not isinstance(info, dict) or not info.get("g"):
        raise ExternalError({-9: "not_found", -16: "not_found", -17: "quota", -11: "private"}.get(info if isinstance(info, int) else 0, "not_found"), str(info)[:60])
    if not str(info["g"]).startswith("https://"):
        raise ExternalError("unsupported", "mega url")
    name = mega_name(info.get("at") or "", key) or handle
    dec = Cipher(algorithms.AES(key), modes.CTR(ctr)).decryptor()
    r2 = _get(session, info["g"], stream=True)
    if r2.status_code == 509:
        r2.close()
        raise ExternalError("quota")
    return save_stream(r2, dest_dir, name, budget, transform=dec.update, expect_size=int(info.get("s") or 0) or None)


# ---------------------------------------------------------------- tek oyun

def fetch_url(session, url, dest_dir, budget):
    kind = classify_url(url)
    if not kind:
        raise ExternalError("unsupported", _host(url))
    typ, ident = kind
    if typ == "gdrive_file":
        gdrive_file(session, ident, dest_dir, budget)
    elif typ == "gdrive_folder":
        gdrive_folder(session, ident, dest_dir, budget)
    elif typ == "mediafire":
        mediafire(session, ident, dest_dir, budget)
    elif typ == "yandex":
        yandex(session, ident, dest_dir, budget)
    elif typ == "dropbox":
        dropbox(session, ident, dest_dir, budget)
    elif typ == "mega":
        mega(session, ident, dest_dir, budget)


def fetch_game(session, game_dir, meta, page_html=None, cancel=None, progress=None, log=None):
    """Dosyası inmemiş bir oyun için dış bağlantıları dene; ilk başarılı bağlantıda dur.
    Döner: {ok, files:[yol], url, tried:[(url, code)]}. Başarısız bağlantının yarım dosyaları silinir."""
    cancel = cancel or (lambda: False)
    progress = progress or (lambda *a: None)
    log = log or (lambda lvl, line: None)
    dest = os.path.join(game_dir, "files")
    tried = []
    for url in candidate_links(session, meta, page_html):
        budget = _Budget(game_dir, cancel, progress)
        try:
            fetch_url(session, url, dest, budget)
            if budget.written:
                return {"ok": True, "files": budget.written, "url": url, "tried": tried}
            tried.append((url, "not_found"))
        except ExternalError as e:
            for p in budget.written:                    # yarım klasör indirmesi: bıraktıklarını temizle
                _rm(p)
            tried.append((url, e.code))
            log("warning", f"External download failed ({e.code}): {_host(url)}")
            if e.code == "cancelled":
                break
    return {"ok": False, "files": [], "url": None, "tried": tried}
