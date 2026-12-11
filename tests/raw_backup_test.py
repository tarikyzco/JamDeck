"""Ham indirme yedeği + yedekten geri yükleme (10. madde).

Yalnız sentetik zip arşivleri ve geçici klasörler; ağ yok, itch-dl yok (sahte Popen).
Run: python tests/raw_backup_test.py
"""
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import zipfile

ROOT = tempfile.mkdtemp(prefix="jd_rawbk_")
os.environ["LOCALAPPDATA"] = os.path.join(ROOT, "appdata")
os.makedirs(os.environ["LOCALAPPDATA"], exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import api as A            # noqa: E402
from backend import organize as ORG     # noqa: E402
from backend import raw_backup as RB    # noqa: E402

TMP = os.path.realpath(tempfile.gettempdir())
assert os.path.realpath(A.DATA_DIR).startswith(os.path.realpath(ROOT)), A.DATA_DIR

log = []


def check(name, ok, extra=""):
    log.append(("PASS" if ok else "FAIL") + f"  {name}" + (f" — {extra}" if extra else ""))


def make_zip(path, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for n, data in entries.items():
            z.writestr(n, data)


def seed(gd, names=("alpha", "beta", "gamma")):
    """itch-dl'ın bıraktığı ham hal: <oyun>/<oyun>.zip + metadata.json + cover.png"""
    for n in names:
        d = os.path.join(gd, n)
        make_zip(os.path.join(d, "files", n + "-win.zip"),
                 {f"{n}/{n}.exe": b"MZ" + n.encode() * 50, f"{n}/{n}_Data/level.dat": os.urandom(300)})
        with open(os.path.join(d, "metadata.json"), "w", encoding="utf-8") as f:
            json.dump({"title": n.title(), "author": "dev-" + n}, f)
        with open(os.path.join(d, "cover.png"), "wb") as f:
            f.write(b"\x89PNG" + n.encode())


def snapshot(gd):
    out = {}
    for r, _ds, fs in os.walk(ORG.lp(gd)):
        for f in fs:
            p = os.path.join(r, f)
            rel = os.path.relpath(ORG._unlp(p), gd).replace("\\", "/")
            with open(p, "rb") as fh:
                out[rel] = fh.read()
    return out


def fresh(tag):
    base = os.path.join(ROOT, tag)
    gd = os.path.join(base, "JamGames")
    os.makedirs(gd)
    return base, gd


def new_api(gd, keep=False):
    api = A.JamDeckAPI()
    events = []
    api._emit = lambda ev, p: events.append((ev, p))
    cfg = api._load_config()
    cfg.setdefault("paths", {})["gamesDir"] = gd
    cfg.setdefault("backup", {})["keep"] = keep
    api.saveConfig(cfg)
    assert os.path.realpath(gd).startswith(os.path.realpath(ROOT))
    return api, events


def organize(gd):
    return ORG.organize_games(gd, log=None, sevenzip=None, winrar=None, runtimes={})


# ------------------------------------------------------------------ 1. yol güvenliği
base, gd = fresh("paths")
check("yedek klasörü kardeş: <oyunklasörü>-yedek",
      RB.backup_dir_for(gd) == os.path.join(base, "JamGames-yedek"), RB.backup_dir_for(gd))


def refused(fn, code):
    try:
        fn()
    except RB.BackupError as e:
        return e.code == code, e.code
    return False, "no error"


for label, bd in (("oyun klasörünün kendisi", gd), ("oyun klasörünün içi", os.path.join(gd, "bk")),
                  ("büyük/küçük harf farklı içi", os.path.join(gd.upper(), "Yedek"))):
    ok, c = refused(lambda: RB.run_backup(gd, backup_dir=bd), "backup_inside_games")
    check(f"ret: yedek = {label}", ok, c)
    ok, c = refused(lambda: RB.run_restore(gd, backup_dir=bd), "backup_inside_games")
    check(f"geri yükleme ret: yedek = {label}", ok, c)
ok, c = refused(lambda: RB.run_backup(gd, backup_dir=base), "backup_inside_games")
check("ret: oyun klasörü yedeğin içinde (ebeveyn yedek seçilmiş)", ok, c)
for label, g in (("boş", ""), ("göreli", "JamGames"), ("olmayan", os.path.join(base, "yok")),
                 ("sürücü kökü", os.path.splitdrive(gd)[0] + "\\" if os.name == "nt" else "/")):
    ok, c = refused(lambda: RB.run_backup(g), "backup_bad_path")
    check(f"ret: oyun klasörü {label}", ok, c)
    ok, c = refused(lambda: RB.run_restore(g), "backup_bad_path")
    check(f"geri yükleme ret: oyun klasörü {label}", ok, c)
ok, c = refused(lambda: RB.run_backup(gd, backup_dir="yedek"), "backup_bad_path")
check("ret: göreli yedek yolu", ok, c)
ok, c = refused(lambda: RB.run_restore(gd), "backup_missing")
check("yedek yokken geri yükleme: backup_missing", ok, c)
for bad in ("..", "a/b", "C:x", ""):
    ok, c = refused(lambda: RB._safe_target(gd, bad), "restore_failed")
    check(f"girdi adı reddi {bad!r}", ok, c)

# ------------------------------------------------------------------ 2. indirme → yedek → çıkarma sırası
base, gd = fresh("chain")
api, ev = new_api(gd, keep=True)
raw_state = {}


class FakeProc:
    """itch-dl yerine: oyunları ham bırakır ve başarıyla biter."""
    def __init__(self, cmd, **kw):
        seed(gd)
        raw_state.update(snapshot(gd))
        self.stdout = io.StringIO("")
        self.returncode = 0
        self.pid = 4242

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


order = []
orig_backup, orig_org = api._backup_phase, api.organizeFiles


def spy_backup(g):
    order.append(("backup", "files" in "".join(os.listdir(os.path.join(gd, "alpha")))
                  and any(f.endswith(".zip") for f in os.listdir(os.path.join(gd, "alpha", "files")))))
    return orig_backup(g)


def spy_org():
    order.append(("organize", None))
    return {"ok": True}


api._backup_phase, api.organizeFiles = spy_backup, spy_org
real_popen = A.subprocess.Popen
A.subprocess.Popen = FakeProc
try:
    api.startDownload("https://itch.io/jam/test-jam", "DUMMY-KEY-123")
    t0 = time.time()
    while not any(e == "organize" for e, _ in order) and time.time() - t0 < 30:
        if any(e == "download:done" and not p.get("ok") for e, p in ev):
            break
        time.sleep(0.05)
finally:
    A.subprocess.Popen = real_popen
bd = RB.backup_dir_for(gd)
check("indirme bitti → önce yedek, sonra çıkarma", [o[0] for o in order] == ["backup", "organize"], order)
check("yedek anında arşivler henüz açılmamıştı", order and order[0][1] is True, order)
bsnap = {k: v for k, v in snapshot(bd).items() if k != RB.MANIFEST}
check("yedek = itch-dl'ın bıraktığı ham hal (birebir)", bsnap == raw_state, f"{len(bsnap)} vs {len(raw_state)}")
check("yedek oyun klasörünün dışında", not os.path.realpath(bd).startswith(os.path.realpath(gd) + os.sep))
names = [e for e, _ in ev]
check("ilerleme olayları: backup:start/progress/done", "backup:start" in names and "backup:progress" in names
      and "backup:done" in names, names)
done = [p for e, p in ev if e == "backup:done"][-1]
check("backup:done konum + boyut taşır", done.get("ok") and done.get("path") == bd and done.get("bytes", 0) > 0
      and done.get("entries") == 3, done)
check("API anahtarı yedek olaylarında/yolunda yok", "DUMMY-KEY-123" not in json.dumps(
    [p for e, p in ev if e.startswith("backup")]))

# anahtar KAPALI (varsayılan) → yedek yok, çıkarma yine zincirlenir
base2, gd2 = fresh("chain_off")
api2, ev2 = new_api(gd2, keep=False)
check("varsayılan: backup.keep = False", A.DEFAULT_CONFIG.get("backup", {}).get("keep") is False)
order2 = []
api2.organizeFiles = lambda: order2.append("organize") or {"ok": True}
def _fp2(cmd):
    seed(gd2)
    p = FakeProc.__new__(FakeProc)
    p.stdout, p.returncode, p.pid = io.StringIO(""), 0, 1
    return p


A.subprocess.Popen = lambda cmd, **kw: _fp2(cmd)
try:
    api2.startDownload("https://itch.io/jam/test-jam", "DUMMY")
    t0 = time.time()
    while not order2 and time.time() - t0 < 30:
        time.sleep(0.05)
finally:
    A.subprocess.Popen = real_popen
check("anahtar kapalı: yedek alınmaz, çıkarma çalışır",
      order2 == ["organize"] and not os.path.exists(RB.backup_dir_for(gd2))
      and not any(e.startswith("backup") for e, _ in ev2), (order2, [e for e, _ in ev2]))

# ------------------------------------------------------------------ 3. ikinci yedek hiçbir şey kopyalamaz
organize(gd)            # oyun klasörü artık açılmış (arşivler silindi)
check("düzenleme arşivleri sildi (ham kopya yalnız yedekte)",
      not any(f.endswith(".zip") for f in snapshot(gd)) and any(f.endswith(".zip") for f in snapshot(bd)))
organized_ref = snapshot(gd)
r2 = RB.run_backup(gd)
check("ikinci yedek: yeni dosya kopyalamaz, ham yedek bozulmaz",
      r2["ok"] and r2["copiedFiles"] == 0 and r2["entries"] == 0
      and {k: v for k, v in snapshot(bd).items() if k != RB.MANIFEST} == raw_state, r2)

# yarıda kalan yedek kaldığı yerden: manifestsiz, aynı boyutlu dosya atlanır
base3, gd3 = fresh("resume")
seed(gd3)
bd3 = RB.backup_dir_for(gd3)
os.makedirs(os.path.join(bd3, "alpha"))
shutil.copy2(os.path.join(gd3, "alpha", "metadata.json"), os.path.join(bd3, "alpha", "metadata.json"))
r3 = RB.run_backup(gd3)
check("yarım yedek sürer: aynı boyutlu dosya atlanır", r3["ok"] and r3["copiedFiles"] == 8, r3)
check("sürdürülen yedek eksiksiz", {k: v for k, v in snapshot(bd3).items() if k != RB.MANIFEST} == snapshot(gd3))
# yeni indirilen oyun → yalnız o kopyalanır
seed(gd3, ("delta",))
r4 = RB.run_backup(gd3)
check("sonradan eklenen oyun: yalnız o kopyalanır", r4["entries"] == 1 and r4["copiedFiles"] == 3, r4)

# ------------------------------------------------------------------ 4. geri yükleme = aynı düzenleme sonucu
api, ev = new_api(gd)
with open(os.path.join(gd, "zeta_manual.txt"), "w") as f:      # yedekte olmayan girdi
    f.write("dokunma")
os.makedirs(os.path.join(gd, "omega"))
with open(os.path.join(gd, "omega", "game.exe"), "wb") as f:
    f.write(b"MZomega")
untouched = {k: v for k, v in snapshot(gd).items() if k.startswith(("zeta", "omega"))}
r = api.restoreFromBackup(wait=True)
after = snapshot(gd)
check("geri yükleme: ok + 3 oyun", r.get("ok") and r.get("restored") == 3, r)
check("geri yükleme + düzenleme = ilk düzenleme sonucu (birebir)",
      {k: v for k, v in after.items() if not k.startswith(("zeta", "omega"))} == organized_ref,
      sorted(set(after) ^ set(organized_ref))[:6])
check("yedekte olmayan oyunlara dokunulmadı",
      {k: v for k, v in after.items() if k.startswith(("zeta", "omega"))} == untouched)
check("geçici klasör artığı yok", not [n for n in os.listdir(gd) if n.startswith(ORG.STAGING_PREFIX)])
check("restore olayları", [e for e, _ in ev if e.startswith("restore:")][:1] == ["restore:start"]
      and any(e == "restore:done" for e, _ in ev) and any(e == "organize:done" for e, _ in ev))
check("geri yükleme ağ/API anahtarı istemez (itch-dl çağrılmadı)", api._active_process is None)

# ------------------------------------------------------------------ 5. bilerek bozulan çıkarmadan sonra
for n in ("alpha", "beta"):
    shutil.rmtree(os.path.join(gd, n))
    os.makedirs(os.path.join(gd, n))
    with open(os.path.join(gd, n, "broken.txt"), "w") as f:
        f.write("yarım")
with open(os.path.join(gd, "gamma", "metadata.json"), "w") as f:
    f.write("{bozuk")
r = api.restoreFromBackup(wait=True)
check("bozuk çıkarmadan sonra geri yükleme aynı sonucu verir",
      r.get("ok") and {k: v for k, v in snapshot(gd).items() if not k.startswith(("zeta", "omega"))} == organized_ref)

# ------------------------------------------------------------------ 6. iptal ortada → tutarlı durum
pre = snapshot(gd)
calls = {"n": 0}
real_copy = shutil.copy2


def slow_copy(src, dst, *a, **k):
    calls["n"] += 1
    if calls["n"] == 5:           # 2. oyunun (beta) kopyası sırasında iptal
        api._cancel_dl = True
    return real_copy(src, dst, *a, **k)


RB.shutil.copy2 = slow_copy
try:
    api._cancel_dl = False
    res = {}
    t = threading.Thread(target=lambda: res.update(RB.run_restore(gd, cancel=lambda: api._cancel_dl)))
    t.start()
    t.join(60)
finally:
    RB.shutil.copy2 = real_copy
post = snapshot(gd)
check("iptal: sonuç cancelled, yalnız ilk oyun değişti", res.get("cancelled") and res.get("restored") == ["alpha"], res)


def sub(snap, n):
    return {k: v for k, v in snap.items() if k.startswith(n + "/")}


check("iptal: alpha ham hale döndü", sub(post, "alpha") == sub(raw_state, "alpha"))
check("iptal: beta ve gamma eski (düzenlenmiş) halinde, yarım kopya yok",
      sub(post, "beta") == sub(pre, "beta") and sub(post, "gamma") == sub(pre, "gamma"))
check("iptal: geçici klasör artığı yok", not [n for n in os.listdir(gd) if n.startswith(ORG.STAGING_PREFIX)])
r = api.restoreFromBackup(wait=True)
check("iptalden sonra yeniden geri yükleme tamamlanır",
      r.get("ok") and {k: v for k, v in snapshot(gd).items() if not k.startswith(("zeta", "omega"))} == organized_ref)

# API iptali: restoreFromBackup (iş parçacığı) + cancelDownload → çıkarma başlamaz
ev.clear()
api._cancel_dl = False
gate = threading.Event()


def gated_copy(src, dst, *a, **k):
    gate.wait(10)
    return real_copy(src, dst, *a, **k)


RB.shutil.copy2 = gated_copy
try:
    api.restoreFromBackup()
    time.sleep(0.2)
    api.cancelDownload()
    gate.set()
    t0 = time.time()
    while not any(e == "restore:done" for e, _ in ev) and time.time() - t0 < 30:
        time.sleep(0.05)
finally:
    RB.shutil.copy2 = real_copy
time.sleep(0.3)
dn = [p for e, p in ev if e == "restore:done"]
check("cancelDownload geri yüklemeyi durdurur; çıkarma başlamaz",
      dn and dn[0].get("cancelled") and not any(e == "organize:done" for e, _ in ev), (dn, [e for e, _ in ev]))

# ------------------------------------------------------------------ 7. hata: yer yok / izin yok — indirilenler kaybolmaz
base5, gd5 = fresh("nospace")
seed(gd5)
before5 = snapshot(gd5)
real_du = RB.shutil.disk_usage
RB.shutil.disk_usage = lambda p: real_du(p)._replace(free=10)
try:
    ok, c = refused(lambda: RB.run_backup(gd5), "backup_no_space")
finally:
    RB.shutil.disk_usage = real_du
check("yer yok: backup_no_space", ok, c)
check("yer yok: oyun klasörü aynen duruyor", snapshot(gd5) == before5)


def denied(*a, **k):
    raise PermissionError(13, "Access is denied")


RB.shutil.copy2 = denied
try:
    ok, c = refused(lambda: RB.run_backup(gd5), "backup_no_permission")
finally:
    RB.shutil.copy2 = real_copy
check("izin yok: backup_no_permission", ok, c)
check("başarısız yedek 'yedek var' sayılmaz / geri yüklenmez", RB.backup_info(gd5)["exists"] is False
      and refused(lambda: RB.run_restore(gd5), "backup_missing")[0])


def enospc(*a, **k):
    raise OSError(28, "No space left on device")


RB.shutil.copy2 = enospc
try:
    ok, c = refused(lambda: RB.run_backup(gd5), "backup_no_space")
finally:
    RB.shutil.copy2 = real_copy
check("kopya sırasında ENOSPC: backup_no_space", ok, c)
check("hatalardan sonra oyun klasörü aynen duruyor", snapshot(gd5) == before5)

# zincirde yedek başarısız → çıkarma başlamaz (arşivler silinmez)
api5, ev5 = new_api(gd5, keep=True)
started = []
api5.organizeFiles = lambda: started.append(1) or {"ok": True}
RB.shutil.disk_usage = lambda p: real_du(p)._replace(free=10)
try:
    res5 = api5._backup_phase(gd5)
finally:
    RB.shutil.disk_usage = real_du
d5 = [p for e, p in ev5 if e == "backup:done"][-1]
check("_backup_phase hata kodu döndürür ve olay yayınlar", res5 == {"ok": False, "error": "backup_no_space"}
      and d5.get("error") == "backup_no_space", (res5, d5))

# meşgul: düzenleme sürerken geri yükleme reddedilir
api5._organize_lock = threading.Lock()
api5._organize_lock.acquire()
check("düzenleme sürerken geri yükleme: restore_busy", api5.restoreFromBackup().get("error") == "restore_busy")
api5._organize_lock.release()

# getBackupInfo (ayar dosyası tek: oyun klasörünü yeniden "chain"e çevir)
api, ev = new_api(gd)
info = api.getBackupInfo()
check("getBackupInfo: konum, boyut, anahtar", info.get("path") == RB.backup_dir_for(gd) and info.get("exists")
      and info.get("bytes", 0) > 0 and info.get("keep") is False, info)

# eski ayar dosyası (backup anahtarı yok) çalışır
cfgp = A.CONFIG_FILE
with open(cfgp, "r", encoding="utf-8") as f:
    c = json.load(f)
c.pop("backup", None)
with open(cfgp, "w", encoding="utf-8") as f:
    json.dump(c, f)
check("eski ayarlar (backup yok) → keep False", api._backup_enabled() is False
      and api._load_config().get("backup", {}).get("keep") is False)

# 7 dil
for lang in ("tr", "en", "fr", "de", "es", "pt", "ja"):
    sec = A.i18n_section("app", lang)
    keys = ("dl_backup_keep", "dl_backup_hint", "dl_restore", "dl_restore_title", "dl_restore_body",
            "stage_backup", "stage_restore", "dl_backup_where", "backup_no_space", "backup_no_permission",
            "backup_inside_games", "backup_bad_path", "backup_missing", "backup_failed", "restore_failed",
            "restore_busy")
    miss = [k for k in keys if not str(sec.get(k) or "").strip()]
    check(f"i18n {lang}: yedek/geri yükleme metinleri", not miss, miss)

shutil.rmtree(ROOT, ignore_errors=True)
for line in log:
    print(line)
fails = [l for l in log if l.startswith("FAIL")]
print(f"{len(log) - len(fails)}/{len(log)} passed")
sys.exit(1 if fails else 0)
