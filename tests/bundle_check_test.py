"""Paket denetimi (tools/bundle_check.py): dışlanan paket sızıntısı ve boyut sınırı yakalanır.
Çalıştır: python tests/bundle_check_test.py  (repo kökünden)"""
import os
import sys
import tempfile

sys.path.insert(0, "tools")
import bundle_check as BC  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)) if extra else ""))


def make(root, names, big=None):
    d = os.path.join(root, "JamDeck")
    os.makedirs(os.path.join(d, "_internal"))
    open(os.path.join(d, "JamDeck.exe"), "wb").close()
    for n in names:
        if n.endswith(".dll") or n.endswith(".pyd"):
            open(os.path.join(d, "_internal", n), "wb").close()
        else:
            os.makedirs(os.path.join(d, "_internal", n))
    if big:
        with open(os.path.join(d, "_internal", "big.bin"), "wb") as f:
            f.truncate(big)
    return d


ex = BC.excluded_names("JamDeck.spec")
chk("spec: dışlama listesi okunur", len(ex) > 30, len(ex))
for must in ("numba", "llvmlite", "pandas", "numpy", "botocore", "PIL"):
    chk("spec: %s dışlanmış" % must, must in ex)
for keep in ("openpyxl", "py7zr", "requests", "lxml", "bs4", "tqdm", "webview", "psutil", "cryptography",
             "Cryptodome", "fontTools", "tkinter", "itch_dl", "certifi", "brotli", "multiprocessing"):
    chk("spec: %s dışlanMAmış (uygulama kullanıyor)" % keep, keep not in ex)

t = tempfile.mkdtemp(prefix="jd_bc_")
ok_dir = make(os.path.join(t, "a"), ["lxml", "cryptography", "python312.dll", "h2-4.3.0.dist-info"])
pr, total, _ = BC.check(ok_dir, toc=os.path.join(t, "yok.toc"))
chk("temiz paket: sorun yok", pr == [], pr)

leak = make(os.path.join(t, "b"), ["lxml", "pandas", "numpy.libs", "llvmlite"])
pr, _, _ = BC.check(leak, toc=os.path.join(t, "yok.toc"))
chk("sızıntı: pandas/numpy/llvmlite yakalanır", len(pr) == 1 and all(n in pr[0] for n in ("pandas", "numpy", "llvmlite")), pr)

toc = os.path.join(t, "pyz.toc")
with open(toc, "w", encoding="utf-8") as f:
    f.write("[('openpyxl.cell', 'x', 'PYMODULE'),\n ('pydantic.main', 'y', 'PYMODULE')]\n")
pr, _, _ = BC.check(ok_dir, toc=toc)
chk("sızıntı: arşivdeki saf Python paketi (pydantic) yakalanır", len(pr) == 1 and "pydantic" in pr[0], pr)

fat = make(os.path.join(t, "c"), ["lxml"], big=3 * 1048576)
pr, total, sizes = BC.check(fat, toc=os.path.join(t, "yok.toc"), max_mb=2)
chk("boyut sınırı aşımı yakalanır", len(pr) == 1 and "sınır" in pr[0], pr)
chk("en büyük girdi raporlanır", sizes and sizes[0][1] == "big.bin", sizes[:1])

pr, _, _ = BC.check(os.path.join(t, "yok"))
chk("paket yoksa sorun bildirilir", len(pr) == 1, pr)

print("\n%d/%d passed" % (P, P + F))
sys.exit(1 if F else 0)
