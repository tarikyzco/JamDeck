"""Derlenen paketin (dist/JamDeck) şişmediğini doğrular. build_release.ps1 pyinstaller'dan sonra çağırır.

PyInstaller, bağımlılıkların isteğe bağlı importlarını izleyip derleme makinesinde kurulu ne varsa
pakete koyar; v3.1.1'e kadar paket bu yüzden ~280 MB'tı (pandas, numba/llvmlite, botocore…), oysa
uygulamanın gerçek ihtiyacı ~60 MB. Bu denetim iki şeyi yakalar:
  1) JamDeck.spec içindeki _excludes listesinden bir paket yine de pakete girmişse,
  2) paket beklenen boyutu aşmışsa (makineye yeni kurulan bir kitaplık içeri sızmıştır →
     en büyük klasörler yazdırılır; sızanı _excludes listesine ekleyin).
Çalıştır: python tools/bundle_check.py [dist/JamDeck]   → sorun varsa çıkış kodu 1
"""
import os
import re
import sys

MAX_MB = 90          # ölçülen: 62 MB (Aralık 2026); pay, bağımlılık güncellemeleri için


def excluded_names(spec_path):
    src = open(spec_path, encoding="utf-8").read()
    body = src.split("_excludes = [", 1)[1].split("]", 1)[0]
    body = "\n".join(line.split("#", 1)[0] for line in body.splitlines())
    return sorted(set(re.findall(r"'([A-Za-z0-9_]+)'", body)))


def dir_bytes(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def pyz_tops(toc_path):
    tops = set()
    try:
        for line in open(toc_path, encoding="utf-8", errors="replace"):
            m = re.match(r"\s*\('([^']+)'", line)
            if m:
                tops.add(m.group(1).split(".")[0])
    except OSError:
        pass
    return tops


def check(dist, spec="JamDeck.spec", toc="build/JamDeck/PYZ-00.toc", max_mb=MAX_MB):
    """→ (sorunlar listesi, toplam MB, en büyük 8 girdi)"""
    problems = []
    internal = os.path.join(dist, "_internal")
    if not os.path.isfile(os.path.join(dist, "JamDeck.exe")) or not os.path.isdir(internal):
        return ["paket bulunamadı: " + dist], 0.0, []
    # *.dist-info yalnız sürüm bilgisidir (birkaç KB), paketin kendisi değil
    on_disk = {n.split(".")[0] for n in os.listdir(internal) if not n.endswith(".dist-info")}
    leaked = [n for n in excluded_names(spec) if n in on_disk or n in pyz_tops(toc)]
    if leaked:
        problems.append("dışlanan paket(ler) pakette: " + ", ".join(leaked))
    sizes = sorted(((dir_bytes(os.path.join(internal, n)) if os.path.isdir(os.path.join(internal, n))
                     else os.path.getsize(os.path.join(internal, n)), n) for n in os.listdir(internal)),
                   reverse=True)[:8]
    total = dir_bytes(dist) / 1048576
    if total > max_mb:
        problems.append("paket %.0f MB, sınır %d MB" % (total, max_mb))
    return problems, total, sizes


if __name__ == "__main__":
    dist = sys.argv[1] if len(sys.argv) > 1 else os.path.join("dist", "JamDeck")
    problems, total, sizes = check(dist)
    print("paket: %.1f MB" % total)
    if problems:
        for p in problems:
            print("SORUN: " + p)
        for b, n in sizes:
            print("  %6.1f MB  %s" % (b / 1048576, n))
        sys.exit(1)
    print("paket denetimi tamam")
