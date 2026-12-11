# -*- coding: utf-8 -*-
"""Oy bağlantıları etkinlik boyunca sabit (karar 1): seçmen + kod panosu token'ları veri klasöründe
(links.json, atomik) saklanır, uygulama/sunucu yeniden başlayınca AYNI bağlantılar kullanılır.
Yalnız "Oylamayı sıfırla" yeni bağlantı üretir. Yanlış token 404, token biçimi/uzunluğu aynı.
Telefondan yönetim eşleştirmesi ve /api/results token'ı her çalıştırmada yenidir (gevşetilmedi).
Eski kurulum (links.json yok) ve bozuk dosya sorunsuz açılır.
Çalıştır: python tests/stable_links_test.py
"""
import http.client
import json
import os
import re
import socket
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="jd_links_")
os.environ["LOCALAPPDATA"] = TMP
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import backend.voting_server as VS   # noqa: E402
import backend.api as A               # noqa: E402

assert os.path.abspath(VS.DATA_DIR).startswith(os.path.abspath(TMP)), VS.DATA_DIR

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:240]) if (extra != "" and not ok) else ""))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path)
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


CFG = {"scale": 10, "categories": [{"id": "overall", "label": "G", "weight": 100, "enabled": True}],
       "rateLimit": {"enabled": False},
       "groups": {"jury": {"enabled": True, "weight": 60, "label": "J", "access": "codes", "codeCount": 2},
                  "audience": {"enabled": True, "weight": 40, "label": "A", "access": "open", "limit": 0}}}
TOK_RE = re.compile(r"^[A-Za-z0-9_-]{22,}$")
LINKS = getattr(VS, "LINKS_FILE", os.path.join(VS.DATA_DIR, "links.json"))


def start():
    s = VS.VotingServer()
    info = s.start(port=free_port(), config=json.loads(json.dumps(CFG)))
    assert info["ok"], info
    return s, info


# 1) eski kurulum: links.json yok → çalışır, dosya oluşur
chk("eski veri klasöründe links.json yok", not os.path.exists(LINKS))
s1, i1 = start()
chk("ilk başlatma: bağlantı dosyası veri klasörüne yazıldı", os.path.exists(LINKS), LINKS)
chk("token biçimi/uzunluğu aynı (≥128 bit urlsafe)",
    all(TOK_RE.match(t) for t in list(i1["group_tokens"].values()) + list(i1["board_tokens"].values())))
chk("pano token'ları seçmen token'larından farklı", not set(i1["board_tokens"].values()) & set(i1["group_tokens"].values()))
on_disk = open(LINKS, encoding="utf-8").read()
chk("dosyada PIN / oy / kod yok, yalnız bağlantı token'ları", "codeCount" not in on_disk and "pin" not in on_disk.lower())
port1, admin1 = i1["port"], i1["admin_token"]
s1.stop()

# 2) yeniden başlat → aynı bağlantılar
s2, i2 = start()
chk("yeniden başlatınca seçmen bağlantıları AYNI", i2["group_tokens"] == i1["group_tokens"], (i1["group_tokens"], i2["group_tokens"]))
chk("yeniden başlatınca kod panosu bağlantıları AYNI", i2["board_tokens"] == i1["board_tokens"])
chk("urls aynı token'ları taşır", all(i2["urls"][g].endswith("/v/" + i1["group_tokens"][g]) for g in i1["group_tokens"]))
chk("/api/results token'ı her çalıştırmada yeni (gevşetilmedi)", i2["admin_token"] != admin1)
p2 = i2["port"]
chk("eski (kalıcı) seçmen bağlantısı açılıyor", get(p2, "/v/" + i1["group_tokens"]["audience"]) == 200)
chk("kalıcı kod panosu açılıyor", get(p2, "/k/" + i1["board_tokens"]["jury"]) == 200)
chk("yanlış token hâlâ 404", get(p2, "/v/" + i1["group_tokens"]["audience"][:-1] + "x") == 404)
chk("seçmen token'ıyla /k/ hâlâ 404", get(p2, "/k/" + i1["group_tokens"]["jury"]) == 404)

# 3) Oylamayı sıfırla (çalışırken) → yeni bağlantılar, eskisi 404, yenisi çalışır, dosya güncel
old = dict(i2["group_tokens"])
api = A.JamDeckAPI()
api._voting = s2
api._voting_info = dict(i2)
r = api.resetVotes()
st = api.getVotingStatus()
chk("sıfırla ok", r.get("ok") is True, r)
chk("sıfırlama sonrası durum yeni seçmen token'larını verir", st.get("group_tokens") and st["group_tokens"] != old
    and set(st["group_tokens"]) == set(old), st.get("group_tokens"))
chk("sıfırlama sonrası pano token'ları da yeni", st.get("board_tokens") and st["board_tokens"] != i2["board_tokens"])
chk("sıfırlama sonrası urls yeni token'la", all(st["urls"][g].endswith("/v/" + st["group_tokens"][g]) for g in old))
chk("sıfırlama sonrası eski seçmen bağlantısı 404", get(p2, "/v/" + old["audience"]) == 404)
chk("sıfırlama sonrası yeni seçmen bağlantısı 200", get(p2, "/v/" + st["group_tokens"]["audience"]) == 200)
new_tokens = dict(st["group_tokens"])
s2.stop()
s3, i3 = start()
chk("sıfırlamadan sonra yeniden başlatma: sıfırlamadaki yeni bağlantılar korunur", i3["group_tokens"] == new_tokens)
s3.stop()

# 4) sunucu KAPALIYKEN sıfırla → sonraki başlatmada yeni bağlantılar
api2 = A.JamDeckAPI()
r = api2.resetVotes()
s4, i4 = start()
chk("kapalıyken sıfırla → yeni bağlantılar", r.get("ok") and i4["group_tokens"] != new_tokens, (new_tokens, i4["group_tokens"]))
s4.stop()

# 5) erişim kodu yenileme bağlantıyı değiştirmez (yalnız kodlar)
s5, i5 = start()
s5.regenerate_codes("jury")
s5.stop()
s6, i6 = start()
chk("kod yenileme seçmen bağlantısını değiştirmez", i6["group_tokens"] == i5["group_tokens"])
s6.stop()

# 6) bozuk / elle bozulmuş dosya → açılış çökmez, yeni geçerli bağlantılar
open(LINKS, "w", encoding="utf-8").write("{bozuk")
s7, i7 = start()
chk("bozuk links.json: sunucu açılır, geçerli token'lar", all(TOK_RE.match(t) for t in i7["group_tokens"].values()))
s7.stop()
json.dump({"voter": {"audience": "kisa"}, "board": {"jury": 5}}, open(LINKS, "w", encoding="utf-8"))
s8, i8 = start()
chk("geçersiz token değerleri kullanılmaz (yenisi üretilir)",
    i8["group_tokens"]["audience"] != "kisa" and all(TOK_RE.match(t) for t in i8["board_tokens"].values()))
s8.stop()

# 7) yeni grup eklenince yalnız o grup yeni token alır; diğerleri aynı kalır
s9, i9 = start()
s9.stop()
CFG["groups"]["team"] = {"enabled": True, "weight": 10, "label": "T", "access": "open"}
s10, i10 = start()
chk("yeni grup eklenince eski grupların bağlantısı değişmez",
    i10["group_tokens"]["jury"] == i9["group_tokens"]["jury"] and i10["group_tokens"]["audience"] == i9["group_tokens"]["audience"]
    and TOK_RE.match(i10["group_tokens"].get("team", "")))
s10.stop()

# 8) telefondan yönetim token'ı süreç başına (kalıcı değil)
try:
    from backend.admin_panel import AdminPanel
    a1 = AdminPanel(VS.DATA_DIR)
    a1.enable()
    t1 = a1.info().get("token")
    a2 = AdminPanel(VS.DATA_DIR)
    a2.enable()
    t2 = a2.info().get("token")
    chk("telefondan yönetim bağlantısı her çalıştırmada yeni", t1 and t2 and t1 != t2)
    chk("yönetim token'ı diske yazılmadı", t1 not in open(LINKS, encoding="utf-8").read())
except Exception as e:   # pragma: no cover
    chk("telefondan yönetim token'ı denetlenebildi", False, repr(e))

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
