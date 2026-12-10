"""Organize & Clean rewrite test — exercises the real extractor path with real
zip/7z archives and runs organizeFiles end-to-end over a temp games dir.

Run: python tests/organize_test.py
"""
import base64
import io
import json
import os
import subprocess
import sys
import tarfile
import time
import tempfile
import zipfile

# gerçek %LOCALAPPDATA%\JamDeck verisine dokunma (geçersiz kılmalar/ayarlar geçici dizinde)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_orgtest_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import api as A          # noqa: E402
from backend import organize as ORG   # noqa: E402
from backend.api import JamDeckAPI, _find_7zip, _extract_archive  # noqa: E402

log = []
def check(name, ok, extra=""):
    log.append(("PASS" if ok else "FAIL") + f"  {name}" + (f" — {extra}" if extra else ""))

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

def w(path, data="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, (bytes, bytearray)) else "w"
    with open(path, mode) as f:
        f.write(data)

def make_zip(path, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for n, c in entries.items():
            z.writestr(n, c)

def make_7z(path, entries, sevenzip):
    """Create a .7z at path with given {name: content} using the 7-Zip CLI."""
    staging = tempfile.mkdtemp(prefix="7zstage_")
    for n, c in entries.items():
        w(os.path.join(staging, n), c)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run([sevenzip, "a", "-t7z", os.path.abspath(path)] + list(entries.keys()),
                   cwd=staging, creationflags=A._NO_WINDOW, capture_output=True)


sevenzip = _find_7zip()
check("7-Zip detected", bool(sevenzip), str(sevenzip))

# ---------------------------------------------------- unit: _extract_archive
tmpu = tempfile.mkdtemp(prefix="jamdeck_unit_")
zpath = os.path.join(tmpu, "a.zip")
make_zip(zpath, {"Game.exe": "MZ"})
d1 = os.path.join(tmpu, "out_zip")
check("_extract_archive zip", _extract_archive(zpath, d1, sevenzip, None)
      and os.path.exists(os.path.join(d1, "Game.exe")))
if sevenzip:
    spath = os.path.join(tmpu, "a.7z")
    make_7z(spath, {"Game7.exe": "MZ"}, sevenzip)
    d2 = os.path.join(tmpu, "out_7z")
    check("_extract_archive 7z", _extract_archive(spath, d2, sevenzip, None)
          and os.path.exists(os.path.join(d2, "Game7.exe")))


# ---------------------------------------------------- end-to-end organizeFiles
games = tempfile.mkdtemp(prefix="jamdeck_org_")

# A) itch slug, build is a .7z inside files/
a = os.path.join(games, "slug_basic")
w(os.path.join(a, "metadata.json"), json.dumps({"title": "Basic", "author": "Dev A"}))
w(os.path.join(a, "cover.png"), PNG)
if sevenzip:
    make_7z(os.path.join(a, "files", "build.7z"), {"Game.exe": "MZ", "Game_Data": "x"}, sevenzip)

# B) itch slug, nested zip-in-zip inside files/
b = os.path.join(games, "slug_nested")
w(os.path.join(b, "metadata.json"), json.dumps({"title": "Nested", "author": "Dev B"}))
inner = io.BytesIO()
with zipfile.ZipFile(inner, "w") as z:
    z.writestr("Deep.exe", "MZ")
make_zip(os.path.join(b, "files", "outer.zip"), {"inner.zip": inner.getvalue()})

# C) itch slug, bare exe inside files/ (no archive)
c = os.path.join(games, "slug_bare")
w(os.path.join(c, "metadata.json"), json.dumps({"title": "Bare", "author": "Dev C"}))
w(os.path.join(c, "files", "Bare.exe"), "MZ")

# D) broken: no exe, no archive
d = os.path.join(games, "brokengame")
w(os.path.join(d, "readme.txt"), "hello")

# E) itch slug, build is a .tar.gz inside files/
e = os.path.join(games, "slug_tar")
w(os.path.join(e, "metadata.json"), json.dumps({"title": "Tarred", "author": "Dev E"}))
_tstage = tempfile.mkdtemp(prefix="tarstage_")
w(os.path.join(_tstage, "TarGame.exe"), "MZ")
os.makedirs(os.path.join(e, "files"), exist_ok=True)
with tarfile.open(os.path.join(e, "files", "build.tar.gz"), "w:gz") as tf:
    tf.add(os.path.join(_tstage, "TarGame.exe"), arcname="TarGame.exe")

api = JamDeckAPI()
events = []
api._emit = lambda ev, payload: events.append((ev, payload))
api._load_config = lambda: {"paths": {"gamesDir": games}}

def run_and_wait():
    events.clear()
    api.organizeFiles()
    deadline = time.time() + 25
    while time.time() < deadline:
        if any(ev == "organize:done" for ev, _ in events):
            return next(p for ev, p in events if ev == "organize:done")
        time.sleep(0.2)
    return None

summary = run_and_wait()
check("organize:done emitted", summary is not None, str(summary))

if sevenzip:
    check("A: 7z extracted to slug root", os.path.exists(os.path.join(a, "Game.exe")))
    check("A: metadata + cover preserved",
          os.path.exists(os.path.join(a, "metadata.json")) and os.path.exists(os.path.join(a, "cover.png")))
    check("A: files/ removed", not os.path.exists(os.path.join(a, "files")))

check("B: nested zip fully extracted", os.path.exists(os.path.join(b, "Deep.exe")))
check("B: no leftover archives", not any(
    f.lower().endswith(A.ARCHIVE_EXTS) for r, _, fs in os.walk(b) for f in fs))

check("C: bare exe flattened to slug root", os.path.exists(os.path.join(c, "Bare.exe")))
check("C: files/ removed", not os.path.exists(os.path.join(c, "files")))

check("D: broken flagged", os.path.exists(os.path.join(d, ".broken")))

check("E: tar.gz extracted to slug root", os.path.exists(os.path.join(e, "TarGame.exe")))
check("E: files/ removed", not os.path.exists(os.path.join(e, "files")))

check("no stray top-level folder created", set(os.listdir(games)) ==
      {"slug_basic", "slug_nested", "slug_bare", "brokengame", "slug_tar"}, str(sorted(os.listdir(games))))

# broken -> fixed -> .broken cleared on re-run
w(os.path.join(d, "Fixed.exe"), "MZ")
run_and_wait()
check("D: .broken cleared after fix", not os.path.exists(os.path.join(d, ".broken")))

# end-to-end scan reads itch names
games_list = api.scanGames()
ga = next((g for g in games_list if g["id"] == "slug_basic"), {})
if sevenzip:
    check("scan: itch name+team after organize", ga.get("game") == "Basic" and ga.get("team") == "Dev A",
          f"game={ga.get('game')} team={ga.get('team')}")

# ===================================================================== yeni hat senaryoları
NORT = {"java": None, "love": None}


def snapshot(root):
    """Ağaç anlık görüntüsü: göreli yol → (boyut, mtime_ns); dizinler '/' ile."""
    out = {}
    for r, ds, fs in os.walk(ORG.lp(root)):
        r = ORG._unlp(r)
        rel = os.path.relpath(r, root)
        for d in ds:
            out[os.path.normpath(os.path.join(rel, d)) + "/"] = None
        for f in fs:
            st = os.stat(ORG.lp(os.path.join(r, f)))
            out[os.path.normpath(os.path.join(rel, f))] = (st.st_size, st.st_mtime_ns)
    return out


def organize(root):
    lines = []
    s = ORG.organize_games(root, log=lambda lvl, ln: lines.append((lvl, ln)),
                           sevenzip=sevenzip, winrar=None, runtimes=NORT)
    return s, lines


def scan(root, jam=""):
    games, stale = ORG.scan_games(root, jam, runtimes=NORT)
    return {g["id"]: g for g in games}, stale


def exists(*p):
    return os.path.exists(ORG.lp(os.path.join(*p)))


R = tempfile.mkdtemp(prefix="jd_org2_")

# 1) VERİ KAYBI REGRESYONU: slug == zip kök klasörü (harf farkıyla) — yeni itch düzeni
#    achronia/unbunny/{metadata, cover, files/UnBunny.zip → UnBunny/UnBunny.exe ...}
ub = os.path.join(R, "achronia", "unbunny")
w(os.path.join(ub, "metadata.json"), json.dumps({"title": "UnBunny", "author": "Achronia"}))
w(os.path.join(ub, "cover.png"), PNG)
w(os.path.join(ub, "site.html"), "<html>itch</html>")
make_zip(os.path.join(ub, "files", "UnBunny.zip"),
         {"UnBunny/UnBunny.exe": "MZ-unbunny", "UnBunny/UnBunny_Data/level0": "L0"})
# aynı olayın ESKİ (düzleştirilmiş) düzeni: geliştirici kökünde metadata + mirror/Mirror
mi = os.path.join(R, "s")
w(os.path.join(mi, "metadata.json"), json.dumps({"title": "Mirror", "author": "S"}))
w(os.path.join(mi, "cover.png"), PNG)
make_zip(os.path.join(mi, "files", "mirror.zip"),
         {"Mirror/Mirror.exe": "MZ-mirror", "Mirror/Mirror_Data/a": "A"})
# 2) kökte dosya + alt klasör (Unity tipik)
rf = os.path.join(R, "rootfiles", "game")
w(os.path.join(rf, "metadata.json"), json.dumps({"title": "RootFiles"}))
make_zip(os.path.join(rf, "files", "b.zip"),
         {"RootGame.exe": "MZ", "RootGame_Data/x": "x", "UnityPlayer.dll": "d"})
# 3) tek sarmalayıcı zinciri A/B/C/Game.exe
ch = os.path.join(R, "chain")
w(os.path.join(ch, "metadata.json"), json.dumps({"title": "Chain"}))
make_zip(os.path.join(ch, "files", "c.zip"), {"A/B/C/Chain.exe": "MZ", "A/B/C/data.bin": "D"})
# 4) Unity adlandırması: exe adı _Data ile uyuşmuyor → MyGame.exe
un = os.path.join(R, "unityname")
w(os.path.join(un, "metadata.json"), json.dumps({"title": "U"}))
make_zip(os.path.join(un, "files", "u.zip"), {"build.exe": "MZ", "MyGame_Data/x": "x"})
# 5) Godot: tek exe + tek pck → pck adına; web dışa aktarımı (index.pck + index.html) dokunulmaz
gd = os.path.join(R, "godotname")
w(os.path.join(gd, "metadata.json"), json.dumps({"title": "G"}))
make_zip(os.path.join(gd, "files", "g.zip"), {"Export.exe": "MZ", "Gezegen.pck": "PCK"})
gw = os.path.join(R, "godotweb")
w(os.path.join(gw, "metadata.json"), json.dumps({"title": "GW"}))
make_zip(os.path.join(gw, "files", "g.zip"), {"Pixa.exe": "MZ", "index.pck": "P",
                                               "index.html": '<script src="index.js"></script>',
                                               "index.js": "x"})
# 6) web: dist/index.html + dist/assets (mutlak /assets yolları)
wb = os.path.join(R, "webdist")
w(os.path.join(wb, "metadata.json"), json.dumps({"title": "Web"}))
make_zip(os.path.join(wb, "files", "web.zip"), {
    "dist/index.html": '<script type="module" src="/assets/index-1.js"></script>'
                       '<link rel="stylesheet" href="/assets/index-2.css">',
    "dist/assets/index-1.js": "js", "dist/assets/index-2.css": "css"})
# 7) EKSİK web (ozgeee/yirtik-miras örneği: itch'e yalnız index.html yüklenmiş)
oz = os.path.join(R, "ozgeee")
w(os.path.join(oz, "metadata.json"), json.dumps({"title": "Yırtık Miras"}))
w(os.path.join(oz, "files", "index.html"),
  '<!doctype html><script type="module" crossorigin src="/assets/index-D13Q1Oaf.js"></script>'
  '<link rel="stylesheet" crossorigin href="/assets/index-Cufquv0H.css">')
# 8) bozuk zip → çıkarılamadı, arşiv SİLİNMEZ
bz = os.path.join(R, "corrupt")
w(os.path.join(bz, "metadata.json"), json.dumps({"title": "Corrupt"}))
w(os.path.join(bz, "files", "broken.zip"), b"PK\x03\x04garbage-not-a-zip" * 10)
# 9) zip kökünde cover.png + metadata.json (oyun dosyası!) → üzerine YAZILMAZ, ayrı klasöre
cv = os.path.join(R, "covercollide")
w(os.path.join(cv, "metadata.json"), json.dumps({"title": "Real Meta"}))
w(os.path.join(cv, "cover.png"), PNG)
make_zip(os.path.join(cv, "files", "build.zip"),
         {"cover.png": "GAME-ASSET", "metadata.json": "{\"game\":1}", "CC.exe": "MZ"})
# 10) zip-slip + mutlak yol + Türkçe UTF-8 (bayraksız) ad + aynı arşivde harf çakışması
zs = os.path.join(R, "zipslip")
w(os.path.join(zs, "metadata.json"), json.dumps({"title": "ZS"}))
os.makedirs(os.path.join(zs, "files"))
zpath2 = os.path.join(zs, "files", "evil.zip")
with zipfile.ZipFile(zpath2, "w") as z:
    z.writestr("Oyun.exe", "MZ")
    z.writestr("../../kacak.txt", "EVIL")
    z.writestr("/mutlak.txt", "EVIL")
    zi = zipfile.ZipInfo("Türkçe_ğüşıöç.txt")
    z.writestr(zi, "tr")
# bayraksız UTF-8 adı üret: ZipInfo adı cp437 ile kodlanır → baytları elle düzelt
with open(zpath2, "rb") as f:
    raw = f.read()
cp = "Türkçe_ğüşıöç.txt".encode("utf-8")
try:
    enc = "Türkçe_ğüşıöç.txt".encode("cp437")
except UnicodeEncodeError:
    enc = None
# Python, cp437'ye sığmayan adı UTF-8 bayrağıyla yazar; bayrağı (0x800) kaldırıp bayraksız
# UTF-8 durumunu taklit et (yerel ve merkezi başlıklarda genel amaçlı bit alanı)
raw = bytearray(raw)
for sig, off in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
    i = raw.find(sig)
    while i != -1:
        if raw[i + off + 1] & 0x08:
            raw[i + off + 1] &= ~0x08 & 0xFF
        i = raw.find(sig, i + 4)
with open(zpath2, "wb") as f:
    f.write(bytes(raw))
# 11) uzun yol (>260): derin klasörlü zip
lg = os.path.join(R, "longpath")
w(os.path.join(lg, "metadata.json"), json.dumps({"title": "Long"}))
deep = "/".join(["klasor_uzun_ad_%02d" % i for i in range(14)])
make_zip(os.path.join(lg, "files", "long.zip"), {"Long.exe": "MZ", deep + "/veri.bin": "DEEP"})
# 12) salt-okunur sarmalayıcı içeriği + salt-okunur arşiv
ro = os.path.join(R, "readonly")
w(os.path.join(ro, "metadata.json"), json.dumps({"title": "RO"}))
make_zip(os.path.join(ro, "files", "ro.zip"), {"Wrap/RO.exe": "MZ", "Wrap/ro.dat": "R"})
os.chmod(os.path.join(ro, "files", "ro.zip"), 0o444)
ro2 = os.path.join(R, "readonly2")
w(os.path.join(ro2, "metadata.json"), json.dumps({"title": "RO2"}))
w(os.path.join(ro2, "Wrap", "RO2.exe"), "MZ")
w(os.path.join(ro2, "Wrap", "Sub", "kilitli.dat"), "K")
os.chmod(os.path.join(ro2, "Wrap", "RO2.exe"), 0o444)
os.chmod(os.path.join(ro2, "Wrap", "Sub", "kilitli.dat"), 0o444)
# 13) iç içe zip (zip içinde zip, sarmalayıcıyla)
ns = os.path.join(R, "nested2")
w(os.path.join(ns, "metadata.json"), json.dumps({"title": "Nested2"}))
_in = io.BytesIO()
with zipfile.ZipFile(_in, "w") as z:
    z.writestr("Inner/Nest.exe", "MZ")
make_zip(os.path.join(ns, "files", "outer.zip"), {"pack/inner.zip": _in.getvalue()})
# 14) build içindeki arşiv (StreamingAssets) AÇILMAZ
sa = os.path.join(R, "streaming")
w(os.path.join(sa, "metadata.json"), json.dumps({"title": "SA"}))
w(os.path.join(sa, "SA.exe"), "MZ")
make_zip(os.path.join(sa, "SA_Data", "StreamingAssets", "levels.zip"), {"l1.txt": "1"})
# 15) kalıntı klasörler: yalnız .broken / boş → oyun sayılmaz, SİLİNMEZ
w(os.path.join(R, "ardkil", ".broken"), "no_exe")
os.makedirs(os.path.join(R, "bos_klasor"))

summary1, lines1 = organize(R)
games1, stale1 = scan(R)
check("hat: istisnasız bitti (errors=0)", summary1["errors"] == 0,
      str([l for l in lines1 if l[0] == "error" and "[SKIP]" not in l[1]]))

check("unbunny: oyun SİLİNMEDİ (exe + _Data var)",
      exists(ub, "UnBunny.exe") and exists(ub, "UnBunny_Data", "level0"), str(os.listdir(ub)))
check("unbunny: kimlik = geliştirici, oynanır", games1.get("achronia", {}).get("runnable") is True,
      str(games1.get("achronia")))
check("unbunny: metadata + kapak korunur, site.html temizlenir",
      exists(ub, "metadata.json") and exists(ub, "cover.png") and not exists(ub, "site.html"))
check("mirror/Mirror (eski düzen): oyun korunur",
      exists(mi, "Mirror.exe") and exists(mi, "Mirror_Data", "a") and games1["s"]["runnable"])
check("kökte dosya + alt klasör: yerinde", exists(rf, "RootGame.exe") and exists(rf, "RootGame_Data", "x"))
check("tek sarmalayıcı zinciri düzleşti", exists(ch, "Chain.exe") and exists(ch, "data.bin"),
      str(os.listdir(ch)))
check("Unity: exe _Data adına çevrildi", exists(un, "MyGame.exe") and not exists(un, "build.exe"))
check("Godot: exe pck adına çevrildi", exists(gd, "Gezegen.exe"))
check("Godot web dışa aktarımı yanında exe adı değişmez", exists(gw, "Pixa.exe"))
wg = games1.get("webdist", {})
check("web dist/: tam, oynanır", wg.get("platform") == "web" and wg.get("problem") is None
      and wg.get("runnable") is True, str({k: wg.get(k) for k in ("platform", "problem", "runnable")}))
og = games1.get("ozgeee", {})
check("eksik web: web_incomplete, oynanamaz", og.get("platform") == "web"
      and og.get("problem") == "web_incomplete" and og.get("runnable") is False,
      str({k: og.get(k) for k in ("platform", "problem", "detail")}))
check("eksik web: eksik dosyalar listelenir", "/assets/index-D13Q1Oaf.js" in (og.get("detail") or {}).get("missing", []))
cg = games1.get("corrupt", {})
check("bozuk zip: extract_failed", cg.get("problem") == "extract_failed", str(cg.get("problem")))
check("bozuk zip: arşiv yerinde", exists(bz, "files", "broken.zip"))
check("bozuk zip: .broken nedeni taşır",
      open(os.path.join(bz, ".broken"), encoding="utf-8").read() == "extract_failed")
check("çakışma: kökteki metadata.json ÜZERİNE YAZILMADI",
      json.load(open(os.path.join(cv, "metadata.json"), encoding="utf-8")).get("title") == "Real Meta")
check("çakışma: oyunun cover.png'si ayrı klasörde korundu",
      exists(cv, "build", "cover.png") and open(os.path.join(cv, "build", "cover.png")).read() == "GAME-ASSET",
      str(os.listdir(cv)))
check("çakışma: oyun yine oynanır", games1["covercollide"]["runnable"])
check("zip-slip: dışarı dosya yazılmadı",
      not exists(R, "kacak.txt") and not exists(os.path.dirname(R), "kacak.txt") and not os.path.exists("/mutlak.txt"))
check("zip-slip: güvenli üyeler çıkarıldı", exists(zs, "Oyun.exe"))
check("zip-slip: reddedilen üye var → arşiv SAKLANDI", exists(zs, "files", "evil.zip"))
check("bayraksız UTF-8 Türkçe ad doğru çözüldü", exists(zs, "Türkçe_ğüşıöç.txt"), str(os.listdir(zs)))
check("uzun yol (>260) çıkarıldı", exists(lg, *deep.split("/"), "veri.bin")
      and len(os.path.join(lg, *deep.split("/"), "veri.bin")) > 260)
check("uzun yol: arşiv silindi (tam çıkarma)", not exists(lg, "files", "long.zip"))
check("salt-okunur: düzleşti ve arşiv silindi", exists(ro, "RO.exe") and not exists(ro, "files"))
check("salt-okunur oyun dosyaları taşındı (kayıpsız)",
      exists(ro2, "RO2.exe") and exists(ro2, "Sub", "kilitli.dat") and not exists(ro2, "Wrap"))
check("iç içe zip (sarmalayıcıyla) açıldı", any(f == "Nest.exe" for _, _, fs in os.walk(ns) for f in fs)
      and games1["nested2"]["runnable"])
check("build içindeki arşiv açılmadı", exists(sa, "SA_Data", "StreamingAssets", "levels.zip")
      and not exists(sa, "SA_Data", "StreamingAssets", "l1.txt"))
check("kalıntılar oyun sayılmaz", "ardkil" not in games1 and "bos_klasor" not in games1
      and set(stale1) == {"ardkil", "bos_klasor"}, str(stale1))
check("kalıntılar silinmedi", exists(R, "ardkil", ".broken") and exists(R, "bos_klasor"))
check("çıkarma dizini artığı yok", not any(d.startswith(ORG.STAGING_PREFIX) or d.startswith(ORG.FLAT_PREFIX)
                                           for _, ds, _ in os.walk(R) for d in ds))

# İDEMPOTENTLİK: ikinci çalıştırma hiçbir şeyi değiştirmez / silmez
snap1 = snapshot(R)
time.sleep(0.05)
summary2, _ = organize(R)
snap2 = snapshot(R)
diff = {k for k in set(snap1) | set(snap2) if snap1.get(k, "yok") != snap2.get(k, "yok")}
check("idempotent: ikinci çalıştırma ağacı değiştirmedi", not diff, str(sorted(diff)[:8]))
check("idempotent: ikinci çalıştırmada düzeltme yok", summary2["fixed"] == 0, str(summary2))

# TAŞIMA HATASI ENJEKSİYONU: düzleştirme ortasında rename patlar → içerik korunur, geri alınır
inj = tempfile.mkdtemp(prefix="jd_inject_")
ig = os.path.join(inj, "dev", "oyun")
w(os.path.join(ig, "metadata.json"), json.dumps({"title": "Inj"}))
w(os.path.join(ig, "Wrap", "Inj.exe"), "MZ")
w(os.path.join(ig, "Wrap", "a.dat"), "A")
w(os.path.join(ig, "Wrap", "b.dat"), "B")
real_rename = ORG._rename
calls = {"n": 0}


def bad_rename(src, dst):
    calls["n"] += 1
    if calls["n"] == 3:           # sarmalayıcı adı + 1 öge taşındıktan sonra patla
        raise PermissionError("enjekte: dosya kilitli")
    return real_rename(src, dst)


ORG._rename = bad_rename
try:
    s_inj, l_inj = organize(inj)
finally:
    ORG._rename = real_rename
check("enjeksiyon: hata yutulmadı (rapora yazıldı)", s_inj["errors"] >= 1, str(s_inj))
check("enjeksiyon: geri alındı (sarmalayıcı eski adıyla, içerik tam)",
      sorted(os.listdir(os.path.join(ig, "Wrap"))) == ["Inj.exe", "a.dat", "b.dat"],
      str(os.listdir(ig)))
check("enjeksiyon: oyun hâlâ oynanır", scan(inj)[0]["dev"]["runnable"])
s_inj2, _ = organize(inj)    # hata geçince ikinci çalıştırma düzleştirir
check("enjeksiyon sonrası yeniden çalıştırma düzleştirir", exists(ig, "Inj.exe") and exists(ig, "b.dat"))

# ARŞİV BOMBASI SINIRI: sınır aşılırsa açılmaz, arşiv kalır
bomb = tempfile.mkdtemp(prefix="jd_bomb_")
bg = os.path.join(bomb, "bomb")
w(os.path.join(bg, "metadata.json"), json.dumps({"title": "Bomb"}))
make_zip(os.path.join(bg, "files", "b.zip"), {"Bomb.exe": "MZ" + "0" * 5000})
old_max = ORG.MAX_TOTAL_BYTES
ORG.MAX_TOTAL_BYTES = 1000
try:
    sb, lb = organize(bomb)
finally:
    ORG.MAX_TOTAL_BYTES = old_max
check("bomba sınırı: açılmadı, arşiv yerinde", not exists(bg, "Bomb.exe") and exists(bg, "files", "b.zip"))
check("bomba sınırı: neden log'da", any("too_large" in ln for _, ln in lb), str(lb[-3:]))

print("\n=== ORGANIZE TEST ===")
print("\n".join(log))
fails = sum(1 for l in log if l.startswith("FAIL"))
print(f"\n{len(log)-fails}/{len(log)} passed")
sys.exit(1 if fails else 0)
