"""Oyun çıkarma / düzenleme / sınıflandırma hattı (JamDeck).

itch-dl indirmesi:  <gamesDir>/<geliştirici>/<oyun>/{metadata.json, cover.*, site.html, files/<yükleme>}
Bu modül o ağacı oynanır hale getirir ve her oyunu sınıflandırır. api.py yalnız çağırır.

TEMEL SÖZLEŞME (veri kaybı olayından sonra — "unbunny"/"UnBunny" çakışması oyunu siliyordu):
  * OYUN İÇERİĞİ ASLA SİLİNMEZ. Silinebilenler yalnız:
      - çıkarması DOĞRULANMIŞ arşivin kendisi (tüm üyeler yazıldı, reddedilen üye yok),
      - oyun kökündeki __MACOSX ve itch sayfa kopyası site.html, boş files/,
      - kendi geçici çıkarma dizinlerimiz (kaynağı olan arşiv hâlâ yerindeyken),
      - içeriği hedefte BİREBİR (bayt bayt) bulunan çıkarma kopyası,
      - kendi .broken işaretimiz.
  * Her çıkarma önce boş bir "staging" dizinine yapılır, sonra ÜZERİNE YAZMADAN hedefe taşınır.
    Ad çakışırsa (büyük/küçük harf duyarsız — Windows) içerik ayrı klasörde kalır.
  * Düzleştirme (tek sarmalayıcı klasörü yukarı alma) önce çakışma denetler; taşıma ortasında
    hata olursa geri alınır. Hiçbir taşıma hatası yutulmaz: rapora yazılır, klasör olduğu gibi kalır.
  * Yeniden çalıştırılabilir: ikinci çalıştırma hiçbir şeyi değiştirmez/silmez.

Sınıflandırma (scan): platform windows|web|vr|jar|love|linux|mac|android|none,
problem None|no_exe|extract_failed|download_failed|web_incomplete|empty|runtime_missing|unsupported_platform.
"""
import filecmp
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile
from html.parser import HTMLParser
from urllib.parse import unquote

ARCHIVE_EXTS = (".zip", ".rar", ".7z", ".tar.gz", ".tgz", ".tar", ".tar.bz2", ".tar.xz")
_TAR_EXTS = (".tar.gz", ".tgz", ".tar", ".tar.bz2", ".tar.xz")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

BANNED_EXES = {
    "UnityCrashHandler64.exe", "UnityCrashHandler.exe", "UnityCrashHandler32.exe",
    "Uninstall.exe", "unins000.exe", "unins001.exe", "dxwebsetup.exe",
    "createdump.exe", "adb.exe", "python.exe", "pythonw.exe",
    "vc_redist.x64.exe", "vc_redist.x86.exe", "vcredist_x64.exe", "vcredist_x86.exe",
    "UE4PrereqSetup_x64.exe", "UEPrereqSetup_x64.exe", "SanityCheck.exe",
    "crashpad_handler.exe", "notification_helper.exe",
    "AyazJam_Manager.exe", "JamDeck.exe",
}
_BANNED_LOWER = {b.lower() for b in BANNED_EXES}

MARKER = ".broken"                 # kendi işaretimiz: içinde problem kodu yazar
STAGING_PREFIX = ".jd_x_"          # geçici çıkarma dizini (kaynağı arşivde duruyor)
FLAT_PREFIX = "__jd_flat_"         # düzleştirme sırasında sarmalayıcının geçici adı
MAX_TOTAL_BYTES = 16 * 1024 ** 3   # arşiv bombası sınırı (tek arşiv, açılmış toplam)
MAX_FILES = 200_000
MAX_ROUNDS = 6                     # iç içe arşiv derinliği

PROBLEMS = ("no_exe", "extract_failed", "download_failed", "web_incomplete", "empty",
            "runtime_missing", "unsupported_platform")
PLATFORMS = ("windows", "web", "vr", "jar", "love", "linux", "mac", "android", "none")

_JUNK_FILES = {"desktop.ini", "thumbs.db", ".ds_store"}
_SKIP_WALK = {"__macosx"}
_UNREAL_SKIP = {"engine", "binaries", "support"}   # eski davranış: Unreal yardımcı exe'leri
_VR_DLLS = {"openvr_api.dll", "ovrplugin.dll", "unityopenxr.dll", "openxr_loader.dll",
            "ovrpluginloader.dll", "libovrplatform64_1.dll", "steam_vr.dll"}
_LINUX_EXTS = (".x86_64", ".x86", ".appimage", ".sh", ".arm64", ".aarch64")
_IMG_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp")


# ====================================================================== dosya sistemi
# Tüm sistem çağrıları buradan geçer: (1) Windows uzun yol (>260) için \\?\ öneki,
# (2) testler hata enjekte edebilsin (organize._rename = bozuk_fonksiyon).

def lp(path):
    """Windows'ta mutlak yolu \\\\?\\ önekiyle döndürür (MAX_PATH sınırını kaldırır)."""
    if os.name != "nt":
        return path
    p = str(path)
    if p.startswith("\\\\?\\"):
        return p
    ap = os.path.abspath(p)
    if ap.startswith("\\\\"):
        return "\\\\?\\UNC\\" + ap[2:]
    return "\\\\?\\" + ap


def _unlp(path):
    p = str(path)
    if p.startswith("\\\\?\\UNC\\"):
        return "\\\\" + p[8:]
    if p.startswith("\\\\?\\"):
        return p[4:]
    return p


def _rename(src, dst):
    """Üzerine YAZMAYAN taşıma (Windows'ta hedef varsa os.rename hata verir; POSIX'te de
    önce varlık denetimi yapılır)."""
    if os.name != "nt" and os.path.lexists(dst):
        raise FileExistsError(dst)
    os.rename(lp(src), lp(dst))


def _remove(path):
    try:
        os.remove(lp(path))
    except PermissionError:
        os.chmod(lp(path), stat.S_IWRITE)      # salt-okunur dosya
        os.remove(lp(path))


def _rmdir(path):
    os.rmdir(lp(path))


def _rmtree(path):
    def _onerr(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(lp(path), onexc=_onerr)
    else:
        shutil.rmtree(lp(path), onerror=_onerr)


def _listdir(path):
    return os.listdir(lp(path))


def _isdir(path):
    return os.path.isdir(lp(path))


def _isfile(path):
    return os.path.isfile(lp(path))


def _exists(path):
    return os.path.lexists(lp(path))


def _makedirs(path):
    os.makedirs(lp(path), exist_ok=True)


def _getsize(path):
    try:
        return os.path.getsize(lp(path))
    except OSError:
        return 0


def _walk(root):
    """os.walk, uzun yol önekli; dönen yollar öneksiz. dirs listesi yerinde budanabilir."""
    for r, ds, fs in os.walk(lp(root)):
        yield _unlp(r), ds, fs


# ====================================================================== araç bulma

def find_winrar():
    which = shutil.which("WinRAR") or shutil.which("Rar")
    if which:
        return which
    for p in (r"C:\Program Files\WinRAR\WinRAR.exe",
              r"C:\Program Files (x86)\WinRAR\WinRAR.exe",
              r"D:\Program Files\WinRAR\WinRAR.exe"):
        if os.path.exists(p):
            return p
    return None


def find_7zip():
    """7-Zip komut satırı (zip/rar/7z + düzgün dönüş kodları)."""
    which = shutil.which("7z") or shutil.which("7za")
    if which:
        return which
    for p in (r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe",
              r"C:\Program Files\7-Zip\7za.exe", r"C:\Program Files (x86)\7-Zip\7za.exe"):
        if os.path.exists(p):
            return p
    return None


def _glob_first(patterns):
    import glob
    for pat in patterns:
        hits = sorted(glob.glob(pat), reverse=True)    # en yeni sürüm adı genelde sonda
        if hits:
            return hits[0]
    return None


def find_java():
    """javaw (konsolsuz) tercih; yoksa java. Yalnız sistemde arar, indirmez."""
    for name in ("javaw", "java"):
        w = shutil.which(name)
        if w:
            return w
    jh = os.environ.get("JAVA_HOME")
    if jh:
        for name in ("javaw.exe", "java.exe", "java"):
            p = os.path.join(jh, "bin", name)
            if os.path.isfile(p):
                return p
    if os.name == "nt":
        pf = [os.environ.get("ProgramFiles", r"C:\Program Files"),
              os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
        pats = []
        for base in pf:
            for vendor in ("Java", "Eclipse Adoptium", "Microsoft", "Zulu", "Amazon Corretto",
                           "BellSoft", "Semeru"):
                pats.append(os.path.join(base, vendor, "*", "bin", "javaw.exe"))
        return _glob_first(pats)
    return None


def find_love():
    """LÖVE çalışma zamanı (love.exe). Yalnız sistemde arar."""
    for name in ("love", "lovec"):
        w = shutil.which(name)
        if w:
            return w
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            p = os.path.join(base, "LOVE", "love.exe")
            if os.path.isfile(p):
                return p
    return None


def find_runtimes():
    return {"java": find_java(), "love": find_love()}


class RuntimeMissing(Exception):
    def __init__(self, runtime):
        super().__init__(runtime)
        self.runtime = runtime


LAUNCHER_EXTS = (".exe", ".jar", ".love", ".bat", ".cmd")


def launch_command(path, runtimes=None):
    """Başlatıcı dosyası → Popen komut listesi. Çalışma zamanı yoksa RuntimeMissing."""
    low = str(path).lower()
    if low.endswith(".jar"):
        java = (runtimes or {}).get("java") if runtimes is not None else find_java()
        if not java:
            raise RuntimeMissing("java")
        return [java, "-jar", path]
    if low.endswith(".love"):
        love = (runtimes or {}).get("love") if runtimes is not None else find_love()
        if not love:
            raise RuntimeMissing("love")
        return [love, path]
    if low.endswith((".bat", ".cmd")):
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", path]
    return [path]


def platform_of_launcher(path):
    low = str(path).lower()
    if low.endswith(".jar"):
        return "jar"
    if low.endswith(".love"):
        return "love"
    return "windows"


# ====================================================================== ad yardımcıları

def is_archive(name):
    return name.lower().endswith(ARCHIVE_EXTS)


def archive_stem(name):
    low = name.lower()
    for ext in sorted(ARCHIVE_EXTS, key=len, reverse=True):
        if low.endswith(ext):
            return name[: len(name) - len(ext)] or "archive"
    return os.path.splitext(name)[0] or "archive"


EXTERNAL_NOTE = ".jamdeck-external.json"   # dış bağlantı denemesinin sonucu (backend/external_dl.py)


def is_sidecar(name):
    """Oyun içeriği DEĞİL: itch yan dosyaları ve kendi işaretlerimiz."""
    low = name.lower()
    return (low in ("metadata.json", "site.html", MARKER, "__macosx", EXTERNAL_NOTE, "metadata.json.retry")
            or low in _JUNK_FILES
            or (low.startswith("cover.") and low.endswith(_IMG_EXTS))
            or name.startswith(STAGING_PREFIX))


def _is_launchable_exe(name):
    low = name.lower()
    return low.endswith(".exe") and low not in _BANNED_LOWER and "console" not in low


_BAD_CHARS = re.compile(r'[<>:"|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
             *(f"lpt{i}" for i in range(1, 10))}


def _safe_component(part):
    p = _BAD_CHARS.sub("_", part).rstrip(" .")
    if not p:
        p = "_"
    if p.split(".")[0].lower() in _RESERVED:
        p = "_" + p
    return p


def safe_member_parts(name):
    """Arşiv üye adı → güvenli göreli parça listesi; zip-slip (.., mutlak yol, sürücü harfi)
    ise None."""
    n = str(name).replace("\\", "/")
    if n.startswith("/") or re.match(r"^[A-Za-z]:", n):
        return None
    parts = [p for p in n.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    if not parts:
        return []
    return [_safe_component(p) for p in parts]


def zip_member_name(info):
    """UTF-8 bayrağı olmayan zip adları Python'da cp437 çözülür; Türkçe Windows'ta paketlenen
    zip'ler UTF-8 (bayraksız) ya da OEM cp857 olur → doğru adı geri kazan."""
    if info.flag_bits & 0x800:
        return info.filename
    try:
        raw = info.filename.encode("cp437")
    except UnicodeEncodeError:
        return info.filename
    if all(b < 0x80 for b in raw):
        return info.filename
    for enc in ("utf-8", "cp857"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return info.filename


def _unique_name(parent, base):
    taken = {e.lower() for e in _listdir(parent)} if _isdir(parent) else set()
    if base.lower() not in taken:
        return base
    i = 2
    while f"{base} ({i})".lower() in taken:
        i += 1
    return f"{base} ({i})"


# ====================================================================== çıkarma

class ExtractResult:
    """ok: işe yarar bir şey çıktı. complete: TÜM üyeler yazıldı (arşiv silinebilir)."""

    def __init__(self, ok=False, complete=False, files=0, reason="", rejected=0):
        self.ok, self.complete, self.files = ok, complete, files
        self.reason, self.rejected = reason, rejected

    def __bool__(self):
        return bool(self.ok)

    def __repr__(self):
        return (f"ExtractResult(ok={self.ok}, complete={self.complete}, files={self.files}, "
                f"rejected={self.rejected}, reason={self.reason!r})")


def _count_files(root):
    n = 0
    for _r, _ds, fs in _walk(root):
        n += len(fs)
    return n


def _clear_dir(d):
    for e in _listdir(d):
        p = os.path.join(d, e)
        if _isdir(p):
            _rmtree(p)
        else:
            _remove(p)


def _free_bytes(path):
    try:
        drive = os.path.splitdrive(os.path.abspath(path))[0] or os.path.abspath(path)
        return shutil.disk_usage(drive + os.sep if drive.endswith(":") else drive).free
    except OSError:
        return None


def _extract_zip(arch, dest):
    with zipfile.ZipFile(lp(arch), "r") as z:
        infos = z.infolist()
        files = [i for i in infos if not i.is_dir()]
        total = sum(i.file_size for i in files)
        if len(files) > MAX_FILES or total > MAX_TOTAL_BYTES:
            return ExtractResult(reason="too_large")
        free = _free_bytes(dest)
        if free is not None and total > free:
            return ExtractResult(reason="no_space")
        written = rejected = 0
        seen = set()
        for info in infos:
            parts = safe_member_parts(zip_member_name(info))
            if parts is None:
                rejected += 1
                continue
            if not parts:
                continue
            target = os.path.join(dest, *parts)
            if info.is_dir():
                _makedirs(target)
                continue
            key = os.path.normcase(target).lower()
            if key in seen:              # aynı arşivde yalnız harf farkıyla iki dosya: Windows'ta
                rejected += 1            # biri diğerini ezerdi → ikinciyi yazma, arşivi sakla
                continue
            seen.add(key)
            _makedirs(os.path.dirname(target))
            with z.open(info) as src, open(lp(target), "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            written += 1
        expected = len(files) - rejected
        ok = written > 0
        return ExtractResult(ok=ok, complete=ok and rejected == 0 and written == expected,
                             files=written, rejected=rejected,
                             reason="" if ok else "empty_archive")


def _extract_tar(arch, dest):
    with tarfile.open(lp(arch), "r:*") as tf:
        members = tf.getmembers()
        regs = [m for m in members if m.isreg()]
        total = sum(m.size for m in regs)
        if len(regs) > MAX_FILES or total > MAX_TOTAL_BYTES:
            return ExtractResult(reason="too_large")
        written = rejected = 0
        for m in members:
            parts = safe_member_parts(m.name)
            if parts is None or m.issym() or m.islnk() or m.isdev():
                rejected += 1
                continue
            if not parts:
                continue
            target = os.path.join(dest, *parts)
            if m.isdir():
                _makedirs(target)
                continue
            if not m.isreg():
                continue
            src = tf.extractfile(m)
            if src is None:
                rejected += 1
                continue
            _makedirs(os.path.dirname(target))
            with src, open(lp(target), "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            written += 1
        ok = written > 0
        return ExtractResult(ok=ok, complete=ok and rejected == 0 and written == len(regs),
                             files=written, rejected=rejected,
                             reason="" if ok else "empty_archive")


_7Z_SUMMARY = re.compile(r"(\d+)\s+\d+\s+(\d+)\s+files?\b")


def _7z_listing_ok(sevenzip, arch):
    """Arşiv bombası ön denetimi (7z l özeti). Okunamazsa engellemez."""
    try:
        out = subprocess.run([sevenzip, "l", arch], creationflags=_NO_WINDOW,
                             capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
    except Exception:
        return True
    lines = [ln for ln in out.splitlines() if ln.strip()]
    for ln in reversed(lines[-3:]):
        m = _7Z_SUMMARY.search(ln)
        if m:
            size, n = int(m.group(1)), int(m.group(2))
            return size <= MAX_TOTAL_BYTES and n <= MAX_FILES
    return True


def _extract_cli(cmd, dest):
    try:
        rc = subprocess.run(cmd, creationflags=_NO_WINDOW, capture_output=True,
                            timeout=3600).returncode
    except Exception as e:
        return ExtractResult(reason=f"tool_error:{type(e).__name__}")
    n = _count_files(dest)
    if rc == 0 and n > 0:
        return ExtractResult(ok=True, complete=True, files=n)
    if n > 0 and rc == 1:            # 7-Zip: uyarı (bazı dosyalar atlandı) → arşiv saklanır
        return ExtractResult(ok=True, complete=False, files=n, reason=f"warning_rc{rc}")
    return ExtractResult(reason=f"rc{rc}")


def extract_to_dir(arch, dest, sevenzip=None, winrar=None):
    """Arşivi BOŞ bir dest dizinine çıkarır; arka uçları sırayla dener, her başarısız
    denemeden sonra dest'i temizler. Dönüş: ExtractResult."""
    _makedirs(dest)
    low = arch.lower()
    attempts = []
    if low.endswith(_TAR_EXTS):
        attempts.append(("tar", lambda: _extract_tar(arch, dest)))
    if low.endswith(".zip"):
        attempts.append(("zip", lambda: _extract_zip(arch, dest)))
    if sevenzip:
        def _sz():
            if not _7z_listing_ok(sevenzip, arch):
                return ExtractResult(reason="too_large")
            return _extract_cli([sevenzip, "x", "-y", "-bso0", "-bsp0", "-bse0", arch,
                                 "-o" + dest], dest)
        attempts.append(("7z", _sz))
    if winrar and not low.endswith(_TAR_EXTS):
        attempts.append(("winrar", lambda: _extract_cli(
            [winrar, "x", "-y", "-ibck", "-inul", "-o+", arch, dest + os.sep], dest)))
    if low.endswith(".7z"):
        def _py7zr():
            import py7zr
            with py7zr.SevenZipFile(lp(arch), "r") as z:
                names = [n for n in z.getnames()]
                if any(safe_member_parts(n) is None for n in names):
                    return ExtractResult(reason="unsafe_paths")
                z.extractall(path=lp(dest))
            n = _count_files(dest)
            return ExtractResult(ok=n > 0, complete=n > 0, files=n,
                                 reason="" if n else "empty_archive")
        attempts.append(("py7zr", _py7zr))
    if not attempts:
        return ExtractResult(reason="no_tool")
    reasons = []
    for i, (name, fn) in enumerate(attempts):
        try:
            res = fn()
        except Exception as e:      # bozuk arşiv / CRC / parola: sonraki arka uç denenir
            res = ExtractResult(reason=f"{name}:{type(e).__name__}")
        if res.reason in ("too_large", "no_space"):
            _clear_dir(dest)
            return res
        if res.complete:
            return res
        # kısmi çıkarma: zip/tar'ın güvenli kısmi sonucu (reddedilen zip-slip / harf çakışması
        # üyesi) ya da son arka ucun kısmi sonucu tutulur → arşiv SİLİNMEZ (complete=False)
        if res.ok and ((name in ("zip", "tar") and res.rejected) or i == len(attempts) - 1):
            return res
        reasons.append(res.reason or name)
        _clear_dir(dest)
    return ExtractResult(reason=";".join(r for r in reasons if r) or "failed")


# ---------------------------------------------------------------- yerleştirme (merge)

def trees_identical(a, b):
    """İki dosya/dizin içerik olarak birebir aynı mı (bayt bayt). Yalnız aynıysa çıkarma
    kopyası atılabilir."""
    if _isfile(a) and _isfile(b):
        if _getsize(a) != _getsize(b):
            return False
        try:
            return filecmp.cmp(lp(a), lp(b), shallow=False)
        except OSError:
            return False
    if not (_isdir(a) and _isdir(b)):
        return False

    def listing(root):
        out = {}
        for r, ds, fs in _walk(root):
            rel = os.path.relpath(r, root)
            for f in fs:
                out[os.path.normpath(os.path.join(rel, f))] = os.path.join(r, f)
            for d in ds:
                out.setdefault(os.path.normpath(os.path.join(rel, d)) + os.sep, None)
        return out
    la, lb = listing(a), listing(b)
    if set(la) != set(lb):
        return False
    for k, pa in la.items():
        if pa is None:
            continue
        pb = lb[k]
        if _getsize(pa) != _getsize(pb):
            return False
        try:
            if not filecmp.cmp(lp(pa), lp(pb), shallow=False):
                return False
        except OSError:
            return False
    return True


class Report:
    """Bir organize çalıştırmasının kaydı. Hiçbir hata yutulmaz: errors'a yazılır."""

    def __init__(self, log=None):
        self._log = log
        self.extracted = 0
        self.fixed = 0
        self.flagged = 0
        self.errors = []
        self.kept_archives = []
        self.failed_archives = []
        self.problems = {}

    def log(self, level, line):
        if self._log:
            try:
                self._log(level, line)
            except Exception:
                pass

    def error(self, where, exc):
        msg = f"{where}: {exc}"
        self.errors.append(msg)
        self.log("error", "[ERROR] " + msg)


def _move_items(src_dir, names, dst_dir, report, where):
    """names'i src_dir → dst_dir taşı (üzerine yazmadan). Hata olursa taşınanları geri al.
    Dönüş True = hepsi taşındı."""
    moved = []
    for n in names:
        try:
            _rename(os.path.join(src_dir, n), os.path.join(dst_dir, n))
            moved.append(n)
        except OSError as e:
            report.error(f"{where}: '{n}' taşınamadı", e)
            for m in reversed(moved):
                try:
                    _rename(os.path.join(dst_dir, m), os.path.join(src_dir, m))
                except OSError as e2:
                    # geri alınamadı: içerik hedefte duruyor (kayıp yok), kayda geçer
                    report.error(f"{where}: '{m}' geri alınamadı (hedefte kaldı)", e2)
            return False
    return True


def place_extracted(staging, target, unit_name, merge, report):
    """staging içeriğini target'a koy. merge=True: öğeler doğrudan target'a (çakışma yoksa);
    çakışma varsa ya da merge=False: tek birim olarak target/<unit_name>.
    Hiçbir şey üzerine yazılmaz. Dönüş: (ok, yerleşim_yolu)."""
    mac = os.path.join(staging, "__MACOSX")
    if _isdir(mac):
        _rmtree(mac)
    items = _listdir(staging)
    sname = os.path.basename(staging)
    if not items:
        _rmtree(staging)
        return True, target
    if merge:
        taken = {e.lower(): e for e in _listdir(target) if e != sname}
        to_move, conflict = [], False
        for it in items:
            other = taken.get(it.lower())
            if other is None:
                to_move.append(it)
            elif not trees_identical(os.path.join(staging, it), os.path.join(target, other)):
                conflict = True
                break
        if not conflict:
            if not _move_items(staging, to_move, target, report, "yerleştirme"):
                return False, None
            _rmtree(staging)        # yalnız hedefte birebir bulunan kopyalar kaldı
            return True, target
    # birim olarak yerleştir: aynı adlı birebir kopya zaten varsa tekrar koyma (idempotent)
    base = _safe_component(unit_name) or "archive"
    existing = {e.lower(): e for e in _listdir(target) if e != sname}
    cands = [base] + [f"{base} ({i})" for i in range(2, 50)]
    for c in cands:
        e = existing.get(c.lower())
        if e is None:
            break
        if trees_identical(staging, os.path.join(target, e)):
            _rmtree(staging)
            return True, os.path.join(target, e)
    name = _unique_name(target, base)
    try:
        _rename(staging, os.path.join(target, name))
    except OSError as e:
        report.error(f"yerleştirme: '{name}'", e)
        return False, None
    return True, os.path.join(target, name)


def extract_into(arch, target, sevenzip=None, winrar=None, merge=True, unit_name=None,
                 report=None):
    """Arşivi target'a güvenle çıkar (staging → üzerine yazmadan yerleştir).
    Dönüş: (ExtractResult, placed_ok). Arşiv BURADA silinmez."""
    report = report or Report()
    _makedirs(target)
    stem = archive_stem(os.path.basename(arch))
    staging = os.path.join(target, _unique_name(target, STAGING_PREFIX + _safe_component(stem)))
    try:
        res = extract_to_dir(arch, staging, sevenzip, winrar)
    except Exception as e:
        res = ExtractResult(reason=f"{type(e).__name__}: {e}")
    if not res.ok:
        try:
            if _exists(staging):
                _rmtree(staging)
        except OSError as e:
            report.error(f"staging temizlenemedi ({staging})", e)
        return res, False
    try:
        placed, _where = place_extracted(staging, target, unit_name or stem, merge, report)
    except Exception as e:
        report.error(f"yerleştirme ({os.path.basename(arch)})", e)
        placed = False
    if not placed:
        # taşınamayanlar staging'de; kaynak arşiv yerinde → staging güvenle silinebilir
        try:
            if _exists(staging):
                _rmtree(staging)
        except OSError as e:
            report.error(f"staging temizlenemedi ({staging})", e)
    return res, placed


def _delete_archive(arch, report):
    try:
        _remove(arch)
        return True
    except OSError as e:
        report.error(f"arşiv silinemedi ({os.path.basename(arch)})", e)
        return False


def _inside_build(game_dir, root):
    """Arşiv bir oyun build'inin PARÇASI mı (oyun verisi olarak okunur) → açılmaz.
    itch files/ klasörü hiçbir zaman build sayılmaz."""
    rel = os.path.relpath(root, game_dir)
    parts = [] if rel == "." else rel.split(os.sep)
    for p in parts:
        low = p.lower()
        if low.endswith("_data") or low == "streamingassets" or low.endswith(".app"):
            return True
    if parts and parts[-1].lower() == "files" and len(parts) == 1:
        return False
    try:
        names = _listdir(root)
    except OSError:
        return False
    return any(_is_launchable_exe(n) or n.lower() == "index.html" for n in names)


def _prune_dirs(ds):
    ds[:] = [d for d in ds if not d.startswith(STAGING_PREFIX)
             and d.lower() not in _SKIP_WALK and not d.lower().endswith(".app")]


def find_archives(game_dir):
    out = []
    for r, ds, fs in _walk(game_dir):
        _prune_dirs(ds)
        for f in fs:
            if is_archive(f) and not _inside_build(game_dir, r):
                out.append(os.path.join(r, f))
    return out


def extract_all_in(game_dir, sevenzip, winrar, report, max_rounds=MAX_ROUNDS):
    """Oyun klasöründeki arşivleri (iç içe dahil) aç. itch files/<arşiv> → oyun köküne,
    diğerleri bulundukları dizine. Arşiv yalnız TAM çıkarma + başarılı yerleştirmeden sonra
    silinir. Dönüş: çıkarılan arşiv sayısı."""
    total = 0
    seen = set()
    for _ in range(max_rounds):
        archives = [a for a in find_archives(game_dir) if os.path.normcase(a) not in seen]
        if not archives:
            break
        for arch in archives:
            seen.add(os.path.normcase(arch))
            if not _exists(arch):
                continue
            parent = os.path.dirname(arch)
            is_files = (os.path.basename(parent).lower() == "files"
                        and os.path.normcase(os.path.dirname(parent)) == os.path.normcase(game_dir))
            target = game_dir if is_files else parent
            name = os.path.basename(arch)
            res, placed = extract_into(arch, target, sevenzip, winrar, merge=True, report=report)
            if res.ok and placed:
                total += 1
                if res.complete:
                    _delete_archive(arch, report)
                    report.log("success", f"[EXTRACT] {name}")
                else:
                    report.kept_archives.append(arch)
                    report.log("warning", f"[EXTRACT] {name} — kısmi ({res.reason or 'reddedilen üye'}); "
                                          "arşiv saklandı")
            else:
                report.failed_archives.append(arch)
                report.log("error", f"[SKIP] {name} — çıkarılamadı ({res.reason or 'yerleştirilemedi'}); "
                                    "arşiv yerinde bırakıldı")
    return total


# ---------------------------------------------------------------- temizlik / düzleştirme

def cleanup_folder(game_dir, report=None):
    """Yalnız: kökteki __MACOSX, site.html (itch sayfa kopyası), boş files/, ve artık
    staging dizinleri (kaynak arşivleri yerinde durur)."""
    report = report or Report()
    removed = 0
    for junk in ("__MACOSX", "site.html"):
        p = os.path.join(game_dir, junk)
        try:
            if _isdir(p):
                _rmtree(p)
                removed += 1
            elif _isfile(p):
                _remove(p)
                removed += 1
        except OSError as e:
            report.error(f"temizlik {junk}", e)
    fdir = os.path.join(game_dir, "files")
    try:
        if _isdir(fdir) and not _listdir(fdir):
            _rmdir(fdir)
    except OSError as e:
        report.error("temizlik files/", e)
    for r, ds, _fs in _walk(game_dir):
        for d in list(ds):
            if d.startswith(STAGING_PREFIX):
                try:
                    _rmtree(os.path.join(r, d))
                except OSError as e:
                    report.error(f"artık staging {d}", e)
                ds.remove(d)
    return removed


_NO_FLATTEN_SUFFIX = (".app",)


def flatten_folder(game_dir, report=None, max_levels=32):
    """Tek sarmalayıcı alt klasörün içeriğini köke al (yan dosyalar kökte kalır).
    Çakışma (büyük/küçük harf duyarsız) varsa hiç dokunmaz; taşıma hatasında geri alır.
    Dönüş: uygulanan düzeltme sayısı."""
    report = report or Report()
    fixed = 0
    for _ in range(max_levels):
        try:
            entries = _listdir(game_dir)
        except OSError as e:
            report.error("düzleştirme listeleme", e)
            break
        content = [e for e in entries if not is_sidecar(e)]
        dirs = [e for e in content if _isdir(os.path.join(game_dir, e))]
        files = [e for e in content if e not in dirs]
        if len(dirs) != 1 or files:
            break
        wrapper = dirs[0]
        if wrapper.lower().endswith(_NO_FLATTEN_SUFFIX) or wrapper.lower().endswith("_data"):
            break
        wpath = os.path.join(game_dir, wrapper)
        try:
            children = _listdir(wpath)
        except OSError as e:
            report.error(f"düzleştirme '{wrapper}'", e)
            break
        if wrapper.lower() == "files" and any(is_archive(c) for c in children):
            break     # açılamamış yükleme itch files/ içinde kalır (yeri değişmez, tekrar denenir)
        taken = {e.lower() for e in entries if e != wrapper}
        clash = [c for c in children if c.lower() in taken]
        if clash:
            report.log("info", f"[KEEP] '{wrapper}' düzleştirilmedi: kökte aynı adlı öğe var "
                               f"({', '.join(sorted(clash)[:3])})")
            break
        # sarmalayıcıyı önce benzersiz ada al: içindeki öge onunla aynı adı taşıyabilir
        # (slug "unbunny" ↔ zip kökü "UnBunny": Windows'ta AYNI yol)
        tmp_name = _unique_name(game_dir, FLAT_PREFIX + str(os.getpid()))
        tmp = os.path.join(game_dir, tmp_name)
        try:
            _rename(wpath, tmp)
        except OSError as e:
            report.error(f"düzleştirme '{wrapper}' ad değiştirilemedi", e)
            break
        if not _move_items(tmp, children, game_dir, report, f"düzleştirme '{wrapper}'"):
            try:
                _rename(tmp, wpath)
            except OSError as e:
                report.error(f"düzleştirme '{wrapper}' eski adına dönemedi ({tmp_name})", e)
            break
        try:
            _rmdir(tmp)
        except OSError as e:
            report.error(f"düzleştirme '{wrapper}' boş sarmalayıcı silinemedi", e)
            break
        fixed += 1
    return fixed


def engine_fixups(game_dir, report=None):
    """Exe'yi motorun beklediği ada çevir: Unity (<X>_Data ↔ <X>.exe), Godot (<X>.pck ↔
    <X>.exe; web dışa aktarımı index.pck'ye dokunulmaz). Hedef ad varsa dokunmaz."""
    report = report or Report()
    exes, datas, pcks, htmls = [], [], [], set()
    for r, ds, fs in _walk(game_dir):
        _prune_dirs(ds)
        for d in ds:
            if d.endswith("_Data"):
                datas.append((r, d))
        for f in fs:
            if _is_launchable_exe(f):
                exes.append((r, f))
            elif f.lower().endswith(".pck"):
                pcks.append((r, f))
            elif f.lower() == "index.html":
                htmls.add(os.path.normcase(r))
    fixed = 0

    def _ren(root, old, new):
        nonlocal fixed
        if old == new or _exists(os.path.join(root, new)):
            return False
        try:
            _rename(os.path.join(root, old), os.path.join(root, new))
            fixed += 1
            return True
        except OSError as e:
            report.error(f"motor düzeltmesi '{old}' → '{new}'", e)
            return False

    if len(exes) == 1 and len(datas) == 1 and exes[0][0] == datas[0][0]:
        root, name = exes[0]
        expected = datas[0][1][: -len("_Data")] + ".exe"
        if _ren(root, name, expected):
            exes[0] = (root, expected)
    if (len(exes) == 1 and len(pcks) == 1 and exes[0][0] == pcks[0][0]
            and os.path.normcase(pcks[0][0]) not in htmls and not datas):
        root, name = exes[0]
        _ren(root, name, pcks[0][1][: -len(".pck")] + ".exe")
    return fixed


# ====================================================================== oyun klasörleri

def read_metadata(folder):
    p = os.path.join(folder, "metadata.json")
    if not _isfile(p):
        return None
    try:
        with open(lp(p), "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


_INVISIBLE_RE = re.compile(r"[​⁠﻿­]")   # ZWSP, word-joiner, BOM, soft hyphen
_MULTI_AUTHORS = "Multiple authors"   # itch-dl birden çok yazarlı oyunlarda author'a bunu yazar


def clean_meta_text(value):
    """metadata.json metni → ekranda gösterilecek tek satır. itch başlıklarında gerçekten
    görülen görünmez karakterler (GMTK 2024: '\\u200bDouble Bowl Seven', 'ScaleShift\\u200b')
    sıralamayı ve hizalamayı bozar; ZWJ/ZWNJ (emoji dizileri, Farsça) KORUNUR."""
    if not isinstance(value, str):
        return ""
    return " ".join(_INVISIBLE_RE.sub("", value).split())


def meta_team(meta):
    """Takım adı: author; itch-dl takım oyunlarında 'Multiple authors' yazar ve gerçek adları
    extra.authors'a koyar → sahnede/listede 'Multiple authors' yerine adlar gösterilir."""
    if not isinstance(meta, dict):
        return ""
    author = clean_meta_text(meta.get("author"))
    extra = meta.get("extra") if isinstance(meta.get("extra"), dict) else {}
    authors = extra.get("authors")
    if isinstance(authors, dict) and (not author or author == _MULTI_AUTHORS):
        names = [n for n in (clean_meta_text(k) for k in authors) if n]
        if names:
            return ", ".join(names)
    return author


def _has_content(folder, exclude=()):
    """Yan dosya/işaret dışında bir şey var mı."""
    try:
        names = _listdir(folder)
    except OSError:
        return False
    ex = {e.lower() for e in exclude}
    return any(not is_sidecar(n) and n.lower() not in ex for n in names)


def is_stale(folder):
    """Eski indirmeden kalan kalıntı: metadata.json yok VE içerik yok (yalnız .broken / boş /
    yalnız kapak). Oyun sayılmaz; otomatik silinmez."""
    if _isfile(os.path.join(folder, "metadata.json")):
        return False
    try:
        names = _listdir(folder)
    except OSError:
        return True
    for n in names:
        if is_sidecar(n):
            continue
        p = os.path.join(folder, n)
        if _isdir(p):
            if _isfile(os.path.join(p, "metadata.json")) or not is_stale(p):
                return False
            continue
        return False
    return True


def multi_game_subdirs(folder):
    """Geliştirici klasöründe metadata.json'lı ≥2 alt klasör → ayrı oyunlar (adları)."""
    try:
        subs = [s for s in sorted(_listdir(folder))
                if not s.startswith(STAGING_PREFIX)
                and _isfile(os.path.join(folder, s, "metadata.json"))]
    except OSError:
        return []
    return subs if len(subs) >= 2 else []


def game_dirs_ex(games_dir):
    """Oyun klasörleri → ([(oyun_id, yol)], [kalıntı klasör adları]).

    Kimlik kuralı (oylar/sıra oyun kimliğine bağlı; DEĞİŞMEMELİ):
      * metadata'lı ≥2 alt klasör → her biri 'geliştirici/oyun'
      * metadata'lı tek alt klasör ve geliştirici kökünde başka içerik yok →
        kimlik 'geliştirici', yol 'geliştirici/oyun' (itch-dl'in yeni indirmesi; düzleştirilmez,
        böylece itch-dl "zaten indirildi" denetimi de çalışır)
      * aksi halde kimlik = yol = klasör (eski düzleştirilmiş indirmeler, elle bırakılanlar)
    """
    out, stale = [], []
    try:
        names = sorted(_listdir(games_dir))
    except OSError:
        return out, stale
    for name in names:
        if name.startswith(STAGING_PREFIX):
            continue
        p = os.path.join(games_dir, name)
        if not _isdir(p):
            continue
        subs = multi_game_subdirs(p)
        if subs:
            out.extend((f"{name}/{s}", os.path.join(p, s)) for s in subs)
            continue
        try:
            one = [s for s in _listdir(p) if not s.startswith(STAGING_PREFIX)
                   and _isfile(os.path.join(p, s, "metadata.json"))]
        except OSError:
            one = []
        if len(one) == 1 and not _has_content(p, exclude=one):
            out.append((name, os.path.join(p, one[0])))
            continue
        if is_stale(p):
            stale.append(name)
            continue
        out.append((name, p))
    return out, stale


def game_dirs(games_dir):
    return game_dirs_ex(games_dir)[0]


# ====================================================================== sınıflandırma

class _RefParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script" and a.get("src"):
            self.refs.append(a["src"])
        elif tag == "link" and a.get("href"):
            rel = a.get("rel", "").lower()
            if any(x in rel for x in ("stylesheet", "modulepreload", "preload")):
                self.refs.append(a["href"])
        elif tag in ("iframe", "embed") and a.get("src"):
            self.refs.append(a["src"])


def web_missing_files(index_dir):
    """index.html'in başvurduğu YEREL betik/stil dosyalarından eksik olanlar.
    '/assets/x.js' gibi mutlak yollar sunulan köke (index.html dizini) göre çözülür."""
    p = os.path.join(index_dir, "index.html")
    try:
        with open(lp(p), "r", encoding="utf-8", errors="ignore") as f:
            html = f.read(2 * 1024 * 1024)
    except OSError:
        return []
    parser = _RefParser()
    try:
        parser.feed(html)
    except Exception:
        return []
    missing = []
    for ref in parser.refs:
        r = ref.strip()
        if not r or r.startswith(("#", "//", "data:", "blob:", "about:", "javascript:")):
            continue
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", r):
            continue
        r = unquote(r.split("#", 1)[0].split("?", 1)[0])
        if not r:
            continue
        rel = r.lstrip("/")
        parts = safe_member_parts(rel)
        if parts is None or not parts:
            continue
        if not _isfile(os.path.join(index_dir, *parts)):
            missing.append(ref)
    return missing


def _is_elf(path):
    try:
        with open(lp(path), "rb") as f:
            return f.read(4) == b"\x7fELF"
    except OSError:
        return False


def _meta_platforms(meta):
    try:
        pl = ((meta or {}).get("extra") or {}).get("platforms") or []
        return [str(x) for x in pl] if isinstance(pl, list) else []
    except AttributeError:
        return []


def _meta_says_vr(meta):
    extra = (meta or {}).get("extra") or {}
    keys = []
    for k in ("tags", "genre", "inputs"):
        v = extra.get(k) if isinstance(extra, dict) else None
        if isinstance(v, dict):
            keys.extend(v.keys())
        elif isinstance(v, list):
            keys.extend(str(x) for x in v)
    for k in keys:
        low = str(k).lower()
        if (re.search(r"\bvr\b", low) or "virtual reality" in low or "oculus" in low
                or "steamvr" in low or "openxr" in low or "quest" == low):
            return True
    return False


def _godot_embedded(path):
    """Godot 4'ün varsayılan "Embed PCK" dışa aktarımı: exe'nin son 12 baytı = u64 pck boyu + "GDPC"."""
    try:
        size = os.path.getsize(path)
        if size < 32:
            return False
        with open(path, "rb") as f:
            f.seek(size - 4)
            return f.read(4) == b"GDPC"
    except OSError:
        return False


def detect_engine(folder):
    unreal_root = False
    for r, ds, fs in _walk(folder):
        _prune_dirs(ds)
        for d in ds:
            if d.endswith("_Data"):
                return "unity"
        names = {d.lower() for d in ds}
        for f in fs:
            low = f.lower()
            if low.endswith(".pck"):
                return "godot"
            if low in ("ue4game.exe", "ue5game.exe") or low.endswith("-shipping.exe"):
                return "unreal"
            if low == "gamemaker_game.dll" or low == "data.win":
                return "gamemaker"
            if low.endswith(".exe"):
                stem = low[:-4]
                # UE paket kökü: Oyun.exe + Engine/ + Oyun/Binaries (gömülü yardımcı exe'ler değil)
                if "engine" in names and stem in names and os.path.isdir(os.path.join(r, f[:-4], "Binaries")):
                    unreal_root = True
                elif _godot_embedded(os.path.join(r, f)):
                    return "godot"       # gömülü pck: klasörde .pck yok, exe sonunda "GDPC"
    return "unreal" if unreal_root else "other"


def find_web_index(folder):
    """En sığ index.html'in dizini (itch sayfa kopyası site.html eşleşmez) ya da None."""
    best, best_depth = None, 1 << 30
    for r, ds, fs in _walk(folder):
        _prune_dirs(ds)
        for f in fs:
            if f.lower() == "index.html":
                depth = os.path.relpath(r, folder).count(os.sep)
                if depth < best_depth:
                    best, best_depth = r, depth
    return best


def find_cover(folder):
    """itch-dl kapağı (cover.*) tercih; yoksa kökteki ilk görsel."""
    try:
        names = _listdir(folder)
    except OSError:
        return None
    for f in names:
        stem, ext = os.path.splitext(f.lower())
        if stem == "cover" and ext in _IMG_EXTS:
            return os.path.join(folder, f)
    for f in names:
        if f.lower().endswith(_IMG_EXTS):
            return os.path.join(folder, f)
    return None


def _similar(a, b):
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def rank_candidates(candidates, folder, folder_name):
    def score(path):
        s = -os.path.relpath(path, folder).count(os.sep) * 500
        s += _similar(folder_name, os.path.splitext(os.path.basename(path))[0]) * 300
        s += _getsize(path) / 1024 / 1024
        return s
    return sorted(candidates, key=score, reverse=True)


def _external_note(folder):
    try:
        with open(lp(os.path.join(folder, EXTERNAL_NOTE)), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


_SINGLE_HTML_MIN = 64 * 1024     # bundan küçük tek .html büyük olasılıkla beni-oku/yönlendirme sayfası


def _single_html(htmls, folder):
    """index.html'siz klasörde oyun sayılacak .html: en sığ dizindeki en büyük dosya (yoksa None)."""
    best = None
    for p in htmls:
        try:
            size = _getsize(p)
        except OSError:
            continue
        if size < _SINGLE_HTML_MIN:
            continue
        key = (os.path.relpath(p, folder).count(os.sep), -size)
        if best is None or key < best[0]:
            best = (key, p)
    return best[1] if best else None


def classify(folder, meta=None, runtimes=None, folder_name=None):
    """Bir oyun klasörünü sınıflandır (salt okur). Dönüş sözlüğü:
    platform, problem, runnable, candidates (başlatılabilir dosyalar, sıralı), web_dir,
    vr, engine, detail (okunur nedenin verisi), declaredPlatforms."""
    if meta is None:
        meta = read_metadata(folder)
    folder_name = folder_name or os.path.basename(folder)
    exes, jars, loves, linux, mac, android, archives, htmls = [], [], [], [], [], [], [], []
    vr_dll = False
    content = 0
    for r, ds, fs in _walk(folder):
        skip_unreal = [d for d in ds if d.lower() in _UNREAL_SKIP]
        for d in ds:
            if d.lower().endswith(".app"):
                mac.append(os.path.join(r, d))
        _prune_dirs(ds)
        is_root = os.path.normcase(r) == os.path.normcase(folder)
        for f in fs:
            low = f.lower()
            if is_root and is_sidecar(f):
                continue
            if low in _JUNK_FILES:
                continue
            content += 1
            p = os.path.join(r, f)
            if _is_launchable_exe(f):
                exes.append(p)
            elif low.endswith(".jar"):
                jars.append(p)
            elif low.endswith(".love"):
                loves.append(p)
            elif low.endswith(".apk") or low.endswith(".aab"):
                android.append(p)
            elif low.endswith(".dmg"):
                mac.append(p)
            elif low.endswith(_LINUX_EXTS):
                linux.append(p)
            elif is_archive(f):
                archives.append(p)
            elif low.endswith((".html", ".htm")) and low != "site.html":
                htmls.append(p)
            elif ("." not in f and len(linux) < 50 and "_data" not in r.lower()
                  and _is_elf(p)):
                linux.append(p)
            if low in _VR_DLLS:
                vr_dll = True
        # Unreal: Engine/Binaries altındaki yardımcı exe'ler aday değil (eski davranış);
        # yine de içerik sayılsın diye ayrı tarama
        for d in skip_unreal:
            if d in ds:
                ds.remove(d)
            for r2, ds2, fs2 in _walk(os.path.join(r, d)):
                _prune_dirs(ds2)
                content += len(fs2)   # VR izi SAYILMAZ: UE4 her pakete Oculus/OpenVR DLL'i koyar
    web_dir = find_web_index(folder)
    declared = _meta_platforms(meta)
    out = {"platform": "none", "problem": None, "runnable": False, "candidates": [],
           "web_dir": None, "web_entry": "index.html", "vr": False, "detail": {}, "declaredPlatforms": declared,
           "engine": "other"}
    rt = runtimes if runtimes is not None else None

    if exes:
        vr = vr_dll or _meta_says_vr(meta)
        out.update(platform="vr" if vr else "windows", runnable=True, vr=vr,
                   candidates=rank_candidates(exes, folder, folder_name))
    elif web_dir:
        missing = web_missing_files(web_dir)
        out.update(platform="web", web_dir=web_dir, runnable=not missing,
                   problem="web_incomplete" if missing else None)
        if missing:
            out["detail"] = {"missing": missing[:8], "missingCount": len(missing)}
    elif jars:
        java = (rt or {}).get("java") if rt is not None else find_java()
        out.update(platform="jar", candidates=rank_candidates(jars, folder, folder_name),
                   runnable=bool(java), problem=None if java else "runtime_missing")
        if not java:
            out["detail"] = {"runtime": "java"}
    elif loves:
        love = (rt or {}).get("love") if rt is not None else find_love()
        out.update(platform="love", candidates=rank_candidates(loves, folder, folder_name),
                   runnable=bool(love), problem=None if love else "runtime_missing")
        if not love:
            out["detail"] = {"runtime": "love"}
    elif linux or mac or android:
        plat = "linux" if linux else ("mac" if mac else "android")
        out.update(platform=plat, problem="unsupported_platform")
        out["detail"] = {"available": [p for p, l in (("linux", linux), ("mac", mac),
                                                      ("android", android)) if l]}
    else:
        marker = ""
        try:
            with open(lp(os.path.join(folder, MARKER)), "r", encoding="utf-8") as f:
                marker = f.read(64).strip()
        except OSError:
            pass
        single = _single_html(htmls, folder)
        failed = [str(e) for e in ((meta or {}).get("errors") or []) if e]
        if single and not archives:
            # tek dosyalık web oyunu (ör. Scratch/TurboWarp paketi "Oyun.html"): index.html yok ama oynanır
            out.update(platform="web", web_dir=os.path.dirname(single),
                       web_entry=os.path.basename(single), runnable=True)
        elif failed:
            # itch-dl indirmeyi tamamlayamadı: yarım dosya ya da itch dışı (Drive vb.) bağlantı
            out["problem"] = "download_failed"
            out["detail"] = {"external": any("'storage': 'external'" in e for e in failed)
                             and not archives}
        elif archives or marker == "extract_failed":
            out["problem"] = "extract_failed"
            out["detail"] = {"archives": [os.path.basename(a) for a in archives[:5]]}
        elif content == 0:
            out["problem"] = "empty"
            note = _external_note(folder)
            if note and not note.get("ok") and note.get("tried"):
                out["problem"] = "download_failed"
                out["detail"] = {"external": True, "tried": note["tried"][:4]}
        else:
            out["problem"] = "no_exe"
    if out["platform"] == "web":
        out["engine"] = "web"
    elif content:
        out["engine"] = detect_engine(folder)
    return out


# ====================================================================== jam eşleşmesi

_JAM_RE = re.compile(r"itch\.io/jam/([A-Za-z0-9_\-]+)", re.I)


def jam_slug(url):
    m = _JAM_RE.search(str(url or ""))
    return m.group(1).lower() if m else None


def is_foreign(meta, current_jam_slug):
    """metadata.json'daki jam(ler) geçerli jam'le eşleşmiyorsa True. Emin olunamazsa
    (jam URL'si bilinmiyor, metadata yok, jam listesi yok) False."""
    if not current_jam_slug or not isinstance(meta, dict):
        return False
    jams = (meta.get("extra") or {}).get("jams") if isinstance(meta.get("extra"), dict) else None
    if not isinstance(jams, dict) or not jams:
        return False
    slugs = {jam_slug(v) for v in jams.values()}
    slugs.discard(None)
    if not slugs:
        return False
    return current_jam_slug.lower() not in slugs


# ====================================================================== organize akışı

def _write_marker(folder, problem, report):
    p = os.path.join(folder, MARKER)
    try:
        with open(lp(p), "r", encoding="utf-8") as f:
            if f.read(64).strip() == problem:
                return                  # idempotent: aynı işaret yeniden yazılmaz
    except OSError:
        pass
    try:
        with open(lp(p), "w", encoding="utf-8") as f:
            f.write(problem)
    except OSError as e:
        report.error(f"işaret yazılamadı ({folder})", e)


def _clear_marker(folder, report):
    p = os.path.join(folder, MARKER)
    if _isfile(p):
        try:
            _remove(p)
        except OSError as e:
            report.error(f"işaret silinemedi ({folder})", e)


def normalize_game_dir(game_dir, sevenzip=None, winrar=None, report=None, runtimes=None):
    """Tek oyun klasörünü oynanır hale getir. Dönüş: (düzeltme sayısı, sınıflandırma)."""
    report = report or Report()
    fixed = 0
    report.extracted += extract_all_in(game_dir, sevenzip, winrar, report)
    cleanup_folder(game_dir, report)
    fixed += flatten_folder(game_dir, report)
    cleanup_folder(game_dir, report)       # iç klasörden yukarı gelen site.html kalmasın
    fixed += engine_fixups(game_dir, report)
    info = classify(game_dir, runtimes=runtimes)
    # işaret yalnız "başlatılacak hiçbir şey yok" durumları için (eski .broken anlamı)
    if info["problem"] in ("no_exe", "extract_failed", "download_failed", "empty"):
        _write_marker(game_dir, info["problem"], report)
    else:
        _clear_marker(game_dir, report)
    return fixed, info


def organize_games(games_dir, log=None, sevenzip=None, winrar=None, runtimes=None):
    """Tüm oyun dizinini düzenle. Asla istisna fırlatmaz (her hata rapora + log'a).
    Dönüş özeti: extracted, fixed, removed(=işaretlenen), errors, problems, stale."""
    report = Report(log)
    if not _isdir(games_dir):
        report.log("error", "Games directory not found")
        return {"extracted": 0, "fixed": 0, "removed": 0, "errors": 1, "problems": {},
                "stale": [], "keptArchives": 0, "failedArchives": 0}
    if runtimes is None:
        runtimes = find_runtimes()

    # Geçiş 0 — oyun dizinine doğrudan bırakılmış arşivler → <ad>/ klasörü
    try:
        top = sorted(_listdir(games_dir))
    except OSError as e:
        report.error("oyun dizini listelenemedi", e)
        top = []
    for entry in top:
        if entry.startswith(STAGING_PREFIX):
            try:
                _rmtree(os.path.join(games_dir, entry))   # artık staging (arşiv yerinde)
            except OSError as e:
                report.error(f"artık staging {entry}", e)
            continue
        p = os.path.join(games_dir, entry)
        if not (_isfile(p) and is_archive(entry)):
            continue
        try:
            res, placed = extract_into(p, games_dir, sevenzip, winrar, merge=False,
                                       unit_name=archive_stem(entry), report=report)
        except Exception as e:
            report.error(f"çıkarma {entry}", e)
            continue
        if res.ok and placed:
            report.extracted += 1
            if res.complete:
                _delete_archive(p, report)
                report.log("success", f"[EXTRACT] {entry}")
            else:
                report.kept_archives.append(p)
                report.log("warning", f"[EXTRACT] {entry} — kısmi; arşiv saklandı")
        else:
            report.failed_archives.append(p)
            report.log("error", f"[SKIP] {entry} — çıkarılamadı ({res.reason}); arşiv yerinde")

    # Geçiş 1 — her oyun klasörü
    dirs, stale = game_dirs_ex(games_dir)
    for label, gp in dirs:
        try:
            fixed_n, info = normalize_game_dir(gp, sevenzip, winrar, report, runtimes)
        except Exception as e:      # beklenmeyen: klasör olduğu gibi kalır, kayda geçer
            report.error(f"{label}", e)
            continue
        if fixed_n:
            report.fixed += fixed_n
            report.log("info", f"[FIX] {label}: {fixed_n} fix")
        if info["problem"]:
            report.problems[label] = info["problem"]
        if not info["runnable"]:
            report.flagged += 1
            report.log("warning", f"[BROKEN] {label} — {info['problem'] or 'not runnable'}"
                                  f" ({info['platform']})")
    if stale:
        report.log("info", f"[STALE] {len(stale)} kalıntı klasör (oyun sayılmadı, silinmedi): "
                           + ", ".join(stale[:10]))
    return {"extracted": report.extracted, "fixed": report.fixed, "removed": report.flagged,
            "errors": len(report.errors), "problems": report.problems, "stale": stale,
            "keptArchives": len(report.kept_archives),
            "failedArchives": len(report.failed_archives)}


def scan_games(games_dir, jam_url="", runtimes=None):
    """Salt okur. Dönüş: (oyunlar, kalıntılar). Her oyun: id, folder, meta, foreign + classify."""
    if runtimes is None:
        runtimes = find_runtimes()
    cur = jam_slug(jam_url)
    dirs, stale = game_dirs_ex(games_dir)
    games = []
    for gid, path in dirs:
        meta = read_metadata(path)
        info = classify(path, meta=meta, runtimes=runtimes, folder_name=gid.split("/")[-1])
        info.update(id=gid, folder=path, meta=meta or {}, foreign=is_foreign(meta, cur))
        games.append(info)
    return games, stale
