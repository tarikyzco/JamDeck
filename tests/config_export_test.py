"""Ayar dışa/içe aktarma: paylaşılan dosyaya itch.io API anahtarı GİRMEZ; içe aktarma
mevcut anahtarı silmez. Uçtan uca testte bulundu. Çalıştır: python tests/config_export_test.py"""
import json
import os
import sys
import tempfile

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="jd_cfgexp_")
sys.path.insert(0, ".")
import backend.api as A  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


api = A.JamDeckAPI()
cfg = api._load_config()
cfg["itch"] = {"jamUrl": "https://itch.io/jam/x", "apiKey": "GIZLI-ANAHTAR"}
cfg["jam"]["name"] = "Paylaşılan Jam"
cfg["voting"]["groups"]["team"]["pin"] = "2026"
api.saveConfig(cfg)
out = os.path.join(tempfile.mkdtemp(), "jam_config.json")


class FakeWindow:
    def create_file_dialog(self, *a, **k):
        return out if k.get("save_filename") else [out]


api._window = FakeWindow()
r = api.exportConfig()
exported = json.load(open(out, encoding="utf-8"))
chk("dışa aktarma başarılı", r.get("ok") is True)
chk("dosyada API anahtarı YOK", exported["itch"]["apiKey"] == "", repr(exported["itch"]["apiKey"]))
chk("jam linki ve diğer ayarlar dosyada", exported["itch"]["jamUrl"] == "https://itch.io/jam/x" and exported["jam"]["name"] == "Paylaşılan Jam")
chk("diskteki ayarda anahtar duruyor (dışa aktarma ona dokunmaz)", api._load_config()["itch"]["apiKey"] == "GIZLI-ANAHTAR")
# başka bir düzenleyiciden gelen (anahtarsız) dosyayı içe aktar
exported["jam"]["name"] = "Gelen Ayar"
json.dump(exported, open(out, "w", encoding="utf-8"))
api.importConfig()
now = api._load_config()
chk("içe aktarılan ayar uygulandı", now["jam"]["name"] == "Gelen Ayar")
chk("içe aktarma mevcut API anahtarını korudu", now["itch"]["apiKey"] == "GIZLI-ANAHTAR")
print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
