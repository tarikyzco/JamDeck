"""Ham indirme yedeği + yedekten geri yükleme (indirmeden yeniden test için).

İndirme biter bitmez çıkarma zincirlenir ve organize.py tamamen açılan arşivi siler; ham kopya kalmaz.
Bu modül:
  * run_backup  — oyun klasöründeki her üst düzey girdiyi (itch-dl'ın bıraktığı haliyle: arşivler,
    metadata.json, kapak…) oyun klasörünün KARDEŞİ olan "<oyunklasörü>-yedek" klasörüne kopyalar.
    Kaldığı yerden sürer / tekrar çalıştırılabilir: aynı boyuttaki dosya atlanır; bir kez tamamlanan
    girdi manifestte işaretlenir ve bir daha kopyalanmaz (yedek HAM kalır — sonradan açılmış hali
    yedeğin üstüne yazılmaz).
  * run_restore — yedekteki her girdi için oyun klasöründeki aynı adlı klasörü ham kopyayla DEĞİŞTİRİR
    (önce geçici klasöre kopyalanır, sonra yer değiştirilir: iptal/hata her girdiyi ya eski ya yeni
    halinde bırakır). Yedekte olmayan oyunlara dokunulmaz. Ağ / API anahtarı gerekmez.

Güvenlik: yedek klasörü oyun klasörünün içinde ya da kendisi olamaz; silme YALNIZ oyun klasörünün
doğrudan altındaki, yedekte adı geçen girdiye (ya da kendi geçici klasörümüze) yapılır; yollar mutlak,
var olan ve beklenen ebeveynin altında olmalı. Uzun yol / tuhaf adlar organize.lp() ile.
"""
import errno
import json
import os
import shutil
import threading
import time

try:
    from backend import organize as ORG
except ImportError:  # backend/ doğrudan sys.path'teyse
    import organize as ORG

BACKUP_SUFFIX = "-yedek"
MANIFEST = ".jamdeck-yedek.json"          # yedek kökünde; geri yüklemede girdi sayılmaz
RESTORE_TMP = ORG.STAGING_PREFIX + "restore_"   # organize geçiş 0 artığı temizler, tarayıcı görmez
RESTORE_OLD = ORG.STAGING_PREFIX + "old_"
_SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}
_LOCK = threading.Lock()                  # aynı anda tek yedek/geri yükleme


class BackupError(Exception):
    """code: backup_bad_path | backup_inside_games | backup_missing | backup_no_space |
    backup_no_permission | backup_failed | restore_failed | busy"""

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = str(detail)[:400]


def _norm(p):
    return os.path.normcase(os.path.realpath(os.path.abspath(p)))


def _is_within(child, parent):
    c, p = _norm(child), _norm(parent)
    try:
        return os.path.commonpath([c, p]) == p
    except ValueError:      # farklı sürücüler
        return False


def _games_root(games_dir):
    """Oyun klasörü: boş değil, mutlak, var olan bir klasör, sürücü kökü değil."""
    gd = str(games_dir or "").strip()
    if not gd or not os.path.isabs(gd):
        raise BackupError("backup_bad_path", gd)
    gd = os.path.abspath(gd)
    if not ORG._isdir(gd):
        raise BackupError("backup_bad_path", gd)
    if os.path.dirname(gd.rstrip("\\/")) in ("", gd.rstrip("\\/")) or os.path.dirname(gd) == gd:
        raise BackupError("backup_bad_path", gd)          # C:\ gibi kök
    return gd


def backup_dir_for(games_dir):
    """<ebeveyn>/<oyunklasörü>-yedek (kardeş). İçinde ya da aynı olamaz."""
    gd = _games_root(games_dir)
    bd = os.path.join(os.path.dirname(gd.rstrip("\\/")), os.path.basename(gd.rstrip("\\/")) + BACKUP_SUFFIX)
    check_paths(gd, bd)
    return bd


def check_paths(games_dir, backup_dir):
    gd = _games_root(games_dir)
    bd = str(backup_dir or "").strip()
    if not bd or not os.path.isabs(bd):
        raise BackupError("backup_bad_path", bd)
    if _norm(bd) == _norm(gd) or _is_within(bd, gd):
        raise BackupError("backup_inside_games", bd)
    if _is_within(gd, bd):            # oyun klasörü yedeğin içinde: geri yükleme kendi üstüne yazar
        raise BackupError("backup_inside_games", bd)
    return gd, os.path.abspath(bd)


def _entries(root, exclude=()):
    try:
        names = sorted(ORG._listdir(root))
    except FileNotFoundError:
        return []
    return [n for n in names if n not in exclude and not n.startswith(ORG.STAGING_PREFIX)
            and n.lower() not in _SKIP_NAMES]


def _load_manifest(bd):
    try:
        with open(ORG.lp(os.path.join(bd, MANIFEST)), "r", encoding="utf-8") as f:
            data = json.load(f)
        done = data.get("complete") if isinstance(data, dict) else None
        return {"complete": [x for x in (done or []) if isinstance(x, str)]}
    except (OSError, ValueError):
        return {"complete": []}


def _save_manifest(bd, man):
    p = os.path.join(bd, MANIFEST)
    tmp = p + ".%d.tmp" % threading.get_ident()
    with open(ORG.lp(tmp), "w", encoding="utf-8") as f:
        json.dump({"complete": sorted(set(man["complete"])), "ts": int(time.time())}, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(ORG.lp(tmp), ORG.lp(p))


def _files_of(src):
    """(göreli yol, boyut) listesi; tek dosya girdisi de olur."""
    if ORG._isfile(src):
        return [("", ORG._getsize(src))]
    out = []
    for r, _ds, fs in ORG._walk(src):
        for f in fs:
            full = os.path.join(r, f)
            out.append((os.path.relpath(full, src), ORG._getsize(full)))
    return out


def _classify_oserror(e, fallback):
    if getattr(e, "errno", None) == errno.ENOSPC or getattr(e, "winerror", None) in (39, 112):
        return "backup_no_space"
    if isinstance(e, PermissionError) or getattr(e, "winerror", None) == 5:
        return "backup_no_permission"
    return fallback


def _copy_file(src, dst):
    ORG._makedirs(os.path.dirname(dst))
    shutil.copy2(ORG.lp(src), ORG.lp(dst))


def _dir_bytes(root):
    n = 0
    for _r, _ds, fs in ORG._walk(root):
        for f in fs:
            n += ORG._getsize(os.path.join(_r, f))
    return n


def complete_entries(bd):
    """Yedekte TAMAMLANMIŞ girdiler (manifestte işaretli ve diskte var). Yarım kalan bir
    yedeğin eksik kopyası asla geri yüklenmez / "yedek var" sayılmaz."""
    if not ORG._isdir(bd):
        return []
    present = set(_entries(bd, exclude=(MANIFEST,)))
    return [n for n in _load_manifest(bd)["complete"] if n in present]


def backup_info(games_dir):
    """{path, exists, entries, bytes} — ekranda konum ve boyut. Yol geçersizse path None."""
    try:
        bd = backup_dir_for(games_dir)
    except BackupError as e:
        return {"path": None, "exists": False, "entries": 0, "bytes": 0, "error": e.code}
    if not ORG._isdir(bd):
        return {"path": bd, "exists": False, "entries": 0, "bytes": 0}
    ents = complete_entries(bd)
    return {"path": bd, "exists": bool(ents), "entries": len(ents), "bytes": _dir_bytes(bd)}


def run_backup(games_dir, backup_dir=None, progress=None, log=None, cancel=None):
    """Ham yedek. Dönüş: {ok, path, entries, copiedFiles, copiedBytes, skippedEntries, cancelled}.
    Hata: BackupError (oyun klasörüne hiçbir durumda dokunulmaz — yalnız okunur)."""
    progress = progress or (lambda *a: None)
    log = log or (lambda lvl, line: None)
    cancel = cancel or (lambda: False)
    if not _LOCK.acquire(blocking=False):
        raise BackupError("busy")
    try:
        gd = _games_root(games_dir)
        bd = backup_dir or backup_dir_for(gd)
        gd, bd = check_paths(gd, bd)
        try:
            ORG._makedirs(bd)
        except OSError as e:
            raise BackupError(_classify_oserror(e, "backup_no_permission"), e)
        man = _load_manifest(bd)
        done = set(man["complete"])
        todo = [n for n in _entries(gd) if n not in done]
        skipped = len(_entries(gd)) - len(todo)
        # yer denetimi önceden: kopyalanacak toplam (aynı boyutta olanlar hariç)
        plan, need = [], 0
        for name in todo:
            src = os.path.join(gd, name)
            files = []
            for rel, size in _files_of(src):
                dst = os.path.join(bd, name, rel) if rel else os.path.join(bd, name)
                if ORG._isfile(dst) and ORG._getsize(dst) == size:
                    continue
                files.append((os.path.join(src, rel) if rel else src, dst, size))
                need += size
            plan.append((name, files, ORG._isdir(src)))
        try:
            free = shutil.disk_usage(ORG.lp(bd)).free
        except OSError:
            free = None
        if free is not None and need > free:
            raise BackupError("backup_no_space", f"need={need} free={free}")
        total = len(plan)
        copied_files = copied_bytes = 0
        log("info", f"Backup → {bd} ({total} new, {skipped} already backed up)")
        for i, (name, files, is_dir) in enumerate(plan, 1):
            if cancel():
                return {"ok": False, "cancelled": True, "path": bd, "entries": i - 1,
                        "copiedFiles": copied_files, "copiedBytes": copied_bytes, "skippedEntries": skipped}
            progress(i, total, name)
            try:
                if is_dir:
                    ORG._makedirs(os.path.join(bd, name))
                for src, dst, size in files:
                    if cancel():
                        return {"ok": False, "cancelled": True, "path": bd, "entries": i - 1,
                                "copiedFiles": copied_files, "copiedBytes": copied_bytes, "skippedEntries": skipped}
                    _copy_file(src, dst)
                    copied_files += 1
                    copied_bytes += size
                done.add(name)
                man["complete"] = sorted(done)
                _save_manifest(bd, man)
            except OSError as e:
                raise BackupError(_classify_oserror(e, "backup_failed"), f"{name}: {e}")
        if total:
            log("success", f"Backup ✓ {copied_files} file(s), {copied_bytes} bytes")
        return {"ok": True, "cancelled": False, "path": bd, "entries": total, "copiedFiles": copied_files,
                "copiedBytes": copied_bytes, "skippedEntries": skipped}
    finally:
        _LOCK.release()


def _safe_target(gd, name):
    """Oyun klasörünün DOĞRUDAN altındaki girdi; başka hiçbir yol üretilmez."""
    if not name or name in (".", "..") or "/" in name or "\\" in name or ":" in name:
        raise BackupError("restore_failed", f"bad entry {name!r}")
    t = os.path.join(gd, name)
    if _norm(os.path.dirname(t)) != _norm(gd):
        raise BackupError("restore_failed", f"bad entry {name!r}")
    return t


def _remove_entry(path, gd):
    """Yalnız gd'nin doğrudan altındaki bir girdiyi siler (assert'li)."""
    assert os.path.isabs(path) and _norm(os.path.dirname(path)) == _norm(gd) and _norm(path) != _norm(gd), path
    if ORG._isdir(path):
        ORG._rmtree(path)
        if ORG._exists(path):
            raise OSError(f"could not remove {path}")
    elif ORG._exists(path):
        ORG._remove(path)


def _copy_entry(src, dst, cancel):
    """src (klasör ya da dosya) → dst; iptalde False."""
    if ORG._isfile(src):
        _copy_file(src, dst)
        return True
    ORG._makedirs(dst)
    for r, _ds, fs in ORG._walk(src):
        rel = os.path.relpath(r, src)
        tdir = dst if rel == "." else os.path.join(dst, rel)
        ORG._makedirs(tdir)
        for f in fs:
            if cancel():
                return False
            shutil.copy2(ORG.lp(os.path.join(r, f)), ORG.lp(os.path.join(tdir, f)))
    return True


def run_restore(games_dir, backup_dir=None, progress=None, log=None, cancel=None):
    """Yedekteki her girdi → oyun klasöründe aynı adlı girdiyi ham kopyayla değiştir.
    Dönüş: {ok, restored:[ad], cancelled, path}. Çıkarma/düzenleme ÇAĞIRAN tarafından başlatılır."""
    progress = progress or (lambda *a: None)
    log = log or (lambda lvl, line: None)
    cancel = cancel or (lambda: False)
    if not _LOCK.acquire(blocking=False):
        raise BackupError("busy")
    try:
        gd = _games_root(games_dir)
        bd = backup_dir or backup_dir_for(gd)
        gd, bd = check_paths(gd, bd)
        names = sorted(complete_entries(bd))
        if not names:
            raise BackupError("backup_missing", bd)
        restored = []
        total = len(names)
        log("info", f"Restore ← {bd} ({total})")
        for i, name in enumerate(names, 1):
            if cancel():
                return {"ok": False, "cancelled": True, "restored": restored, "path": bd}
            progress(i, total, name)
            target = _safe_target(gd, name)
            tmp = _safe_target(gd, RESTORE_TMP + name)
            old = _safe_target(gd, RESTORE_OLD + name)
            try:
                for leftover in (tmp, old):
                    if ORG._exists(leftover):
                        _remove_entry(leftover, gd)
                if not _copy_entry(os.path.join(bd, name), tmp, cancel):
                    _remove_entry(tmp, gd)            # yarım kopya; hedefe dokunulmadı
                    return {"ok": False, "cancelled": True, "restored": restored, "path": bd}
                # yer değiştir: hedef → old, tmp → hedef, old sil. Ortada hata → eski geri konur.
                had = ORG._exists(target)
                if had:
                    ORG._rename(target, old)
                try:
                    ORG._rename(tmp, target)
                except OSError:
                    if had:
                        ORG._rename(old, target)
                    raise
                if had:
                    try:
                        _remove_entry(old, gd)
                    except OSError as e:          # artık: organize geçiş 0 temizler
                        log("warning", f"could not remove old copy of {name}: {e}")
                restored.append(name)
                log("info", f"[RESTORE] {name}")
            except BackupError:
                raise
            except OSError as e:
                try:
                    if ORG._exists(tmp):
                        _remove_entry(tmp, gd)
                except OSError:
                    pass
                raise BackupError(_classify_oserror(e, "restore_failed"), f"{name}: {e}")
        return {"ok": True, "cancelled": False, "restored": restored, "path": bd}
    finally:
        _LOCK.release()
