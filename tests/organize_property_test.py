"""Özellik testi: "organize öncesi var olan HER oyun dosyası sonrasında da bir yerde var".

Rastgele itch benzeri klasör ağaçları üretilir (yeni <gel>/<slug>/ ve eski düzleştirilmiş düzen,
sarmalayıcı zincirleri, büyük/küçük harf çakışmaları — slug == zip kökü —, iç içe zip, bozuk
zip, kökte yan dosya adlarıyla çakışan oyun dosyaları). Her dosyanın içeriği benzersiz bir
kimlik taşır; arşiv üyeleri (iç içe dahil) de sayılır. Organize sonrası kimlik kümesi öncekini
KAPSAMALI. Aynı şey rastgele taşıma/silme HATASI enjekte edilerek de denenir; hatasız
çalıştırmada ikinci organize ağacı değiştirmemeli (idempotent).

Çalıştır: python tests/organize_property_test.py [tohum] [tur]
"""
import io
import os
import random
import re
import shutil
import sys
import tempfile
import zipfile

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_prop_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import organize as ORG  # noqa: E402

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261210
ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 40
NORT = {"java": None, "love": None}

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print(f"FAIL  {name}" + (f" — {extra}" if extra else ""))


_ID_RE = re.compile(rb"<<id:(\d+)>>")


class Gen:
    def __init__(self, rnd):
        self.r = rnd
        self.n = 0

    def payload(self):
        self.n += 1
        return f"<<id:{self.n}>>".encode() + bytes(self.r.randrange(256) for _ in range(self.r.randrange(0, 40)))

    def name(self, slug):
        pool = ["Game", "game", "GAME", slug, slug.upper(), slug.capitalize(), "Data", "data",
                "Oyun_Ğüş", "assets", "Assets", "cover.png", "metadata.json", "index.html",
                "a.txt", "A.TXT", "readme.md", "level0", "files", "Build"]
        return self.r.choice(pool)

    def tree(self, depth, slug, budget):
        """{ad: bytes | dict} — klasör ağacı (aynı düzeyde harf duyarsız benzersiz)."""
        out = {}
        for _ in range(self.r.randint(1, 4)):
            if budget[0] <= 0:
                break
            nm = self.name(slug)
            if any(k.lower() == nm.lower() for k in out):
                continue
            if depth > 0 and self.r.random() < 0.45:
                out[nm] = self.tree(depth - 1, slug, budget)
            else:
                ext = self.r.choice(["", ".exe", ".dat", ".pck", ".js"])
                fn = nm if "." in nm else nm + ext
                if any(k.lower() == fn.lower() for k in out):
                    continue
                out[fn] = self.payload()
                budget[0] -= 1
        return out

    def wrap_chain(self, t, slug):
        for _ in range(self.r.randint(0, 3)):
            t = {self.r.choice([slug, slug.capitalize(), slug.upper(), "Build", "Windows", "Game"]): t}
        return t


def write_tree(base, t):
    for k, v in t.items():
        p = os.path.join(base, k)
        if isinstance(v, dict):
            os.makedirs(p, exist_ok=True)
            write_tree(p, v)
        else:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(v)


def zip_bytes(t, prefix=""):
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as z:
        def add(pre, node):
            for k, v in node.items():
                if isinstance(v, dict):
                    add(pre + k + "/", v)
                else:
                    z.writestr(pre + k, v)
        add(prefix, t)
    return bio.getvalue()


def ids_in_bytes(b, name):
    if name.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                out = set()
                for i in z.infolist():
                    if not i.is_dir():
                        out |= ids_in_bytes(z.read(i), i.filename)
                return out
        except (zipfile.BadZipFile, OSError, RuntimeError, ValueError):
            pass
    return {int(m) for m in _ID_RE.findall(b[:64])}


def collect_ids(root):
    out = set()
    for r, ds, fs in os.walk(ORG.lp(root)):
        for f in fs:
            with open(os.path.join(r, f), "rb") as fh:
                out |= ids_in_bytes(fh.read(), f)
    return out


def snapshot(root):
    out = {}
    for r, ds, fs in os.walk(ORG.lp(root)):
        rel = os.path.relpath(ORG._unlp(r), root)
        for d in ds:
            out[os.path.join(rel, d) + "/"] = None
        for f in fs:
            st = os.stat(os.path.join(r, f))
            out[os.path.join(rel, f)] = (st.st_size, st.st_mtime_ns)
    return out


def build_games_dir(rnd, gen):
    root = tempfile.mkdtemp(prefix="jd_prop_games_")
    for gi in range(rnd.randint(2, 5)):
        slug = rnd.choice(["unbunny", "mirror", "oyun", "kandaki-taht", "pixa"]) + str(gi)
        dev = rnd.choice(["achronia", "ozgeee", "dev"]) + str(gi)
        legacy = rnd.random() < 0.4
        gdir = os.path.join(root, dev) if legacy else os.path.join(root, dev, slug)
        os.makedirs(gdir, exist_ok=True)
        with open(os.path.join(gdir, "metadata.json"), "wb") as f:
            f.write(b'{"title": "T"}')            # itch yan dosyası (oyun içeriği değil)
        if rnd.random() < 0.7:
            with open(os.path.join(gdir, "cover.png"), "wb") as f:
                f.write(gen.payload())            # kapak da korunmalı
        content = gen.wrap_chain(gen.tree(3, slug, [rnd.randint(1, 8)]), slug)
        mode = rnd.random()
        if mode < 0.45:      # tek zip yükleme (ör. slug == zip kökü)
            files = {slug.capitalize() + ".zip": zip_bytes(content)}
        elif mode < 0.6:     # iç içe zip
            inner = zip_bytes(content)
            files = {"outer.zip": zip_bytes({"pack": {"inner.zip": inner}})}
        elif mode < 0.7:     # iki yükleme (aynı kök adlı iki zip → çakışma)
            files = {"win.zip": zip_bytes(content),
                     "linux.zip": zip_bytes(gen.wrap_chain(gen.tree(2, slug, [3]), slug))}
        elif mode < 0.8:     # bozuk zip + düz exe
            files = {"bad.zip": b"PK\x03\x04" + gen.payload(), "Bare.exe": gen.payload()}
        else:                # arşivsiz, doğrudan klasör (eski indirme / elle bırakılmış)
            files = None
            write_tree(gdir, content)
        if files:
            fdir = os.path.join(gdir, "files")
            os.makedirs(fdir, exist_ok=True)
            for k, v in files.items():
                with open(os.path.join(fdir, k), "wb") as f:
                    f.write(v)
    # oyun dizinine doğrudan bırakılmış arşiv
    if rnd.random() < 0.3:
        with open(os.path.join(root, "Bare_Build.zip"), "wb") as f:
            f.write(zip_bytes(gen.wrap_chain(gen.tree(2, "bare", [3]), "bare")))
    return root


def faulty(real, rnd, p):
    def fn(*a, **k):
        if rnd.random() < p:
            raise PermissionError("enjekte edilen hata")
        return real(*a, **k)
    return fn


rnd = random.Random(SEED)
gen = Gen(rnd)
real_rename, real_remove, real_rmtree = ORG._rename, ORG._remove, ORG._rmtree
for i in range(ROUNDS):
    inject = i % 2 == 1
    root = build_games_dir(rnd, gen)
    before = collect_ids(root)
    if inject:
        frnd = random.Random(SEED * 1000 + i)
        ORG._rename = faulty(real_rename, frnd, 0.15)
        ORG._remove = faulty(real_remove, frnd, 0.15)
        ORG._rmtree = faulty(real_rmtree, frnd, 0.15)
    try:
        try:
            summary = ORG.organize_games(root, sevenzip=None, winrar=None, runtimes=NORT)
            crashed = None
        except Exception as e:        # organize_games asla fırlatmamalı
            summary, crashed = None, e
    finally:
        ORG._rename, ORG._remove, ORG._rmtree = real_rename, real_remove, real_rmtree
    after = collect_ids(root)
    lost = before - after
    tag = f"tur {i} ({'hata enjekte' if inject else 'temiz'}) {root}"
    chk(f"{tag}: istisna yok", crashed is None, repr(crashed))
    chk(f"{tag}: hiçbir oyun dosyası kaybolmadı", not lost, f"kayıp={sorted(lost)[:10]}")
    if inject:
        # hata geçtikten sonra temiz çalıştırma da kayıpsız olmalı
        ORG.organize_games(root, sevenzip=None, winrar=None, runtimes=NORT)
        chk(f"{tag}: hata sonrası temiz çalıştırma kayıpsız", not (before - collect_ids(root)))
    else:
        s1 = snapshot(root)
        s2_sum = ORG.organize_games(root, sevenzip=None, winrar=None, runtimes=NORT)
        s2 = snapshot(root)
        diff = sorted(k for k in set(s1) | set(s2) if s1.get(k, "-") != s2.get(k, "-"))
        chk(f"{tag}: idempotent (ikinci çalıştırma değiştirmez)", not diff and s2_sum["fixed"] == 0,
            str(diff[:6]) + " " + str(s2_sum))
        chk(f"{tag}: artık geçici dizin yok",
            not any(d.startswith((ORG.STAGING_PREFIX, ORG.FLAT_PREFIX))
                    for _, ds, _ in os.walk(ORG.lp(root)) for d in ds))
    if not F:
        shutil.rmtree(ORG.lp(root), ignore_errors=True)

print(f"\n=== ORGANIZE PROPERTY TEST (tohum {SEED}, {ROUNDS} tur, {gen.n} kimlikli dosya) ===")
print(f"{P}/{P + F} passed")
sys.exit(1 if F else 0)
