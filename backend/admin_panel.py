"""Telefondan yönetim (admin) paneli — eşleştirme, oturum, hız sınırı, denetim kaydı.

Panel, oylama sunucusunun (voting_server) /admin yollarından sunulur; bu modül HTTP'den
bağımsız güvenlik çekirdeğidir. Uygulama (api.JamDeckAPI) bir AdminPanel örneği tutar;
oylama sunucusu yeniden başlasa da panel durumu (token, oturumlar) korunur.

Tehdit modeli: projektör dizüstünü AYNALAR → masaüstünde görünen her şey salona görünür.
Bu yüzden masaüstünde HİÇBİR sır gösterilmez; QR (token'lı bağlantı) herkese açık sayılır.

Akış ("cihazda kod, masaüstünde onay"):
  1) Masaüstünde "Telefondan yönetim: Aç" → 256 bit token (secrets.token_urlsafe(32)).
     Diskte YALNIZ token'ın SHA-256 özeti durur (admin.json). Token gizli değildir; yalnız
     internetteki tarayıcıların paneli bulamaması (düz 404) içindir.
  2) Telefon GET /admin/<token> → onaysız oturum çerezi (HttpOnly, SameSite=Strict,
     Path=/admin, https ise Secure) + sayfaya gömülü oturuma özgü CSRF değeri.
  3) Telefon POST /admin/api/pair → sunucu bir BAĞLANMA İSTEĞİ açar: 4 haneli eşleştirme
     kodu (bekleyenler arasında benzersiz) + yalnız bu yanıtta dönen istek anahtarı (key).
     Telefon kodu KENDİ ekranında gösterir; masaüstü kartı bekleyen istekleri listeler.
  4) Organizatör masaüstünde kendi telefonundaki kodla eşleşen isteği onaylar (yalnız
     pywebview köprüsü; HTTP'de onay ucu YOK). Onay isteğe/oturuma bağlıdır, koda değil:
     kodu (projektörden) gören biri bir şey kazanmaz.
  5) Telefon POST /admin/api/claim {key} → onaylanmış isteğin anahtarı doğruysa oturum
     kimliği DÖNDÜRÜLÜR (yeni çerez) ve yetkili olur. Anahtar yalnız isteği açan sayfada
     olduğundan, kurbanın tarayıcısına çerez yerleştiren biri (session fixation) onaylanan
     oturumu sahiplenemez.
  6) Reddedilen istek düşer, o IP REJECT_COOLDOWN boyunca yeni istek açamaz. Onaylanmayan
     istek REQ_TTL sonra düşer. Bağlı cihazlar kartta listelenir, tek tek "Çıkar"ılabilir.
     "Bağlantıyı yenile" / "Kapat": tüm oturumlar ve istekler anında düşer.

Sel koruması: aynı anda en çok MAX_REQ bekleyen istek, IP başına REQ_PER_IP; sınır dolunca
YENİ istek reddedilir (organizatörün zaten listede olan isteği düşmez). Masaüstüne giden
"admin:pair" olayı saniyede en çok bir kez.

Kapsam dışı (bilerek): dosya yolu / komut / ayar alan HİÇBİR eylem; eylem beyaz listesi ve
parametre doğrulaması api.JamDeckAPI._admin_exec içindedir.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections import deque

COOKIE_NAME = "jd_admin"
CODE_LEN = 4

# Eylemler: beyaz liste (api._admin_exec ile aynı küme; burada yalnız biçim denetimi için)
ACTION_RE = re.compile(r"^[a-z]{2,12}\.[a-z]{2,12}$")


def _h(s):
    return hashlib.sha256(str(s).encode("utf-8")).hexdigest()


# Kullanıcı aracısı (User-Agent) özeti: saldırgan denetimindeki başlıktan HİÇBİR metin
# aktarılmaz; yalnız sabit sözlükten cihaz · tarayıcı adı seçilir.
_UA_DEV = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
           ("Macintosh", "Mac"), ("CrOS", "ChromeOS"), ("Linux", "Linux"))
_UA_BR = (("SamsungBrowser", "Samsung"), ("EdgiOS", "Edge"), ("EdgA", "Edge"), ("Edg/", "Edge"),
          ("OPR/", "Opera"), ("FxiOS", "Firefox"), ("Firefox/", "Firefox"), ("CriOS", "Chrome"),
          ("Chrome/", "Chrome"), ("Safari/", "Safari"))


def ua_summary(ua):
    ua = str(ua or "")[:512]
    dev = next((n for k, n in _UA_DEV if k in ua), "?")
    br = next((n for k, n in _UA_BR if k in ua), "?")
    return "%s · %s" % (dev, br)


class AdminPanel:
    PENDING_TTL = 10 * 60          # onaysız oturum ömrü
    IDLE_TTL = 6 * 3600            # yetkili oturum: bu kadar sessiz kalırsa düşer
    ABS_TTL = 24 * 3600            # yetkili oturum: mutlak üst ömür
    MAX_AUTHED = 6                 # aynı anda en çok yetkili cihaz
    MAX_PENDING = 30               # onaysız oturum sınırı (eskisi atılır)
    MAX_REQ = 5                    # aynı anda en çok bekleyen bağlanma isteği
    REQ_PER_IP = 1                 # IP başına bekleyen istek
    REQ_TTL = 120                  # onaylanmayan / sahiplenilmeyen istek ömrü (sn)
    REJECT_COOLDOWN = 60           # reddedilen IP bu kadar sn yeni istek açamaz
    PAIR_PER_MIN = 30              # tüm kaynaklardan dakikada en çok yeni istek
    REQ_PER_MIN_IP = 300           # /admin isteği: IP başına dakikada
    REQ_PER_MIN_ALL = 1200         # /admin isteği: genel dakikada (yalnız onaysız istekler)
    REQ_PER_MIN_SESSION = 600      # yetkili cihaz: oturum başına dakikada (genel havuzdan AYRI)
    AUDIT_DENIED_PER_MIN = 30      # reddedilen token denemesi: dakikada en çok bu kadar kayıt satırı
    CMD_TIMEOUT = 6.0              # masaüstü onayı bekleme süresi (sn)

    def __init__(self, data_dir, log_path=None, emit=None):
        self.data_dir = str(data_dir)
        self.state_file = os.path.join(self.data_dir, "admin.json")
        self.log_path = log_path or os.path.join(self.data_dir, "app.log")
        self.emit = emit or (lambda ev, p: None)
        self.enabled = False
        self._token = None           # ham token (yalnız bellek)
        self._token_hash = None
        self._gen = 0
        self._sessions = {}          # sha256(sid) -> oturum
        self._reqs = {}              # istek id -> {"sh", "code", "key_h", "ip", "ua", "created", "approved"}
        self._ip_cool = {}           # ip -> ret sonrası yeni istek açılabilecek an
        self._pair_times = deque()
        self._pair_emit = 0.0
        self._req = {}               # ip -> deque(ts)
        self._req_all = deque()
        self._lock = threading.RLock()
        self._cmd_lock = threading.Lock()
        self._acks = {}              # cmd id -> {"ev": Event, "res": dict}
        self._desk = {}              # masaüstü anlık durumu
        self._desk_ts = 0.0
        self._ver = 0
        self._denied_log = deque()   # denetim kaydı seli sınırı (reddedilen token denemeleri)
        self._denied_drop = 0

    # ------------------------------------------------------------ yaşam döngüsü
    def _mint(self):
        self._token = secrets.token_urlsafe(32)
        self._token_hash = _h(self._token)
        self._gen += 1
        self._sessions = {}
        self._reqs = {}
        self._ip_cool = {}
        self._pair_times.clear()
        self._save()

    def _save(self):
        """Diske yalnız özet + nesil + zaman (ham token ASLA)."""
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            tmp = self.state_file + ".%d.tmp" % threading.get_ident()
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"tokenHash": self._token_hash, "gen": self._gen,
                           "enabled": bool(self.enabled), "ts": int(time.time())}, f)
            os.replace(tmp, self.state_file)
        except OSError:
            pass

    def enable(self):
        with self._lock:
            if not self.enabled or not self._token:
                self.enabled = True
                self._mint()
            self.audit("panel.enable", None, "-", "ok")
            return self.info()

    def disable(self):
        with self._lock:
            self.enabled = False
            self._token = self._token_hash = None
            self._sessions = {}
            self._reqs = {}
            self._save()
            self.audit("panel.disable", None, "-", "ok")
            return self.info()

    def regenerate(self):
        """Yeni token; eski token, TÜM oturumlar ve bekleyen istekler anında geçersiz."""
        with self._lock:
            if not self.enabled:
                return self.info()
            self._mint()
            self.audit("panel.regenerate", None, "-", "ok")
            return self.info()

    def info(self):
        """Masaüstü kartı. Sır İÇERMEZ (token yalnız QR bağlantısında; o da sır sayılmaz):
        bekleyen istekler (kod + sabit sözlükten cihaz özeti) ve bağlı cihazlar."""
        with self._lock:
            self._prune()
            now = time.time()
            reqs = sorted(self._reqs.items(), key=lambda kv: kv[1]["created"])
            return {"enabled": self.enabled, "token": self._token if self.enabled else None,
                    "devices": self.device_count(), "gen": self._gen,
                    "requests": [{"id": rid, "code": r["code"], "ua": r["ua"],
                                  "age": int(now - r["created"]), "approved": bool(r["approved"])}
                                 for rid, r in reqs] if self.enabled else [],
                    "deviceList": sorted(({"id": s["dev"], "ua": s["ua"], "age": int(now - s["created"])}
                                          for s in self._sessions.values() if s["authed"]),
                                         key=lambda d: -d["age"]) if self.enabled else []}

    def device_count(self):
        with self._lock:
            return sum(1 for s in self._sessions.values() if s["authed"])

    # ------------------------------------------------------------ token / oturum
    def check_token(self, token):
        """Panel açık ve token doğru mu (sabit zamanlı)."""
        if not isinstance(token, str) or not (20 <= len(token) <= 128):
            hmac.compare_digest(_h(token or ""), "0" * 64)
            return False
        with self._lock:
            want = self._token_hash
            ok_state = self.enabled and want
        if not ok_state:
            hmac.compare_digest(_h(token), "0" * 64)
            return False
        return hmac.compare_digest(_h(token), want)

    def _prune(self):
        now = time.time()
        dead = []
        for k, s in self._sessions.items():
            if s["authed"]:
                if now - s["seen"] > self.IDLE_TTL or now - s["created"] > self.ABS_TTL:
                    dead.append(k)
            elif now - s["created"] > self.PENDING_TTL:
                dead.append(k)
        for k in dead:
            self._sessions.pop(k, None)
        for rid in [rid for rid, r in self._reqs.items()
                    if now - r["created"] > self.REQ_TTL or r["sh"] not in self._sessions]:
            r = self._reqs.pop(rid)
            s = self._sessions.get(r["sh"])
            if s is not None and s.get("req") == rid:
                s["req"] = None
                s["pair"] = "expired"
        for ip in [ip for ip, t in self._ip_cool.items() if t <= now]:
            self._ip_cool.pop(ip, None)

    def new_session(self, ip, ua=""):
        """Token doğrulandıktan sonra onaysız oturum aç; çerez değerini döndür."""
        with self._lock:
            self._prune()
            pend = sorted((s["created"], k) for k, s in self._sessions.items() if not s["authed"])
            while len(pend) >= self.MAX_PENDING:
                self._sessions.pop(pend.pop(0)[1], None)
            self._prune()
            sid = secrets.token_urlsafe(32)
            now = time.time()
            self._sessions[_h(sid)] = {"authed": False, "created": now, "seen": now, "ip": ip,
                                       "gen": self._gen, "dev": secrets.token_hex(4),
                                       "ua": ua_summary(ua), "req": None, "pair": "none",
                                       # API başlığı (X-JamDeck-Admin) için oturum sırrı: çerezden
                                       # bağımsız, yalnız gezinmeyle açılan sayfaya gömülür
                                       "csrf": secrets.token_urlsafe(24)}
            return sid

    def session(self, sid):
        """Çerezdeki oturum (geçerliyse) — yoksa None. Panel kapalıyken her zaman None."""
        if not isinstance(sid, str) or not (20 <= len(sid) <= 128):
            return None
        with self._lock:
            if not self.enabled:
                return None
            self._prune()
            s = self._sessions.get(_h(sid))
            if s is None or s["gen"] != self._gen:
                return None
            s["seen"] = time.time()
            return s

    @staticmethod
    def csrf_ok(sess, value):
        want = (sess or {}).get("csrf") if isinstance(sess, dict) else None
        if not want or not isinstance(value, str) or len(value) > 128:
            return False
        return hmac.compare_digest(value.encode("utf-8", "replace"), want.encode("utf-8"))

    def drop(self, sid):
        with self._lock:
            s = self._sessions.pop(_h(sid or ""), None)
            if s is not None and s.get("req"):
                self._reqs.pop(s["req"], None)

    # ------------------------------------------------------------ eşleştirme (telefon)
    def _new_code(self):
        used = {r["code"] for r in self._reqs.values()}
        while True:
            c = "%0*d" % (CODE_LEN, secrets.randbelow(10 ** CODE_LEN))
            if c not in used:
                return c

    def request_pair(self, sid, ip):
        """Bağlanma isteği aç (aynı oturumun eski isteğinin yerine geçer). Sınır dolunca YENİ
        istek reddedilir; listede bekleyen (organizatörün) istek düşmez."""
        now = time.time()
        with self._lock:
            s = self.session(sid)
            if s is None:
                return {"ok": False, "error": "auth"}
            if s["authed"]:
                return {"ok": False, "error": "authed"}
            cool = self._ip_cool.get(ip, 0) - now
            if cool > 0:
                return {"ok": False, "error": "cooldown", "wait": int(cool + 0.999)}
            while self._pair_times and now - self._pair_times[0] > 60:
                self._pair_times.popleft()
            if len(self._pair_times) >= self.PAIR_PER_MIN:
                return {"ok": False, "error": "busy"}
            sh = _h(sid)
            others = [r for rid, r in self._reqs.items() if rid != s.get("req")]
            if sum(1 for r in others if r["ip"] == ip) >= self.REQ_PER_IP or len(others) >= self.MAX_REQ:
                return {"ok": False, "error": "busy"}
            if s.get("req"):
                self._reqs.pop(s["req"], None)
            self._pair_times.append(now)
            rid = secrets.token_urlsafe(12)
            key = secrets.token_urlsafe(24)
            code = self._new_code()
            self._reqs[rid] = {"sh": sh, "code": code, "key_h": _h(key), "ip": ip, "ua": s["ua"],
                               "created": now, "approved": False}
            s["req"] = rid
            s["pair"] = "pending"
            self.audit("pair.request", s, ip, "code_issued")
            self._notify_pair(now)
            return {"ok": True, "code": code, "key": key, "ttl": self.REQ_TTL}

    def _notify_pair(self, now):
        if now - self._pair_emit >= 1.0:
            self._pair_emit = now
            self.emit("admin:pair", {"n": len(self._reqs)})

    def pair_status(self, s):
        with self._lock:
            self._prune()
            r = self._reqs.get(s.get("req") or "")
            out = {"status": s.get("pair", "none")}
            if r is not None:
                out["status"] = "approved" if r["approved"] else "pending"
                out["code"] = r["code"]
                out["ttl"] = max(0, int(self.REQ_TTL - (time.time() - r["created"])))
            return out

    def claim(self, sid, key, ip):
        """Onaylanmış isteği isteği AÇAN sayfa (key) sahiplenir → oturum kimliği döner, yetkili
        olur. Yalnız çereze sahip olmak yetmez (sabitleme); yalnız kodu bilmek hiç yetmez."""
        with self._lock:
            s = self.session(sid)
            if s is None:
                return {"ok": False, "error": "auth"}
            if s["authed"]:
                return {"ok": True}
            st = self.pair_status(s)
            r = self._reqs.get(s.get("req") or "")
            if r is None or not r["approved"]:
                return dict({"ok": False, "error": st["status"]}, **{k: v for k, v in st.items() if k == "ttl"})
            if not (isinstance(key, str) and len(key) <= 128
                    and hmac.compare_digest(_h(key), r["key_h"])):
                self.audit("pair.claim", s, ip, "bad_key")
                return {"ok": False, "error": "pending"}
            if self.device_count() >= self.MAX_AUTHED:
                return {"ok": False, "error": "too_many"}
            self._reqs.pop(s["req"], None)
            self._sessions.pop(_h(sid), None)
            new_sid = secrets.token_urlsafe(32)
            now = time.time()
            s.update({"authed": True, "created": now, "seen": now, "req": None, "pair": "approved", "ip": ip})
            self._sessions[_h(new_sid)] = s
            self.audit("pair.claim", s, ip, "ok")
            self.emit("admin:devices", {"devices": self.device_count()})
            return {"ok": True, "sid": new_sid}

    # ------------------------------------------------------------ eşleştirme (masaüstü)
    def approve(self, rid):
        """Yalnız masaüstü (pywebview köprüsü). Onay isteğe bağlıdır; aynı isteğe iki onay,
        yenileme ya da ret ile yarışta biri kazanır, diğeri 'gone' alır."""
        with self._lock:
            self._prune()
            r = self._reqs.get(rid) if isinstance(rid, str) else None
            if r is None:
                return {"ok": False, "error": "gone"}
            if r["approved"]:
                return {"ok": False, "error": "gone"}
            if self.device_count() >= self.MAX_AUTHED:
                return {"ok": False, "error": "too_many"}
            s = self._sessions.get(r["sh"])
            if s is None or s["gen"] != self._gen:
                self._reqs.pop(rid, None)
                return {"ok": False, "error": "gone"}
            r["approved"] = True
            r["created"] = time.time()   # sahiplenme için yeni REQ_TTL
            s["pair"] = "approved"
            self.audit("pair.approve", s, r["ip"], "ok")
            return {"ok": True}

    def reject(self, rid):
        with self._lock:
            r = self._reqs.pop(rid, None) if isinstance(rid, str) else None
            if r is None:
                return {"ok": False, "error": "gone"}
            s = self._sessions.get(r["sh"])
            if s is not None:
                s["req"] = None
                s["pair"] = "rejected"
            self._ip_cool[r["ip"]] = time.time() + self.REJECT_COOLDOWN
            self.audit("pair.reject", s, r["ip"], "ok")
            return {"ok": True}

    def reject_all(self):
        with self._lock:
            n = 0
            for rid in [rid for rid, r in self._reqs.items() if not r["approved"]]:
                n += 1 if self.reject(rid).get("ok") else 0
            return {"ok": True, "n": n}

    def kick(self, dev):
        """Bağlı cihazı çıkar (masaüstü). Eski çerezi anında geçersiz."""
        with self._lock:
            for k, s in list(self._sessions.items()):
                if s["authed"] and s["dev"] == dev:
                    self._sessions.pop(k, None)
                    self.audit("device.kick", s, "-", "ok")
                    self.emit("admin:devices", {"devices": self.device_count()})
                    return {"ok": True}
            return {"ok": False, "error": "gone"}

    # ------------------------------------------------------------ hız sınırı
    def rate_ok(self, ip, sess=None):
        """Yetkili oturum kendi kovasını kullanır: token'sız bir sel genel havuzu doldursa da
        organizatörün telefonu 429 almaz. Diğer her istek: önce genel, sonra IP sınırı."""
        now = time.time()
        with self._lock:
            if isinstance(sess, dict) and sess.get("authed"):
                q = sess.setdefault("rq", deque())
                while q and now - q[0] > 60:
                    q.popleft()
                if len(q) >= self.REQ_PER_MIN_SESSION:
                    return False
                q.append(now)
                return True
            while self._req_all and now - self._req_all[0] > 60:
                self._req_all.popleft()
            if len(self._req_all) >= self.REQ_PER_MIN_ALL:
                return False                     # yeni IP kovası AÇILMAZ (tablo şişmez)
            q = self._req.get(ip)
            if q is None:
                if len(self._req) >= 5000:
                    # yalnız bayat kovalar atılır; tümünü silmek saldırganın kendi sınırını da
                    # sıfırlıyordu. Genel sınır (≤ REQ_PER_MIN_ALL yeni kova/dk) tabloyu sınırlar.
                    for k in [k for k, d in self._req.items() if not d or now - d[-1] > 60]:
                        self._req.pop(k, None)
                    if len(self._req) >= 5000:
                        return False
                q = self._req[ip] = deque()
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.REQ_PER_MIN_IP:
                return False
            q.append(now)
            self._req_all.append(now)
            return True

    # ------------------------------------------------------------ masaüstü durumu
    def set_desk_state(self, state):
        if not isinstance(state, dict):
            return {"ok": False}
        try:
            if len(json.dumps(state)) > 512 * 1024:
                return {"ok": False, "error": "too_big"}
        except (TypeError, ValueError):
            return {"ok": False}
        with self._lock:
            if state != self._desk:
                self._ver += 1
            self._desk = state
            self._desk_ts = time.time()
        return {"ok": True}

    def desk_state(self):
        with self._lock:
            return dict(self._desk), self._desk_ts, self._ver

    # ------------------------------------------------------------ komut / onay
    def begin_command(self):
        """Aynı anda tek komut (çift dokunma / iki telefon yarışı). Meşgulse None."""
        if not self._cmd_lock.acquire(blocking=False):
            return None
        cid = secrets.token_hex(8)
        with self._lock:
            self._acks[cid] = {"ev": threading.Event(), "res": None}
        return cid

    def end_command(self, cid):
        with self._lock:
            self._acks.pop(cid, None)
        try:
            self._cmd_lock.release()
        except RuntimeError:
            pass

    def wait_ack(self, cid, timeout=None):
        with self._lock:
            a = self._acks.get(cid)
        if a is None:
            return None
        if not a["ev"].wait(self.CMD_TIMEOUT if timeout is None else timeout):
            return None
        return a["res"]

    def ack(self, cid, result):
        with self._lock:
            a = self._acks.get(str(cid or ""))
            if a is None:
                return {"ok": False}
            a["res"] = result if isinstance(result, dict) else {"ok": bool(result)}
            a["ev"].set()
        return {"ok": True}

    # ------------------------------------------------------------ denetim kaydı
    def audit_denied(self, action, ip):
        """Reddedilen token denemesi: dakikada en çok AUDIT_DENIED_PER_MIN satır (sel app.log'u
        şişirmesin); atlananlar bir sonraki yazılan satırda sayı olarak bildirilir."""
        now = time.time()
        with self._lock:
            while self._denied_log and now - self._denied_log[0] > 60:
                self._denied_log.popleft()
            if len(self._denied_log) >= self.AUDIT_DENIED_PER_MIN:
                self._denied_drop += 1
                return
            self._denied_log.append(now)
            dropped, self._denied_drop = self._denied_drop, 0
        self.audit(action, None, ip, "denied" + (":suppressed=%d" % dropped if dropped else ""))

    def audit(self, action, sess, ip, result):
        """app.log'a tek satır: zaman, eylem, cihaz (rastgele kısa kimlik), IP, sonuç.
        Token / çerez / istek anahtarı / eşleştirme kodu ASLA yazılmaz."""
        dev = (sess or {}).get("dev", "-") if isinstance(sess, dict) else "-"
        line = "%s [admin] action=%s device=%s ip=%s result=%s\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S"), _clean(action), _clean(dev), _clean(ip), _clean(result))
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line)
        except OSError:
            pass


def _clean(s):
    return re.sub(r"[^\w.:=\-]", "_", str(s))[:80]
