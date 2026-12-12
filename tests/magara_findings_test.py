"""Mağara Jam #3 gerçek indirmesinde (437 oyun) çıkan sınıflandırma hataları.
Çalıştır: python tests/magara_findings_test.py   (yalnız geçici klasör; ağ yok)"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from backend import organize as ORG

fails = []
def chk(name, ok, extra=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  -> " + str(extra)))
    if not ok:
        fails.append(name)

def w(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))

T = tempfile.mkdtemp(prefix="jd_magara_")
def game(name, meta=None):
    d = os.path.join(T, name)
    w(os.path.join(d, "metadata.json"), json.dumps(meta or {"title": name, "errors": []}))
    return d

# 1) UE4 paketi: Engine/Binaries/ThirdParty altındaki Oculus/OpenVR DLL'leri VR kanıtı DEĞİL
d = game("ue4")
w(os.path.join(d, "Oyun.exe"))
w(os.path.join(d, "Oyun", "Content", "Paks", "Oyun-WindowsNoEditor.pak"))
w(os.path.join(d, "Engine", "Binaries", "ThirdParty", "Oculus", "OVRPlugin", "OVRPlugin", "Win64", "OVRPlugin.dll"))
w(os.path.join(d, "Engine", "Binaries", "ThirdParty", "OpenVR", "OpenVRv1_5_17", "Win64", "openvr_api.dll"))
c = ORG.classify(d)
chk("UE4 motor DLL'leri: windows, VR değil", c["platform"] == "windows" and c["vr"] is False and c["runnable"], c)

# Unity'de oyunun kendi Plugins klasöründeki VR DLL'i hâlâ VR
d = game("unityvr")
w(os.path.join(d, "VR.exe")); w(os.path.join(d, "VR_Data", "Plugins", "x86_64", "openvr_api.dll"))
c = ORG.classify(d)
chk("Unity Plugins VR DLL'i: vr", c["platform"] == "vr" and c["vr"] is True, c)

# etiketinde VR yazan Unreal oyunu hâlâ VR
d = game("uevr", {"title": "x", "errors": [], "extra": {"tags": {"VR": "u"}}})
w(os.path.join(d, "Oyun.exe")); w(os.path.join(d, "Engine", "Binaries", "ThirdParty", "Oculus", "OVRPlugin.dll"))
chk("Unreal + VR etiketi: vr", ORG.classify(d)["platform"] == "vr")

# 2) tek dosyalık web oyunu (index.html yok)
d = game("tekhtml")
w(os.path.join(d, "Arıza.html"), b"<html>" + b"a" * 200000)
c = ORG.classify(d)
chk("tek büyük .html: web, oynanır", c["platform"] == "web" and c["runnable"] and c["problem"] is None
    and c["web_entry"] == "Arıza.html" and os.path.normcase(c["web_dir"]) == os.path.normcase(d), c)
d = game("kucukhtml"); w(os.path.join(d, "oku.html"), b"<html>link</html>"); w(os.path.join(d, "not.txt"))
c = ORG.classify(d)
chk("küçük .html oyun sayılmaz: no_exe", c["problem"] == "no_exe" and c["platform"] == "none", c)
d = game("indexli"); w(os.path.join(d, "index.html"), b"<html></html>"); w(os.path.join(d, "buyuk.html"), b"a" * 200000)
c = ORG.classify(d)
chk("index.html varsa giriş odur", c["platform"] == "web" and c["web_entry"] == "index.html", c)
d = game("exeli"); w(os.path.join(d, "Oyun.exe")); w(os.path.join(d, "kilavuz.html"), b"a" * 200000)
chk("exe varsa .html oyunu ezmez", ORG.classify(d)["platform"] == "windows")
d = game("ikihtml"); w(os.path.join(d, "a.html"), b"a" * 100000); w(os.path.join(d, "alt", "b.html"), b"a" * 900000)
chk("birden çok .html: en sığ dizindeki", ORG.classify(d)["web_entry"] == "a.html")

# web sunucusu adı index.html olmayan (Türkçe/boşluklu) dosyayı sunar
import urllib.parse, urllib.request
from backend.web_server import serve_folder
d = os.path.join(T, "tekhtml")
httpd, port = serve_folder(d)
try:
    body = urllib.request.urlopen(f"http://127.0.0.1:{port}/{urllib.parse.quote('Arıza.html')}", timeout=5).read()
    chk("web sunucusu 'Arıza.html' sunar", body.startswith(b"<html>") and len(body) > 200000, len(body))
finally:
    httpd.shutdown()
src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "api.py"), encoding="utf-8").read()
chk("api: başlatma adresi giriş dosyasını kullanır", 'g.get("index_file")' in src and '/index.html"' not in src.split("def _launch_web")[1].split("def ")[0])

# 3) yarıda kesilen indirme / dış bağlantı
ERR = ["Download failed for X: ('Connection broken: IncompleteRead(216432568 bytes read, 140773971 more expected)')"]
d = game("yarim", {"title": "x", "errors": ERR}); w(os.path.join(d, "files", "BSC.rar"), b"Rar!\x1a\x07\x01\x00" + b"0" * 100)
c = ORG.classify(d)
chk("yarım arşiv + itch-dl hatası: download_failed", c["problem"] == "download_failed" and c["detail"].get("external") is False and not c["runnable"], c)
EXT = ["Download failed for upload {'traits': ['p_windows'], 'storage': 'external', 'host': 'drive.google.com'}"]
d = game("dis", {"title": "x", "errors": EXT})
c = ORG.classify(d)
chk("yalnız dış bağlantı: download_failed + external", c["problem"] == "download_failed" and c["detail"].get("external") is True, c)
d = game("disamaoyunvar", {"title": "x", "errors": EXT}); w(os.path.join(d, "Oyun.exe"))
chk("hata var ama oyun da var: oynanır", ORG.classify(d)["runnable"] is True)
d = game("bozuk"); w(os.path.join(d, "files", "a.zip"), b"PK\x05\x06bozuk")
chk("hatasız bozuk arşiv hâlâ extract_failed", ORG.classify(d)["problem"] == "extract_failed")
d = game("bos")
chk("boş klasör hâlâ empty", ORG.classify(d)["problem"] == "empty")
chk("download_failed PROBLEMS içinde", "download_failed" in ORG.PROBLEMS)

# 4) metinler 7 dilde, arayüz eşlemesi
i18n = open(os.path.join(os.path.dirname(__file__), "..", "frontend", "i18n.js"), encoding="utf-8").read()
for k in ("pr_download_failed", "prs_download_failed", "pr_download_external", "prs_download_external"):
    chk(f"{k} 7 dilde", i18n.count(f'"{k}"') == 7, i18n.count(f'"{k}"'))
html = open(os.path.join(os.path.dirname(__file__), "..", "frontend", "index.html"), encoding="utf-8").read()
chk("arayüz download_failed nedenini gösterir", 'g.problem==="download_failed"' in html and "download_external" in html)

print(f"\n{'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
