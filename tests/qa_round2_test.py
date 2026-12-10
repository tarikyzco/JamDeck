"""Gece QA 2. tur — arka uç kusurları (her biri önce bu testle yeniden üretildi, sonra düzeltildi).

1) İndir: oyun klasörü oluşturulamıyorsa (takılı olmayan sürücü, başka bilgisayardan gelen yol,
   dosya engeli) iş parçacığı sessizce düşüyor, download:done HİÇ gelmiyordu → ekran "indiriliyor"da
   kalıyordu. Şimdi: itch-dl başlatılmaz, kodlu hata (games_dir) gelir.
2) Ayar içe aktarma: başka bilgisayarın oyun klasörü yolu (C:\\Users\\<başkası>\\JamGames) bu bilgisayara
   yazılıyordu. Dışa aktarılan dosya yol içermez; içe aktarma yerel yolu korur.
3) Sayaç/OBS sayfası: startAt dilimsiz yerel saat; sayfa onu izleyen cihazın saat diliminde çözüyordu.
   /config.json artık mutlak başlangıç (startMs), sunucu saati ve UTC farkı taşır.
4) Excel: Kategori Kırılımı başlığındaki katsayı ağırlık/100 idi (çarpan kategorisi toplamdan düşünce
   ya da ağırlıklar 100'e tamamlanmayınca yanlış) → dosyadaki katsayılarla bağımsız yeniden hesap
   sonucu tutmuyordu. Denetim ortalamasında 0 ağırlıklı kategori 1 sayılıyor, çarpan da giriyordu.
5) Jam linki: sohbetten kopyalanan "(https://…)", “akıllı tırnak”, sondaki nokta/virgül ve
   "Jam linki: https://…" reddediliyordu.
Ağ yok, itch.io'ya bağlanılmaz, gerçek veri klasörüne dokunulmaz.
Çalıştır: python tests/qa_round2_test.py"""
import datetime
import json
import os
import random
import re
import sys
import tempfile
import time

TMP = tempfile.mkdtemp(prefix="jd_qa2_")
os.environ["LOCALAPPDATA"] = TMP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import backend.api as A  # noqa: E402
from backend.voting_server import VotingServer  # noqa: E402

assert str(A.DATA_DIR).startswith(TMP), A.DATA_DIR

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


def wait_for(events, name, t=4.0):
    end = time.time() + t
    while time.time() < end:
        for ev, p in list(events):
            if ev == name:
                return p
        time.sleep(0.02)
    return None


# ------------------------------------------------------------------ 1) yazılamayan oyun klasörü
blocker = os.path.join(TMP, "a_file")
with open(blocker, "w") as f:
    f.write("x")
real_popen = A.subprocess.Popen
spawned = []
A.subprocess.Popen = lambda *a, **k: spawned.append(a) or (_ for _ in ()).throw(RuntimeError("must not spawn"))
try:
    for label, gd in (("dosyanın altında klasör", os.path.join(blocker, "games")),
                      ("takılı olmayan sürücü", "Q:/JamDeckQaNoSuchDrive/JamGames")):
        api = A.JamDeckAPI()
        ev = []
        api._load_config = lambda gd=gd: {"paths": {"gamesDir": gd}}
        api._emit = lambda e, p, ev=ev: ev.append((e, p))
        spawned.clear()
        api.startDownload("https://itch.io/jam/qa-jam", "KEY-NOT-REAL")
        d = wait_for(ev, "download:done")
        chk(f"İndir: {label} → download:done gelir (ekran takılı kalmaz)", d is not None, str(ev))
        chk(f"İndir: {label} → hata kodu games_dir, itch-dl başlatılmaz",
            bool(d) and d.get("ok") is False and d.get("error") == "games_dir" and not spawned, str(d))
        chk(f"İndir: {label} → konsola tek, anlaşılır hata satırı",
            any(e == "log" and p.get("level") == "error" and "games folder" in p.get("line", "") for e, p in ev))
finally:
    A.subprocess.Popen = real_popen

# ------------------------------------------------------------------ 2) dışa/içe aktarma: oyun klasörü yolu
api = A.JamDeckAPI()
local_games = os.path.join(TMP, "yerel_oyunlar")
cfg = api._load_config()
cfg["paths"]["gamesDir"] = local_games
cfg["jam"]["name"] = "Yerel Jam"
api.saveConfig(cfg)
out = os.path.join(TMP, "jam_config.json")


class FakeWindow:
    def create_file_dialog(self, *a, **k):
        return out if k.get("save_filename") else [out]


api._window = FakeWindow()
api.exportConfig()
exported = json.load(open(out, encoding="utf-8"))
chk("dışa aktarılan dosyada bu bilgisayarın klasör yolu yok", "paths" not in exported
    and local_games not in json.dumps(exported, ensure_ascii=False), str(exported.get("paths")))
# başka bilgisayarda hazırlanmış dosya (eski sürüm yolu da yazıyordu)
exported["paths"] = {"gamesDir": r"C:\Users\BaskaKullanici\JamGames"}
exported["jam"]["name"] = "Gelen Jam"
json.dump(exported, open(out, "w", encoding="utf-8"))
ret = api.importConfig()
now = api._load_config()
chk("içe aktarma: ayarlar uygulanır", now["jam"]["name"] == "Gelen Jam" and ret["jam"]["name"] == "Gelen Jam")
chk("içe aktarma: yerel oyun klasörü korunur (yabancı yol yazılmaz)",
    now["paths"]["gamesDir"] == local_games and ret["paths"]["gamesDir"] == local_games, now["paths"]["gamesDir"])

# ------------------------------------------------------------------ 3) sayaç: mutlak başlangıç
api = A.JamDeckAPI()
cfg = api._load_config()
start_local = (datetime.datetime.now() + datetime.timedelta(hours=3)).replace(second=0, microsecond=0)
cfg["countdown"]["startAt"] = start_local.strftime("%Y-%m-%dT%H:%M")
api.saveConfig(cfg)
st = api._countdown_state()["countdown"]
chk("sayaç durumu: startMs = startAt'ın bu bilgisayardaki anı",
    st.get("startMs") == int(start_local.timestamp() * 1000), f"{st.get('startMs')} vs {int(start_local.timestamp() * 1000)}")
chk("sayaç durumu: sunucu saati gönderilir (cihaz saati kayıksa düzeltmek için)",
    isinstance(st.get("serverNow"), int) and abs(st["serverNow"] - time.time() * 1000) < 5000)
off = start_local.astimezone().utcoffset().total_seconds() // 60
chk("sayaç durumu: bu bilgisayarın UTC farkı (dakika)", st.get("tzOffsetMin") == off, f"{st.get('tzOffsetMin')} vs {off}")
chk("sayaç durumu: kayıtlı ayar değişmez (startAt aynı, yeni alanlar diske yazılmaz)",
    api._load_config()["countdown"]["startAt"] == cfg["countdown"]["startAt"]
    and "startMs" not in api._load_config()["countdown"])
cfg["countdown"]["startAt"] = ""
api.saveConfig(cfg)
chk("sayaç durumu: başlangıç yoksa startMs boş", api._countdown_state()["countdown"].get("startMs") is None)
cfg["countdown"]["startAt"] = "bozuk-tarih"
api.saveConfig(cfg)
chk("sayaç durumu: bozuk tarih çökertmez", api._countdown_state()["countdown"].get("startMs") is None)

# ------------------------------------------------------------------ 4) Excel katsayıları
from openpyxl import load_workbook  # noqa: E402

vcfg = {"scale": 10, "categories": [
    {"id": "overall", "label": "Genel", "weight": 30, "enabled": True},
    {"id": "fun", "label": "Eğlence", "weight": 25, "enabled": True},
    {"id": "theme", "label": "Tema", "weight": 15, "enabled": True, "multiplier": True},
    {"id": "art", "label": "Sanat", "weight": 0, "enabled": True},
    {"id": "audio", "label": "Ses", "weight": 9, "enabled": False}],
    "groups": {"jury": {"enabled": True, "weight": 60, "label": "Jüri"},
               "audience": {"enabled": True, "weight": 0, "label": "Seyirci"},
               "team": {"enabled": True, "weight": 40, "label": "Ekip"}}}
vs = VotingServer()
vs.config = vcfg
vs.brand = {}
rnd = random.Random(7)
votes = []
for i in range(100):                                   # 100 seçmen, 5 oyun, 0 ağırlıklı seyirci grubu
    grp = ("jury", "audience", "team")[i % 3]
    for g in ("g0", "g1", "g2", "g3", "g4")[: 1 + i % 5]:
        votes.append({"group": grp, "game_id": g, "game_name": g.upper(), "voter": f"v{i:03d}", "ts": 1000 + i * 10,
                      "scores": {c: rnd.randint(1, 10) for c in ("overall", "fun", "theme", "art")}})
# denetim: sanat (0 ağırlık) 1, tema (çarpan) 1, diğerleri 10 → ortalama 100/100 olmalı
votes.append({"group": "jury", "game_id": "g0", "game_name": "G0", "voter": "denetim", "ts": 5000,
              "scores": {"overall": 10, "fun": 10, "theme": 1, "art": 1}})
vs.votes = votes
vs._rebuild_index()
xp = os.path.join(TMP, "sonuc.xlsx")
vs.export_xlsx(xp)
wb = load_workbook(xp)
hdr = [c.value for c in wb["Kategori Kırılımı"][1]]
share = {}
for h in hdr[1:]:
    m = re.match(r"(.*) \(×([\d.]+)\)$", h)
    if m:
        share[m.group(1)] = float(m.group(2))
chk("Excel: katsayılar oy puanındaki GERÇEK pay (çarpan dışı toplam = 1)",
    abs(sum(share.values()) - 1) < 0.011 and abs(share["Genel"] - 30 / 55) < 0.006, str(hdr))
met = {r[0]: r for r in wb["Metodoloji"].iter_rows(values_only=True) if r and r[0] in ("Genel", "Eğlence", "Tema", "Sanat")}
chk("Excel Metodoloji: 'Oy Puanındaki Pay' sütunu (Genel %54,55, Tema son çarpan)",
    met["Genel"][3] == 54.55 and "çarpan" in str(met["Tema"][3]) and met["Sanat"][3] == 0, str(met))
# bağımsız denetçi: yalnız dosyadaki Ham Oylar + Metodoloji paylarıyla Özet'teki oy puanını yeniden hesapla
ws = wb["Ham Oylar"]
h = [c.value for c in ws[1]]
rows = [dict(zip(h, [c.value for c in r])) for r in ws.iter_rows(min_row=2)]
# Metodoloji'de pay sütunu yoksa (eski dosya) denetçi başlıktaki katsayıyı kullanır
pay = {k: (met[k][3] / 100 if isinstance(met[k][3], (int, float)) else share[k]) for k in ("Genel", "Eğlence", "Sanat")}
gw = {r[0]: r[2] for r in wb["Metodoloji"].iter_rows(values_only=True) if r and r[0] in ("Jüri", "Seyirci", "Ekip")}
ozet = {r[1]: r[3] for r in wb["Özet"].iter_rows(min_row=2, values_only=True)}
worst = 0.0
for gname in sorted({r["Oyun"] for r in rows}):
    last = {}
    for r in rows:
        if r["Oyun"] == gname:
            last[(r["Grup"], r["Voter"])] = r
    by = {}
    for (grp, _), r in last.items():
        by.setdefault(grp, []).append(r)
    gs = {grp: sum(p * sum(r[c] for r in rr) / len(rr) for c, p in pay.items()) for grp, rr in by.items()}
    den = sum(gw[g] for g in gs)
    base = sum(gs[g] * gw[g] for g in gs) / den if den else 0
    th = {g: sum(r["Tema"] for r in rr) / len(rr) for g, rr in by.items()}
    tw = sum(gw[g] for g in th)
    mult = sum(th[g] * gw[g] for g in th) / tw / 10 if tw else 1
    worst = max(worst, abs(base * mult * 10 - ozet[gname]))
chk("Excel: dosyadaki paylarla bağımsız yeniden hesap Özet'i tutar (100 seçmen, 0 ağırlıklı grup)",
    worst < 0.02, f"en büyük fark {worst:.4f} /100")
den_rows = {r[1]: r for r in wb["Denetim"].iter_rows(min_row=2, values_only=True)}
chk("Excel Denetim: 0 ağırlıklı kategori ve son çarpan seçmen ortalamasına girmez",
    den_rows["denetim"][4] == 100.0, str(den_rows["denetim"]))

# ------------------------------------------------------------------ 5) kopyalanmış jam linkleri
J = "https://itch.io/jam/qa-jam-2026"
for raw in ("(https://itch.io/jam/qa-jam-2026)", "https://itch.io/jam/qa-jam-2026.", "https://itch.io/jam/qa-jam-2026,",
            "\u201chttps://itch.io/jam/qa-jam-2026\u201d", "\u00abhttps://itch.io/jam/qa-jam-2026\u00bb",
            "Jam linki: https://itch.io/jam/qa-jam-2026", "Link → https://itch.io/jam/qa-jam-2026/rate/123 !",
            "[https://itch.io/jam/qa-jam-2026/entries]"):
    r = A.check_itch_url(raw)
    chk(f"jam linki kabul: {raw!r}", r.get("ok") and r.get("url") == J, str(r))
for raw, code in (("https://evil.example/?u=https://itch.io/jam/x", "not_itch"), ("https://itch.io/games/tag-horror.", "not_jam"),
                  ("(https://someone.itch.io)", "not_jam")):
    r = A.check_itch_url(raw)
    chk(f"jam linki ret sürer: {raw!r} → {code}", r.get("error") == code, str(r))

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
