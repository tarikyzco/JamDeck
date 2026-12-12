"""Dış barındırıcılardan (Drive/MediaFire/Yandex/Dropbox/Mega) otomatik indirme.
Çalıştır: python tests/external_dl_test.py   (gerçek ağ YOK: sahte oturum + yerel sunucu)"""
import base64, json, os, struct, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from backend import external_dl as E
from backend import organize as ORG

fails = []
def chk(name, ok, extra=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  -> " + str(extra)[:300]))
    if not ok:
        fails.append(name)

T = tempfile.mkdtemp(prefix="jd_ext_")

class R:
    def __init__(self, body=b"", status=200, headers=None, url=""):
        self.body = body if isinstance(body, bytes) else body.encode("utf-8")
        self.status_code, self.headers, self.url, self.closed = status, dict(headers or {}), url, False
    @property
    def text(self): return self.body.decode("utf-8", "replace")
    def json(self): return json.loads(self.body)
    def iter_content(self, chunk_size=1):
        for i in range(0, len(self.body), 7): yield self.body[i:i + 7]
    def close(self): self.closed = True

class S:
    """URL (+ id parametresi) → yanıt eşlemesi; çağrıları kaydeder."""
    def __init__(self, routes): self.routes, self.calls = routes, []
    def _find(self, url, params):
        key = url + ("?id=" + params["id"] if params and "id" in params and "uuid" not in params else "")
        self.calls.append((url, dict(params or {})))
        for k in (key, url):
            if k in self.routes:
                v = self.routes[k]
                return v(params) if callable(v) else v
        return R(b"nope", 404)
    def get(self, url, params=None, **kw): return self._find(url, params)
    def post(self, url, params=None, json=None, **kw): return self._find(url, None)

def budget(d): return E._Budget(d, lambda: False, lambda *a: None)
BIN = {"Content-Type": "application/octet-stream"}
HTML = {"Content-Type": "text/html; charset=utf-8"}

# ---- bağlantı tanıma
c = E.classify_url
chk("drive klasör", c("https://drive.google.com/drive/folders/1WNMkMEuo_9IoPvbabA62XRTOZMS_25PS?usp=sharing") == ("gdrive_folder", "1WNMkMEuo_9IoPvbabA62XRTOZMS_25PS"))
chk("drive dosya", c("https://drive.google.com/file/d/15PaYLabcdefghij/view?usp=sharing") == ("gdrive_file", "15PaYLabcdefghij"))
chk("drive open?id", c("https://drive.google.com/open?id=15PaYLabcdefghij") == ("gdrive_file", "15PaYLabcdefghij"))
chk("mediafire", c("https://www.mediafire.com/file/abc123/55_saniye.rar/file")[0] == "mediafire")
chk("yandex tr", c("https://disk.yandex.com.tr/d/AbCdEf")[0] == "yandex")
chk("dropbox", c("https://www.dropbox.com/s/abc/oyun.zip?dl=0")[0] == "dropbox")
chk("mega yeni/eski", c("https://mega.nz/file/HANDLE12#" + "k" * 43) == ("mega", ("HANDLE12", "k" * 43)) and c("https://mega.nz/#!HANDLE12!" + "k" * 43) == ("mega", ("HANDLE12", "k" * 43)))
chk("http reddedilir", c("http://drive.google.com/file/d/15PaYLabcdefghij/view") is None)
chk("sahte ana makine reddedilir", c("https://evil.example/drive.google.com/file/d/15PaYLabcdefghij") is None and c("https://drive.google.com.evil.example/file/d/15PaYLabcdefghij") is None)
chk("rastgele site/youtube/roblox reddedilir", c("https://youtu.be/x") is None and c("https://www.roblox.com/games/1") is None and c("javascript:alert(1)") is None)

# ---- sayfadan bağlantı: yalnız açıklama + yüklemeler; yorumlar hariç
PAGE = """<html><body><div class="formatted_description user_formatted"><p>Oyun:
<a href="https://drive.google.com/file/d/AAAAAAAAAAAA/view">Drive Linki</a> ve düz metin https://www.mediafire.com/file/zzz/a.rar/file.</p></div>
<div class="uploads"><a href="https://disk.yandex.com.tr/d/QQQ">İndir</a></div>
<div class="community_post_list_widget"><a href="https://drive.google.com/file/d/KOTUKOTUKOTU/view">yorumdaki link</a></div></body></html>"""
L = E.page_links(PAGE)
chk("açıklama + düz metin + yüklemeler bulunur", "https://drive.google.com/file/d/AAAAAAAAAAAA/view" in L and "https://www.mediafire.com/file/zzz/a.rar/file" in L and "https://disk.yandex.com.tr/d/QQQ" in L, L)
chk("yorumdaki bağlantı alınmaz", not any("KOTU" in u for u in L), L)
cl = E.candidate_links(S({}), {"external_downloads": ["https://drive.google.com/drive/folders/FFFFFFFFFFFF"]}, PAGE)
chk("itch 'External' bağlantısı önce gelir", cl[0].endswith("FFFFFFFFFFFF") and len(cl) == 4, cl)
s = S({"https://kisa.link/P8MV": R(status=301, headers={"Location": "https://drive.google.com/file/d/SSSSSSSSSSSS/view"}),
       "https://bit.ly/kotu": R(status=301, headers={"Location": "https://evil.example/a.exe"})})
chk("kısaltıcı bilinen barındırıcıya çözülür", E.resolve_short(s, "https://kisa.link/P8MV") == "https://drive.google.com/file/d/SSSSSSSSSSSS/view")
chk("kısaltıcı bilinmeyen siteye çıkıyorsa atılır", E.resolve_short(s, "https://bit.ly/kotu") is None)

# ---- Drive: küçük dosya doğrudan
d = os.path.join(T, "g1"); os.makedirs(d)
s = S({E.GDRIVE_DL: R(b"ZIPDATA" * 10, headers={**BIN, "Content-Length": "70", "Content-Disposition": "attachment; filename=\"Oyun.zip\"; filename*=UTF-8''Oyun%20%C3%87.zip"})})
b = budget(d); E.gdrive_file(s, "AAAAAAAAAAAA", os.path.join(d, "files"), b)
chk("drive dosya: adı başlıktan, içerik tam", [os.path.basename(p) for p in b.written] == ["Oyun Ç.zip"] and open(b.written[0], "rb").read() == b"ZIPDATA" * 10, b.written)
# büyük dosya: onay formu
FORM = """<html><body><form id="download-form" action="https://drive.usercontent.google.com/download" method="get">
<input type="hidden" name="id" value="BBBBBBBBBBBB"><input type="hidden" name="export" value="download">
<input type="hidden" name="confirm" value="t"><input type="hidden" name="uuid" value="u-1"></form></body></html>"""
def big(params): return R(b"RAR" * 100, headers={**BIN, "Content-Disposition": 'attachment; filename="Buyuk.rar"'}) if params.get("uuid") == "u-1" else R(FORM, headers=HTML)
d = os.path.join(T, "g2"); os.makedirs(d); s = S({E.GDRIVE_DL: big}); b = budget(d)
E.gdrive_file(s, "BBBBBBBBBBBB", os.path.join(d, "files"), b)
chk("drive büyük dosya: onay formu izlenir", os.path.basename(b.written[0]) == "Buyuk.rar" and os.path.getsize(b.written[0]) == 300 and s.calls[-1][1].get("uuid") == "u-1")
# kota / özel
def err(code, body, **k):
    d = os.path.join(T, "e%d" % len(os.listdir(T))); os.makedirs(d); b = budget(d)
    try:
        E.gdrive_file(S({E.GDRIVE_DL: R(body, headers=HTML, **k)}), "CCCCCCCCCCCC", os.path.join(d, "files"), b)
    except E.ExternalError as e:
        left = [f for r, _, fs in os.walk(d) for f in fs]
        return e.code == code and not left
    return False
chk("drive kota sayfası: quota, dosya yazılmaz", err("quota", "<html>Sorry, too many users have viewed or downloaded this file recently. quota</html>"))
chk("drive giriş isteyen: private", err("private", "<html><a href='https://accounts.google.com/x'>Sign in</a></html>"))
chk("drive 404: not_found", err("not_found", "x", status=404))
EVIL = FORM.replace("https://drive.usercontent.google.com/download", "https://evil.example/dl")
chk("onay formu başka siteye gidiyorsa izlenmez", err("html", EVIL))

# Drive klasör (iç içe) + Docs girdisi atlanır
def entry(i, href, t): return f'<div class="flip-entry" id="entry-{i}"><a href="{href}"><div class="flip-entry-title">{t}</div></a></div>'
ROOT = "<html>" + entry("FILE00000001", "https://drive.google.com/file/d/FILE00000001/view", "Oyun.exe") + entry("SUB000000001", "https://drive.google.com/drive/folders/SUB000000001", "Oyun_Data") + entry("DOC000000001", "https://docs.google.com/document/d/DOC000000001/edit", "notlar") + "</html>"
SUB = "<html>" + entry("FILE00000002", "https://drive.google.com/file/d/FILE00000002/view", "../../kacis.dat") + "</html>"
s = S({E.GDRIVE_FOLDER + "?id=ROOT00000001": R(ROOT, headers=HTML), E.GDRIVE_FOLDER + "?id=SUB000000001": R(SUB, headers=HTML),
       E.GDRIVE_DL + "?id=FILE00000001": R(b"EXE", headers=BIN), E.GDRIVE_DL + "?id=FILE00000002": R(b"DATA", headers=BIN)})
d = os.path.join(T, "g3"); os.makedirs(d); b = budget(d)
E.gdrive_folder(s, "ROOT00000001", os.path.join(d, "files"), b)
rel = sorted(os.path.relpath(p, os.path.join(d, "files")).replace("\\", "/") for p in b.written)
chk("drive klasör: yapı korunur, '..' temizlenir, Docs atlanır", rel == ["Oyun.exe", "Oyun_Data/kacis.dat"], rel)
chk("hiçbir dosya oyun klasörünün dışına çıkmaz", all(os.path.abspath(p).startswith(os.path.abspath(d) + os.sep) for p in b.written))

# ---- MediaFire (düz ve base64'lü düğme), Yandex, Dropbox
direct = "https://download2390.mediafire.com/abc/55+saniye.rar"
MF1 = f'<html><a class="input popsok" id="downloadButton" href="{direct}">Download (12MB)</a></html>'
MF2 = f'<html><a id="downloadButton" href="javascript:void(0)" data-scrambled-url="{base64.b64encode(direct.encode()).decode()}">Download</a></html>'
chk("mediafire düz adres", E.mediafire_direct(MF1) == direct)
chk("mediafire base64 adres", E.mediafire_direct(MF2) == direct)
d = os.path.join(T, "g4"); os.makedirs(d); b = budget(d)
E.mediafire(S({"https://www.mediafire.com/file/k/55.rar/file": R(MF2, headers=HTML), direct: R(b"RARFILE", headers={**BIN, "Content-Disposition": 'attachment; filename="55 saniye.rar"'})}),
            "https://www.mediafire.com/file/k/55.rar/file", os.path.join(d, "files"), b)
chk("mediafire indirir", os.path.basename(b.written[0]) == "55 saniye.rar")
d = os.path.join(T, "g5"); os.makedirs(d); b = budget(d)
E.yandex(S({E.YANDEX_API: R(json.dumps({"href": "https://downloader.disk.yandex.ru/x?filename=oyun.zip"})), "https://downloader.disk.yandex.ru/x?filename=oyun.zip": R(b"YZIP", headers=BIN)}),
         "https://disk.yandex.com.tr/d/AbC", os.path.join(d, "files"), b)
chk("yandex genel API ile indirir", os.path.basename(b.written[0]) == "oyun.zip")
d = os.path.join(T, "g6"); os.makedirs(d); b = budget(d); s = S({"https://www.dropbox.com/s/abc/oyun.zip?dl=1": R(b"DZIP", headers=BIN)})
E.dropbox(s, "https://www.dropbox.com/s/abc/oyun.zip?dl=0", os.path.join(d, "files"), b)
chk("dropbox dl=1'e çevirir", os.path.basename(b.written[0]) == "oyun.zip" and s.calls[0][0].endswith("dl=1"))

# ---- Mega: gerçek AES ile şifrelenmiş sahte dosya
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
a = list(range(101, 109)); keyraw = struct.pack(">8I", *a)
keyb64 = base64.urlsafe_b64encode(keyraw).decode().rstrip("=")
k, ctr = E.mega_keys(keyb64)
plain = os.urandom(5000)
enc = Cipher(algorithms.AES(k), modes.CTR(ctr)).encryptor(); cipher = enc.update(plain) + enc.finalize()
attr = b'MEGA{"n":"Glitch Oyun.zip"}'; attr += b"\0" * (-len(attr) % 16)
e2 = Cipher(algorithms.AES(k), modes.CBC(b"\0" * 16)).encryptor(); at = base64.urlsafe_b64encode(e2.update(attr) + e2.finalize()).decode().rstrip("=")
d = os.path.join(T, "g7"); os.makedirs(d); b = budget(d)
E.mega(S({E.MEGA_API: R(json.dumps([{"s": 5000, "at": at, "g": "https://gfs.mega.example/dl/x"}])), "https://gfs.mega.example/dl/x": R(cipher, headers=BIN)}), ("HANDLE12", keyb64), os.path.join(d, "files"), b)
chk("mega: ad çözülür, içerik doğru açılır", os.path.basename(b.written[0]) == "Glitch Oyun.zip" and open(b.written[0], "rb").read() == plain)
try:
    E.mega(S({E.MEGA_API: R("[-9]")}), ("HANDLE12", keyb64), os.path.join(d, "f2"), budget(d)); ok = False
except E.ExternalError as e: ok = e.code == "not_found"
chk("mega silinmiş dosya: not_found", ok)

# ---- gerçek HTTP: yarıda kesilen akış → yarım dosya kalmaz
import requests
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", "1000" if self.path == "/kesik" else "400"); self.end_headers()
        self.wfile.write(b"x" * 400)
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
d = os.path.join(T, "g8"); os.makedirs(d)
p = E.save_stream(requests.get(base + "/tam", stream=True), os.path.join(d, "files"), "tam.zip", budget(d))
chk("tam akış kaydedilir", os.path.getsize(p) == 400)
try:
    E.save_stream(requests.get(base + "/kesik", stream=True, timeout=5), os.path.join(d, "files"), "kesik.zip", budget(d)); ok = False
except E.ExternalError as e: ok = e.code == "network"
chk("kesik akış: hata + yarım dosya silinir", ok and sorted(os.listdir(os.path.join(d, "files"))) == ["tam.zip"], os.listdir(os.path.join(d, "files")))
srv.shutdown()
bb = budget(d); bb.left = 100
try:
    E.save_stream(R(b"y" * 500, headers=BIN), os.path.join(d, "files"), "buyuk.zip", bb); ok = False
except E.ExternalError as e: ok = e.code == "too_big"
chk("tavanı aşan dosya: too_big, artık yok", ok and "buyuk.zip" not in os.listdir(os.path.join(d, "files")) and not any(f.endswith(".part") for f in os.listdir(os.path.join(d, "files"))))
try:
    E.save_stream(R(b"<html>hata</html>", headers=HTML), os.path.join(d, "files"), "oyun.zip", budget(d)); ok = False
except E.ExternalError as e: ok = e.code == "html"
chk("HTML hata sayfası dosya diye kaydedilmez", ok)
bc = E._Budget(d, lambda: True, lambda *a: None)
try:
    E.save_stream(R(b"y" * 500, headers=BIN), os.path.join(d, "files"), "iptal.zip", bc); ok = False
except E.ExternalError as e: ok = e.code == "cancelled"
chk("iptal: yarım dosya kalmaz", ok and "iptal.zip" not in os.listdir(os.path.join(d, "files")))

# ---- fetch_game: ilk bağlantı ölü, ikincisi çalışır
g = os.path.join(T, "oyun"); os.makedirs(g)
s = S({E.GDRIVE_DL + "?id=DEAD00000001": R(b"x", 404), E.GDRIVE_DL + "?id=LIVE00000001": R(b"PK" + b"0" * 50, headers={**BIN, "Content-Disposition": 'attachment; filename="oyun.zip"'})})
res = E.fetch_game(s, g, {"external_downloads": ["https://drive.google.com/file/d/DEAD00000001/view", "https://drive.google.com/file/d/LIVE00000001/view"]})
chk("fetch_game: ölü bağlantıdan sonrakine geçer", res["ok"] and os.path.isfile(os.path.join(g, "files", "oyun.zip")) and res["tried"][0][1] == "not_found", res)
res = E.fetch_game(S({}), os.path.join(T, "yok"), {"external_downloads": []}, "<html></html>")
chk("bağlantı yoksa: ok=False, deneme yok", res == {"ok": False, "files": [], "url": None, "tried": []})

# ---- api: kurtarma aşaması yardımcıları + sınıflandırma
from backend import api as API
m_ok = {"errors": []}
m_cut = {"errors": ["Download failed for Big: ('Connection broken: IncompleteRead(1 bytes read, 2 more expected)')"]}
m_ext = {"errors": ["Download failed for upload {'storage': 'external', 'host': 'drive.google.com'}: 404"]}
F = API.JamDeckAPI._itch_failed
chk("yarım itch indirmesi yeniden denenir; dış bağlantı hatası denenmez", F(m_cut) and not F(m_ext) and not F(m_ok))
gd = os.path.join(T, "games"); a = os.path.join(gd, "yazar", "oyun"); os.makedirs(os.path.join(a, "files"))
open(os.path.join(a, "metadata.json"), "w").write(json.dumps({"title": "O", "url": "https://yazar.itch.io/oyun", "errors": []})); open(os.path.join(a, "cover.png"), "w").write("x")
chk("yalnız yan dosyası olan oyun boş sayılır", API.JamDeckAPI._game_is_empty(a) and len(API.JamDeckAPI._raw_game_dirs(gd)) == 1)
json.dump({"ok": False, "tried": [["drive.google.com", "quota"]]}, open(os.path.join(a, ORG.EXTERNAL_NOTE), "w"))
c1 = ORG.classify(a)
chk("dış bağlantı denendi ama inmedi: download_failed/external", c1["problem"] == "download_failed" and c1["detail"]["external"] is True, c1)
open(os.path.join(a, "files", "x.bin"), "w").write("x")
chk("dosya gelince boş sayılmaz", not API.JamDeckAPI._game_is_empty(a))
src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "api.py"), encoding="utf-8").read()
chk("kurtarma aşaması 'indirme bitti'den ÖNCE çalışır", src.index("self._rescue_phase(games_dir") < src.index('"line": "All downloads complete ✓"'))

# ---- yarım indirme: sahte itch-dl ile yeniden deneme (ağ yok)
gd2 = os.path.join(T, "games2"); g2 = os.path.join(gd2, "sonejder", "bsc"); os.makedirs(os.path.join(g2, "files"))
open(os.path.join(g2, "files", "BSC.rar"), "wb").write(b"yarim")
json.dump({"title": "BSC", "url": "https://sonejder.itch.io/bsc", **m_cut}, open(os.path.join(g2, "metadata.json"), "w"))
fake = os.path.join(T, "fake_itch.py")
open(fake, "w").write("""import sys, os, json
url = sys.argv[-1]; a = url.split('//')[1].split('.')[0]; g = url.rstrip('/').split('/')[-1]
d = os.path.join(os.getcwd(), a, g); os.makedirs(os.path.join(d, 'files'), exist_ok=True)
assert not os.path.exists(os.path.join(d, 'metadata.json')), 'metadata kaldirilmamis'
assert not os.listdir(os.path.join(d, 'files')), 'yarim dosya silinmemis'
open(os.path.join(d, 'files', 'BSC.rar'), 'wb').write(b'TAMAMI' * 10)
json.dump({'title': 'BSC', 'url': url, 'errors': []}, open(os.path.join(d, 'metadata.json'), 'w'))
print('ok')
""")
api = API.JamDeckAPI.__new__(API.JamDeckAPI)
api._cancel_dl, api._active_process, logs = False, None, []
api._emit = lambda ev, payload=None: logs.append((ev, payload)); api._log_exc = lambda *a: logs.append(("exc", a))
api._rescue_phase(gd2, [sys.executable, fake], dict(os.environ), 0, lambda x: x)
m2 = json.load(open(os.path.join(g2, "metadata.json")))
chk("yarım indirme yeniden denenir ve tamamlanır", m2["errors"] == [] and open(os.path.join(g2, "files", "BSC.rar"), "rb").read() == b"TAMAMI" * 10
    and not os.path.exists(os.path.join(g2, "metadata.json.retry")), [l for l in logs if l[0] == "exc"])
# yeniden deneme de başarısızsa eski metadata geri gelir (oyun listeden düşmez)
json.dump({"title": "BSC", "url": "https://sonejder.itch.io/bsc", **m_cut}, open(os.path.join(g2, "metadata.json"), "w"))
open(fake, "w").write("import sys; sys.exit(1)")
open(os.path.join(g2, "files", "kalsin.txt"), "w").write("x")   # boş sayılmasın → ağ aşamasına girmesin
api._RETRY_ROUNDS = 1
requests.Session.get = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("test: ağ yok"))   # sayfa okuması ağa çıkmasın
api._rescue_phase(gd2, [sys.executable, fake], dict(os.environ), 0, lambda x: x)
chk("yeniden deneme başarısız: metadata geri konur", os.path.isfile(os.path.join(g2, "metadata.json")) and not os.path.exists(os.path.join(g2, "metadata.json.retry")))

print(f"\n{'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
