"""Jam adresi → oyun listesi aşaması (itch-dl öncesi denetim, hata mesajları, takılma, iptal,
metadata'dan takım/başlık). AĞ YOK: itch.io yanıtları tests/fixtures altındaki gerçek jam
verisinden kesitlerle ya da sahte süreçle taklit edilir; API anahtarı kullanılmaz.

Hata metinleri itch-dl 1.0.1'in gerçek çıktısından alındı (2026-12 QA koşusu: 404 jam, boş jam,
yarım entries.json, 503, 429 RetryError, kimliksiz sayfa).
Çalıştır: python tests/itch_listing_test.py
"""
import json
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="jd_listing_")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "localappdata")   # gerçek veriye dokunma
sys.path.insert(0, ROOT)
import backend.api as A  # noqa: E402
from backend.api import JamDeckAPI, ItchProgressParser, check_itch_url, classify_itch_failure  # noqa: E402

assert str(A.DATA_DIR).startswith(TMP), A.DATA_DIR
FIX = os.path.join(ROOT, "tests", "fixtures")
P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P += bool(ok)
    F += not ok
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


# ------------------------------------------------------------ 1) adres denetimi
J = "https://itch.io/jam/gmtk-2024"
cases = [
    ("https://itch.io/jam/gmtk-2024", True, J, "jam"),
    ("  https://itch.io/jam/gmtk-2024  ", True, J, "jam"),
    ("https://itch.io/jam/brackeys-12/entries?sort=rating#top", True, "https://itch.io/jam/brackeys-12", "jam"),
    ("https://itch.io/jam/gmtk-2024/rate/2914774", True, J, "jam"),
    ("itch.io/jam/gmtk-2024", True, J, "jam"),                       # şemasız: eskiden traceback
    ("HTTPS://ITCH.IO/jam/gmtk-2024", True, J, "jam"),               # büyük harf: eskiden "Unknown domain"
    ("http://www.itch.io/jam/gmtk-2024/", True, J, "jam"),
    ("\u200bhttps://itch.io/jam/gmtk-2024\ufeff", True, J, "jam"),  # kopyala-yapıştır görünmez karakter
    ("https://justin_c.itch.io/brain-worm?ref=jam", True, "https://justin_c.itch.io/brain-worm", "game"),
    ("", False, "empty_url", None),
    ("   ", False, "empty_url", None),
    ("https://itch.io/jam", False, "bad_url", None),
    ("https://itch.io/jam/", False, "bad_url", None),
    ("https://itch.io/games/tag-horror", False, "not_jam", None),    # tarama: binlerce oyun inerdi
    ("https://itch.io/my-purchases", False, "not_jam", None),        # satın alınan HER ŞEY inerdi
    ("https://itch.io/c/123/my-collection", False, "not_jam", None),
    ("https://itch.io/", False, "not_jam", None),
    ("https://somedev.itch.io/", False, "not_jam", None),            # geliştiricinin TÜM oyunları
    ("https://ldjam.com/events/ludum-dare/56", False, "not_itch", None),
    ("https://evil.com/itch.io/jam/x", False, "not_itch", None),
    ("https://itch.io.evil.com/jam/x", False, "not_itch", None),
    ("ftp://itch.io/jam/x", False, "bad_url", None),
]
for raw, ok, want, kind in cases:
    r = check_itch_url(raw)
    if ok:
        chk(f"url ok: {raw!r}", r["ok"] and r["url"] == want and r["kind"] == kind, str(r))
    else:
        chk(f"url rejected: {raw!r} -> {want}", (not r["ok"]) and r["error"] == want and len(r["message"]) > 20, str(r))

# yerel entries.json (itch-dl'ın çevrimdışı yolu) olduğu gibi geçer; boşluklu yol da
local = os.path.join(TMP, "my jam", "entries.json")
os.makedirs(os.path.dirname(local))
open(local, "w").write('{"jam_games": []}')
r = check_itch_url(f'"{local}"')
chk("local entries.json path accepted unchanged (spaces kept)", r["ok"] and r["kind"] == "file" and r["url"] == local, str(r))


# ------------------------------------------------------------ 2) itch-dl hata çıktısı → tek anlaşılır satır
def tb(*frames_and_last):
    return ["Traceback (most recent call last):\n"] + [l + "\n" for l in frames_and_last]


FRAMES = [
    '  File "C:\\JamDeck\\main.py", line 46, in run_itch_dl',
    "    return _itch_run()",
    "           ^^^^^^^^^^^",
    '  File "...\\itch_dl\\handlers.py", line 26, in get_game_jam_json',
    '    raise ItchDownloadError(f"Could not download the game jam site: {r.status_code} {r.reason}")',
]
OUT = {
    "jam_not_found": tb(*FRAMES, "itch_dl.utils.ItchDownloadError: Could not download the game jam site: 404 Not Found"),
    "itch_unavailable": tb(*FRAMES, "itch_dl.utils.ItchDownloadError: Could not download the game jam site: 503 Service Unavailable"),
    "not_jam_page": tb(*FRAMES, "itch_dl.utils.ItchDownloadError: Provided site did not contain the Game Jam ID. Provide "
                       "the path to the game jam entries JSON file instead, or create an itch-dl issue with the Game Jam URL."),
    "bad_response": tb(*FRAMES[:3], '  File "...\\json\\decoder.py", line 353, in raw_decode',
                       "    obj, end = self.scan_once(s, idx)",
                       "json.decoder.JSONDecodeError: Expecting ',' delimiter: line 1 column 51 (char 50)"),
    "rate_limited": tb(*FRAMES[:3], "  File \"...\\requests\\adapters.py\", line 691, in send",
                       "    raise RetryError(e, request=request)",
                       "requests.exceptions.RetryError: HTTPSConnectionPool(host='itch.io', port=443): Max retries exceeded "
                       "with url: /jam/gmtk-2024 (Caused by ResponseError('too many 429 error responses'))"),
    "network_timeout": tb(*FRAMES[:3], "requests.exceptions.ReadTimeout: HTTPSConnectionPool(host='itch.io', port=443): Read timed out. (read timeout=15)"),
    "network": tb(*FRAMES[:3], "requests.exceptions.ConnectionError: HTTPSConnectionPool(host='itch.io', port=443): Max retries "
                  "exceeded with url: /jam/x (Caused by NameResolutionError(\"Failed to resolve 'itch.io'\"))"),
    "no_entries": ["INFO:root:Found 0 URL(s) total.\n", "INFO:root:Will process 0 URL(s) after filtering and deduplication.\n",
                   "No URLs to download.\n"],
    "bad_key": ['Provided API key appears to be invalid: {"errors":["invalid key"]}\n',
                "See https://github.com/DragoonAethis/itch-dl/wiki/API-Keys for more info.\n"],
}
for code, chunks in OUT.items():
    p = ItchProgressParser()
    evs = []
    for c in chunks:
        evs.extend(p.feed(c))
    evs.extend(p.finish())
    lines = [e["line"] for k, e in evs if k == "log"]
    errs = [e["line"] for k, e in evs if k == "log" and e["level"] == "error"]
    leaked = [l for l in lines if l.startswith(("Traceback", "File ", "^", "raise ")) or "Error:" in l]
    chk(f"itch-dl failure '{code}' → one clear error line, no traceback in console",
        p.error and p.error["code"] == code and len(errs) == 1 and not leaked,
        f"error={p.error} errs={errs} leaked={leaked[:2]}")
    chk(f"  traceback kept for app.log ({code})", (not chunks[0].startswith("Traceback")) or len(p.traceback) >= 3)

# chained exceptions: last one wins, still one line
p = ItchProgressParser()
evs = p.feed("".join(OUT["network"]) + "\nDuring handling of the above exception, another exception occurred:\n\n"
             + "".join(OUT["jam_not_found"])) + p.finish()
chk("chained traceback → single error, last exception classified",
    p.error["code"] == "jam_not_found" and sum(1 for k, e in evs if k == "log" and e["level"] == "error") == 1, str(p.error))

# Cloudflare uyarısı + 403 → cloudflare açıklaması
p = ItchProgressParser()
evs = p.feed("WARNING:root:WARNING: Request failed - you are likely getting hit with a Cloudflare challenge.\n"
             + "".join(tb(*FRAMES, "itch_dl.utils.ItchDownloadError: Could not download the game jam site: 403 Forbidden"))) + p.finish()
chk("Cloudflare warning + 403 → cloudflare message", p.error and p.error["code"] == "cloudflare", str(p.error))

# normal çıktı traceback modundan çıkarır; ilerleme bozulmaz
p = ItchProgressParser()
evs = p.feed("INFO:root:Will process 2 URL(s) after filtering and deduplication.\n"
             "INFO:root:Downloading https://a.itch.io/one\n")
chk("normal run unaffected (no error, progress index 1)", p.error is None and p.index == 1 and p.total == 2)
chk("unknown failure text keeps raw reason", classify_itch_failure("SomethingNew: boom")[0] == "itch_dl_failed"
    and "boom" in classify_itch_failure("SomethingNew: boom")[1])


# ------------------------------------------------------------ 3) startDownload uçtan uca (sahte süreç)
class FakeProc:
    """subprocess.Popen yerine: verilen satırları yazar; 'stall' saniye susabilir."""
    instances = []

    def __init__(self, lines, rc=0, stall=0.0):
        self._lines, self._rc, self._stall = lines, rc, stall
        self.returncode = None
        self.killed = threading.Event()
        FakeProc.instances.append(self)

    @property
    def stdout(self):
        def gen():
            if self._stall:
                self.killed.wait(self._stall)
            if self.killed.is_set():
                return
            for l in self._lines:
                yield l
        return gen()

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.returncode is None:
            self.returncode = -1 if self.killed.is_set() else self._rc
        return self.returncode

    def terminate(self):
        self.killed.set()
        self.returncode = -1


games_dir = os.path.join(TMP, "games")
assert games_dir.startswith(tempfile.gettempdir())


def make_api():
    api = JamDeckAPI()
    api._load_config = lambda: {"paths": {"gamesDir": games_dir}}
    api.organizeFiles = lambda: api._events.append(("organize", None))
    api._events = []
    api._emit = lambda ev, p: api._events.append((ev, p))
    return api


def wait_done(api, t=5.0):
    end = time.time() + t
    while time.time() < end:
        for ev, p in api._events:
            if ev == "download:done":
                return p
        time.sleep(0.02)
    return None


spawned = []
real_popen = A.subprocess.Popen


def use_fake(lines, rc=0, stall=0.0):
    def fake(cmd, **kw):
        assert kw.get("cwd") == games_dir, kw.get("cwd")
        spawned.append(cmd)
        return FakeProc(lines, rc, stall)
    A.subprocess.Popen = fake


try:
    # (a) iş olmayan adres: itch-dl HİÇ başlatılmaz
    for bad, code in [("https://itch.io/games/tag-horror", "not_jam"), ("", "empty_url"), ("https://somedev.itch.io", "not_jam")]:
        spawned.clear()
        use_fake([])
        api = make_api()
        api.startDownload(bad, "KEY-NOT-REAL")
        d = wait_done(api)
        chk(f"startDownload rejects {bad!r} without spawning itch-dl", d and d.get("error") == code and not spawned
            and any(e.get("level") == "error" for k, e in api._events if k == "log"), str(d))

    # (b) anahtar yok → açık mesaj, süreç yok
    spawned.clear()
    api = make_api()
    api.startDownload(J, "   ")
    d = wait_done(api)
    chk("missing API key → clear error, no spawn", d and d.get("error") == "no_key" and not spawned, str(d))

    # (c) temizlenmiş adres itch-dl'a gider (sorgu/çapa/alt yol yok)
    spawned.clear()
    use_fake(["INFO:root:Will process 1 URL(s) after filtering and deduplication.\n",
              "INFO:root:Downloading https://a.itch.io/one\n"], rc=0)
    api = make_api()
    api.startDownload("itch.io/jam/brackeys-12/entries?sort=rating#top", "KEY-NOT-REAL")
    d = wait_done(api)
    chk("cleaned jam URL passed to itch-dl", spawned and "https://itch.io/jam/brackeys-12" in spawned[0]
        and not any("?" in str(a) for a in spawned[0]), str(spawned[:1]))
    chk("successful run still chains organize", d and d.get("ok") is True and ("organize", None) in api._events, str(d))

    # (d) itch-dl 404 ile düşer → download:done hata kodu + mesaj, traceback konsolda yok
    use_fake(OUT["jam_not_found"], rc=1)
    api = make_api()
    api.startDownload("https://itch.io/jam/this-jam-does-not-exist", "KEY-NOT-REAL")
    d = wait_done(api)
    con = [e["line"] for k, e in api._events if k == "log"]
    chk("404 jam → download:done carries jam_not_found + message", d and d.get("error") == "jam_not_found"
        and "404" in d.get("message", ""), str(d))
    chk("404 jam → console has no traceback frames / no 'exited with code'",
        not any(l.startswith(("Traceback", "File ")) or "exited with code" in l for l in con), str(con))
    log_file = A.DATA_DIR / "app.log"
    chk("traceback written to app.log (in temp data dir)", log_file.exists() and "ItchDownloadError" in log_file.read_text("utf-8"))

    # (e) boş jam
    use_fake(OUT["no_entries"], rc=1)
    api = make_api()
    api.startDownload("https://itch.io/jam/godot-wild-jam-100", "KEY-NOT-REAL")
    d = wait_done(api)
    chk("zero-entry jam → no_entries", d and d.get("error") == "no_entries", str(d))

    # (f) takılan bağlantı: uyarı gelir, iptal süreci kapatır ve 'cancelled' bildirir
    JamDeckAPI._DL_STALL_WARN_SECS = 0.4
    use_fake(["INFO:root:Downloading https://a.itch.io/one\n"], rc=0, stall=30)
    api = make_api()
    api.startDownload(J, "KEY-NOT-REAL")
    time.sleep(1.0)
    warned = [e["line"] for k, e in api._events if k == "log" and e.get("level") == "warning"]
    chk("stalled listing → 'no answer from itch.io' warning (not a silent hang)",
        any("No answer from itch.io" in w for w in warned), str(warned))
    t0 = time.time()
    api.cancelDownload()
    d = wait_done(api, 3)
    chk("cancel during stalled listing → process terminated, cancelled event",
        d and d.get("cancelled") and FakeProc.instances[-1].killed.is_set() and time.time() - t0 < 2, str(d))

    # (g) iptal, süreç kaydedilmeden önce gelirse de süreç kapatılır
    gate = threading.Event()

    def slow_fake(cmd, **kw):
        gate.wait(2)
        return FakeProc(["x\n"], 0, stall=30)
    A.subprocess.Popen = slow_fake
    api = make_api()
    api.startDownload(J, "KEY-NOT-REAL")
    time.sleep(0.2)
    api.cancelDownload()          # _active_process henüz yok
    gate.set()
    d = wait_done(api, 3)
    chk("cancel before Popen returns → process still terminated", d and d.get("cancelled")
        and FakeProc.instances[-1].killed.is_set(), str(d))
finally:
    A.subprocess.Popen = real_popen


# ------------------------------------------------------------ 4) gerçek jam verisi kesiti → itch-dl listesi (ağ yok)
from itch_dl import handlers  # noqa: E402

with open(os.path.join(FIX, "itch_jam_entries_sample.json"), "rb") as f:
    sample = json.load(f)
urls = handlers.get_jobs_for_game_jam_json(sample)
titles = [g["game"]["title"] for g in sample["jam_games"]]
chk("fixture: every entry becomes a job, same-title games stay separate",
    len(urls) == len(sample["jam_games"]) == len(set(urls)) and titles.count("Calm Before The Storm") == 2)


class FakeResp:
    def __init__(self, code, text):
        self.status_code, self.text, self.ok, self.reason = code, text, code < 400, "x"

    def json(self):
        return json.loads(self.text)


class FakeClient:
    def __init__(self):
        self.calls = []

    def get(self, url, **kw):
        self.calls.append(url)
        if url.endswith("/entries.json"):
            return FakeResp(200, json.dumps(sample))
        # gerçek GMTK 2024 sayfasındaki I.ViewJam satırı
        return FakeResp(200, "<html>\n<script>I.ViewJam('#view_jam_5321103', {\"voting_end_date\":\"2024-08-26 17:00:00\","
                             "\"id\":379683,\"end_date\":\"2024-08-20 18:00:00\",\"start_date\":\"2024-08-16 17:00:00\"})</script>\n")


fc = FakeClient()
jobs = handlers.get_jobs_for_game_jam_json(handlers.get_game_jam_json(check_itch_url(
    "https://itch.io/jam/gmtk-2024/entries?x=1")["url"], fc))
chk("jam page id → entries.json (mock): 2 requests, ids parsed", fc.calls == ["https://itch.io/jam/gmtk-2024",
    "https://itch.io/jam/379683/entries.json"] and len(jobs) == len(urls), str(fc.calls))


# ------------------------------------------------------------ 5) metadata → oyun listesi (takım adı, görünmez karakter)
gd = os.path.join(TMP, "scan")
META = {
    "eli1331y/double-bowl-seven": {"title": "\u200bDouble Bowl Seven: Built to bowl", "author": "Multiple authors",
                                   "extra": {"authors": {"Eli Arnold": "https://eli1331y.itch.io", "Hase-Hare": "https://hase-hare.itch.io"}}},
    "mehmetsirinyilmaz/amansizpatron": {"title": "Amansız Patron : Robot Fabrikası", "author": "Multiple authors",
                                        "extra": {"authors": {"Mehmet": "u", 'Resul "Difper" Akın': "u", "SadeAli": "u"}}},
    "derewah/twister": {"title": "Twister🌪️", "author": "DereWah", "extra": {}},
    "dkar/test": {"title": "超级国王权力之战", "author": "Voice"},
    "blank/blank-title": {"title": " \u200b ", "author": ""},
}
for rel, m in META.items():
    d = os.path.join(gd, *rel.split("/"))
    os.makedirs(os.path.join(d, "files"))
    with open(os.path.join(d, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False)
    with open(os.path.join(d, "Game.exe"), "wb") as f:
        f.write(b"MZ")
api = JamDeckAPI()
api._load_config = lambda: {"paths": {"gamesDir": gd}}
by = {g["id"]: g for g in api.scanGames()}
chk("team game: 'Multiple authors' → real names", by["eli1331y"]["team"] == "Eli Arnold, Hase-Hare", by["eli1331y"]["team"])
chk("team game (unicode names)", by["mehmetsirinyilmaz"]["team"] == 'Mehmet, Resul "Difper" Akın, SadeAli', by["mehmetsirinyilmaz"]["team"])
chk("zero-width space stripped from title", by["eli1331y"]["game"] == "Double Bowl Seven: Built to bowl", repr(by["eli1331y"]["game"]))
chk("emoji title kept intact (incl. variation selector)", by["derewah"]["game"] == "Twister🌪️")
chk("CJK title kept", by["dkar"]["game"] == "超级国王权力之战" and by["dkar"]["team"] == "Voice")
chk("invisible-only title falls back to folder/exe name", by["blank"]["game"].strip() not in ("", "\u200b"), repr(by["blank"]["game"]))

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
