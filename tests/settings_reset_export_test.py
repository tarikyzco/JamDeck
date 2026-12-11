# -*- coding: utf-8 -*-
"""Karar 2 + 3: "Varsayılana dön" itch.io API anahtarını ve oyun klasörünü KORUR (gerisi sıfırlanır);
dışa aktarılan ayar dosyasında grup PIN'leri, isim listesi kişileri ve sırlar YOK; içe aktarma yerel
PIN/isim listelerine dokunmaz (eski dışa aktarımdaki PIN/isim alanları yok sayılır).
Çalıştır: python tests/settings_reset_export_test.py
"""
import json
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="jd_cfgpriv_")
os.environ["LOCALAPPDATA"] = TMP
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import backend.api as A  # noqa: E402

assert str(A.DATA_DIR).startswith(TMP), A.DATA_DIR
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:240]) if (extra != "" and not ok) else ""))


GAMES_DIR = os.path.join(TMP, "games_here")
KEY = "DUMMY-KEY-not-real-123"
api = A.JamDeckAPI()

# ---------------------------------------------------------------- 2) Varsayılana dön
cfg = api._load_config()
cfg["itch"] = {"jamUrl": "https://itch.io/jam/x", "apiKey": KEY}
cfg["paths"] = {"gamesDir": GAMES_DIR}
cfg["jam"]["name"] = "Değişmiş Jam"
cfg["theme"]["preset"] = "midnight"
cfg["voting"]["groups"]["jury"]["pin"] = "4821"
cfg["launcher"]["defaultMinutes"] = 9
api.saveConfig(cfg)
ret = api.resetConfig()
now = api._load_config()
chk("sıfırlama: API anahtarı korundu (dönen)", (ret.get("itch") or {}).get("apiKey") == KEY, ret.get("itch"))
chk("sıfırlama: API anahtarı korundu (diskte)", now["itch"]["apiKey"] == KEY)
chk("sıfırlama: oyun klasörü korundu", ret["paths"]["gamesDir"] == GAMES_DIR and now["paths"]["gamesDir"] == GAMES_DIR)
chk("sıfırlama: gerisi varsayılan (ad, tema, süre, PIN, jam linki)",
    now["jam"]["name"] == A.DEFAULT_CONFIG["jam"]["name"] and now["theme"]["preset"] == A.DEFAULT_CONFIG["theme"]["preset"]
    and now["launcher"]["defaultMinutes"] == A.DEFAULT_CONFIG["launcher"]["defaultMinutes"]
    and now["voting"]["groups"]["jury"]["pin"] == "" and now["itch"]["jamUrl"] == "", now["jam"])
chk("DEFAULT_CONFIG değişmedi (paylaşılan sözlük kirlenmedi)",
    A.DEFAULT_CONFIG["itch"]["apiKey"] == "" and A.DEFAULT_CONFIG["paths"]["gamesDir"] != GAMES_DIR)
# anahtar/klasör hiç değişmemişse eski davranış (dosya yok → ilk açılış)
os.remove(A.CONFIG_FILE)
api.resetConfig()
chk("korunacak bir şey yoksa ayar dosyası yine silinir (ilk açılış davranışı)", not A.CONFIG_FILE.exists())

# ---------------------------------------------------------------- 3) dışa aktar
cfg = api._load_config()
cfg["itch"] = {"jamUrl": "https://itch.io/jam/x", "apiKey": KEY}
cfg["paths"] = {"gamesDir": GAMES_DIR}
cfg["jam"]["name"] = "Paylaşılan Jam"
cfg["voting"]["groups"]["jury"].update({"access": "pin", "pin": "4821"})
cfg["voting"]["groups"]["team"].update({"access": "names", "names": ["Ayşe Yılmaz", "Mehmet Kaya"], "pin": "1111"})
cfg["voting"]["groups"]["audience"]["weight"] = 33
api.saveConfig(cfg)
out = os.path.join(tempfile.mkdtemp(dir=TMP), "jam_config.json")


class FakeWindow:
    def create_file_dialog(self, *a, **k):
        return out if k.get("save_filename") else [out]


api._window = FakeWindow()
r = api.exportConfig()
raw = open(out, encoding="utf-8").read()
exp = json.loads(raw)
chk("dışa aktarma ok", r.get("ok") is True, r)
chk("dosyada PIN yok", "4821" not in raw and "1111" not in raw
    and all("pin" not in g for g in exp["voting"]["groups"].values()), exp["voting"]["groups"])
chk("dosyada isim listesi kişileri yok", "Ayşe" not in raw and "Mehmet" not in raw
    and all("names" not in g for g in exp["voting"]["groups"].values()))
chk("dosyada API anahtarı / klasör yolu yok", KEY not in raw and "paths" not in exp and GAMES_DIR.replace("\\", "\\\\") not in raw)
chk("dosyada token/sır alanı yok", not any(k in raw.lower() for k in ('"token', 'secret', 'password')))
chk("paylaşılabilir ayarlar dosyada (ad, erişim modu, ağırlık)", exp["jam"]["name"] == "Paylaşılan Jam"
    and exp["voting"]["groups"]["team"]["access"] == "names" and exp["voting"]["groups"]["audience"]["weight"] == 33)
chk("diskteki yerel ayar dokunulmadı", api._load_config()["voting"]["groups"]["jury"]["pin"] == "4821")

# ---------------------------------------------------------------- 3) içe aktar
exp["jam"]["name"] = "Gelen Ayar"
json.dump(exp, open(out, "w", encoding="utf-8"), ensure_ascii=False)
api.importConfig()
now = api._load_config()
chk("içe aktarılan ayar uygulandı", now["jam"]["name"] == "Gelen Ayar")
chk("içe aktarma yerel PIN'i korudu", now["voting"]["groups"]["jury"]["pin"] == "4821", now["voting"]["groups"]["jury"])
chk("içe aktarma yerel isim listesini korudu", now["voting"]["groups"]["team"]["names"] == ["Ayşe Yılmaz", "Mehmet Kaya"])
chk("içe aktarma API anahtarını + klasörü korudu", now["itch"]["apiKey"] == KEY and now["paths"]["gamesDir"] == GAMES_DIR)

# eski dışa aktarım: PIN + isim + anahtar hâlâ içinde → bu alanlar YOK SAYILIR
old = json.loads(json.dumps(exp))
old["jam"]["name"] = "Eski Dosya"
old["voting"]["groups"]["jury"]["pin"] = "0000"
old["voting"]["groups"]["team"]["names"] = ["Yabancı Kişi"]
old["voting"]["groups"]["audience"]["pin"] = "9999"
old["itch"]["apiKey"] = "OTHER-DUMMY"
json.dump(old, open(out, "w", encoding="utf-8"), ensure_ascii=False)
api.importConfig()
now = api._load_config()
chk("eski dosya: ayarlar uygulandı", now["jam"]["name"] == "Eski Dosya")
chk("eski dosya: içindeki PIN yok sayıldı (yerel PIN duruyor)", now["voting"]["groups"]["jury"]["pin"] == "4821"
    and now["voting"]["groups"]["audience"]["pin"] == "", now["voting"]["groups"])
chk("eski dosya: içindeki isimler yok sayıldı (yerel liste duruyor)", now["voting"]["groups"]["team"]["names"] == ["Ayşe Yılmaz", "Mehmet Kaya"])
chk("eski dosya: içindeki API anahtarı yok sayıldı (yerel anahtar duruyor)", now["itch"]["apiKey"] == KEY, now["itch"])

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
