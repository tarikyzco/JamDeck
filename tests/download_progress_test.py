"""İndir ekranı "Bu indirme" listesi: itch-dl çıktısından oyun sırası + konsol temizliği.

Gerçek itch-dl (tqdm + logging) çıktı biçimi: dış "Games: n/N" çubuğu TAMAMLANAN oyun sayısıdır,
dosya çubukları upload URL'siyle başlar, iç içe çubuklar ESC[A yazar, satırlar \\r ile yenilenir.
Ağ yok; itch.io API anahtarı kullanılmaz. Çalıştır: python tests/download_progress_test.py
"""
import json
import os
import sys
import tempfile

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_dlp_")
sys.path.insert(0, ".")
from backend.api import ItchProgressParser  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P += ok
    F += not ok
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


ESC = "\x1b"
UP = ESC + "[A"
U = "https://itch.io/api/1/x/upload/{}/download?api_key=REDACTED"

# İlk koşu: 1. oyun zaten inmiş (atlanır), 2. oyunun iki upload'ı var, 3. oyunda indirme hatası.
RUN1 = [
    "INFO:root:Fetching Game Jam JSON...\n",
    "INFO:root:Will process 4 URL(s) after filtering and deduplication.\n",
    "\rGames:   0%|          | 0/4 [00:00<?, ?game/s]",
    "INFO:root:Skipping already-downloaded game for URL: https://bahtsiz.itch.io/sherro-ayazjam26\n",
    "\rGames:  25%|##5       | 1/4 [00:00<00:01,  2.10game/s]",
    "INFO:root:Downloading https://kuzey.itch.io/bloodlines\n",
    "\n\r" + U.format(111) + ":   0%|          | 0.00/10.0M [00:00<?, ?B/s]",
    "\r" + U.format(111) + ":  60%|######    | 6.00M/10.0M [00:01<00:00, 5.95MB/s]",
    "\r" + U.format(111) + ": 100%|##########| 10.0M/10.0M [00:01<00:00, 5.95MB/s]" + UP + "\n",
    "\n\r" + U.format(112) + ":  50%|#####     | 2.00M/4.00M [00:00<00:00, 4.10MB/s]" + UP + "\n",
    "INFO:root:Finished job https://kuzey.itch.io/bloodlines (Bloodlines)\n",
    # tqdm çubuğu ile log satırı yapışık gelebilir
    "\rGames:  50%|#####     | 2/4 [00:04<00:04,  2.0s/game]INFO:root:Downloading https://pixa.itch.io/pixabros-the-band\n",
    "\r" + U.format(113) + ":  10%|#         | 1.00M/10.0M [00:00<00:05, 1.80MB/s]" + UP,
    "ERROR:root:Game Pixabros the band has download errors: ['Download failed']\n",
    "\rGames:  75%|#######5  | 3/4 [00:09<00:03,  3.1s/game]",
    "INFO:root:Downloading https://ayaz.itch.io/fourth-game\n",
    "\rGames: 100%|##########| 4/4 [00:12<00:00,  3.0s/game]\n",
    "Download complete!\n",
]

# Yeniden deneme: ilk üç oyun zaten inmiş, yalnız sonuncusu iner.
RUN2 = [
    "INFO:root:Will process 4 URL(s) after filtering and deduplication.\n",
    "INFO:root:Skipping already-downloaded game for URL: https://bahtsiz.itch.io/sherro-ayazjam26\n",
    "INFO:root:Skipping already-downloaded game for URL: https://kuzey.itch.io/bloodlines\n",
    "INFO:root:Skipping already-downloaded game for URL: https://pixa.itch.io/pixabros-the-band\n",
    "\rGames:  75%|#######5  | 3/4 [00:00<00:00, 30.0game/s]",
    "INFO:root:Downloading https://ayaz.itch.io/fourth-game\n",
    "\r" + U.format(114) + ":  20%|##        | 2.00M/10.0M [00:00<00:01, 6.20MB/s]" + UP + "\n",
]


def run(chunks):
    p = ItchProgressParser()
    evs = []
    for c in chunks:
        evs.extend(p.feed(c))
    return p, evs


p, evs = run(RUN1)
prog = [e for k, e in evs if k == "download:progress"]
logs = [e for k, e in evs if k == "log"]
chk("ilerleme olayları yalnız 4 farklı oyun (upload'lar yeni iş açmaz)",
    sorted({e["index"] for e in prog}) == [1, 2, 3, 4], str([(e["index"], e["name"]) for e in prog]))
idx = [e["index"] for e in prog]
chk("sıra numaraları artan, geri gitmiyor", idx == sorted(idx), str(idx))
prog = [e for i, e in enumerate(prog) if i == 0 or prog[i - 1]["index"] != e["index"]]   # her işin ilk olayı
chk("4 iş = 4 yeni satır", len(prog) == 4, str([e["name"] for e in prog]))
chk("sıra numaraları 1..4, tekrar yok", [e["index"] for e in prog] == [1, 2, 3, 4], str([e["index"] for e in prog]))
chk("dosya çubuğu hızı üst bilgiye gider",
    any(e["speed"] == "5.95MB/s" and e["index"] == 2 for k, e in evs if k == "download:progress"))
chk("üst sayaç = satır numarası", all(e["current"] == e["index"] for e in prog))
chk("toplam erken biliniyor (Will process)", all(e["total"] == 4 for e in prog), str([e["total"] for e in prog]))
chk("zaten inmiş oyun 'skipped'", prog[0]["skipped"] is True and not any(e["skipped"] for e in prog[1:]))
chk("adlar oyun URL'sinden", prog[1]["name"].startswith("bloodlines") and prog[2]["name"].startswith("pixabros"),
    str([e["name"] for e in prog]))
chk("yapışık tqdm + log ayrıştı", any(l["line"].startswith("Downloading https://pixa") for l in logs))
chk("konsolda ESC/ANSI artığı yok", not any(ESC in l["line"] or "[A" in l["line"] for l in logs),
    str([l["line"] for l in logs if "[A" in l["line"]][:2]))
chk("konsolda denetim karakteri yok", not any(any(ord(ch) < 32 for ch in l["line"]) for l in logs))
bars = [l for l in logs if l.get("progress")]
chk("çubuk satırları progress anahtarı taşır", bars and all(l["progress"] for l in bars))
chk("aynı upload'ın çubukları aynı anahtar",
    len({l["progress"] for l in bars if "upload/111" in l["line"]}) == 1)
chk("son hız tutuldu", p.speed == "1.80MB/s" or p.speed == "", repr(p.speed))
chk("tamamlanan sayısı tqdm'den", p.done == 4 and p.total == 4, f"{p.done}/{p.total}")
err = [l for l in logs if l["level"] == "error"]
chk("hata satırı error düzeyinde", len(err) == 1 and "Pixabros" in err[0]["line"])

p2, evs2 = run(RUN2)
prog2 = [e for k, e in evs2 if k == "download:progress"]
prog2 = [e for i, e in enumerate(prog2) if i == 0 or prog2[i - 1]["index"] != e["index"]]
chk("yeniden deneme: atlananlar da sırayla", [(e["index"], e["skipped"]) for e in prog2]
    == [(1, True), (2, True), (3, True), (4, False)], str([(e["index"], e["skipped"]) for e in prog2]))

# arayüz testi (download_run_test.mjs) aynı olayları kullanır
out = os.environ.get("JD_DLP_DUMP")
if out:
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"run1": evs, "run2": evs2}, f, ensure_ascii=False)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
