"""JamDeck — CANLI oylama yük testi (Tailscale Funnel üzerinden gerçek kapasite).

Gerçek telefonların yaptığının aynısını sanal "seyirciler" ile yapar:
  1) oy sayfasını bir kez açar (gzip),
  2) /api/current'ı sunucunun önerdiği aralıkla (X-Poll-Ms) ETag ile yoklar,
  3) (isteğe bağlı) o an sunulan oyuna BİR oy verir.
Kademeli artırır (ör. 100 → 250 → 500 → 1000 kişi) ve her kademe için başarı,
hata (502/zaman aşımı) ve gecikmeyi raporlar → funnel'ın gerçek sınırı görülür.

KULLANIM (yalnız Python, ek paket yok):
  python tools/funnel_load_test.py https://makine.tailnet.ts.net/v/TOKEN
  python tools/funnel_load_test.py <link> --steps 100,250,500,1000 --duration 60
  python tools/funnel_load_test.py <link> --no-vote          # oy göndermeden

ÖNEMLİ:
  * Testi Tailscale'e BAĞLI OLMAYAN bir bilgisayardan çalıştır (ya da Tailscale'i
    kapat). Aynı tailnet'teki makine .ts.net adresine funnel'ı atlayıp doğrudan
    gider → ölçüm funnel'ı test etmez.
  * Oy verilirse sonuçlara "loadtest_" ile başlayan sahte oylar düşer.
    Test bitince JamDeck'te "Oyları Sıfırla" yap. (--no-vote ile hiç oy gitmez.)
  * Oy testi için JamDeck'te bir oyun başlatılmış olmalı (oylanacak oyun).
  * Seyirci grubunda kapasite limiti varsa sanal kişiler koltukları doldurur.
"""
import argparse
import json
import random
import statistics
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.lat = []
        self.ok = 0
        self.err = {}
        self.votes_ok = 0
        self.votes_err = 0

    def add(self, ok, ms, key=None):
        with self.lock:
            if ok:
                self.ok += 1
                self.lat.append(ms)
            else:
                self.err[key] = self.err.get(key, 0) + 1


def fetch(url, method="GET", body=None, headers=None, timeout=20):
    """(status, headers, body_bytes, ms) — ağ hatasında status = hata adı."""
    t0 = time.perf_counter()
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            return r.status, r.headers, data, (time.perf_counter() - t0) * 1000
    except urllib.error.HTTPError as e:
        try:
            e.read()
        except Exception:
            pass
        return e.code, e.headers, b"", (time.perf_counter() - t0) * 1000
    except Exception as e:
        return type(e).__name__, {}, b"", (time.perf_counter() - t0) * 1000


def voter(idx, base, token, stats, stop_at, do_vote, start_event):
    vid = "loadtest_%d_%s" % (idx, "".join(random.choice("abcdefghjk") for _ in range(6)))
    start_event.wait()
    time.sleep(random.uniform(0, 5))   # gerçekçi dağılım: herkes aynı ms'de gelmez
    # 1) sayfa
    st, _, _, ms = fetch(f"{base}/v/{token}", headers={"Accept-Encoding": "gzip"})
    stats.add(st == 200, ms, st)
    etag, poll_ms, voted = None, 2500, not do_vote
    # oy anı: kademenin ilk ~%70'ine yayılır (kademe bitmeden herkes oy vermiş olur)
    vote_at = time.time() + random.uniform(3, max(4.0, (stop_at - time.time()) * 0.7))
    while time.time() < stop_at:
        hdr = {"If-None-Match": etag} if etag else {}
        q = urllib.parse.urlencode({"t": token, "voter": vid})
        st, h, body, ms = fetch(f"{base}/api/current?{q}", headers=hdr)
        stats.add(st in (200, 304), ms, st)
        game_id = None
        if st == 200:
            etag = h.get("ETag") or etag
            try:
                game_id = (json.loads(body) or {}).get("current")
            except Exception:
                pass
        if st in (200, 304):
            try:
                poll_ms = int(h.get("X-Poll-Ms") or poll_ms)
            except (TypeError, ValueError):
                pass
            if st == 200 and game_id:
                voter.current = game_id
        if not voted and time.time() >= vote_at and getattr(voter, "current", None):
            payload = json.dumps({"t": token, "game_id": voter.current, "voter": vid,
                                  "scores": {"overall": random.randint(1, 10)}}).encode()
            vst, _, _, vms = fetch(f"{base}/api/vote", "POST", payload,
                                   {"Content-Type": "application/json"})
            stats.add(vst == 200, vms, vst)
            with stats.lock:
                if vst == 200:
                    stats.votes_ok += 1
                else:
                    stats.votes_err += 1
            voted = vst == 200 or vst in (403, 409, 400)   # kalıcı retler tekrar denenmez
        time.sleep(poll_ms / 1000.0)


def pct(vals, q):
    if not vals:
        return 0
    s = sorted(vals)
    return s[min(len(s) - 1, int(q * len(s)))]


def run_step(base, token, n, duration, do_vote):
    stats = Stats()
    go = threading.Event()
    stop_at = time.time() + duration + 5
    ths = [threading.Thread(target=voter, args=(i, base, token, stats, stop_at, do_vote, go),
                            daemon=True) for i in range(n)]
    for t in ths:
        t.start()
    t0 = time.time()
    go.set()
    for t in ths:
        t.join(timeout=duration + 60)
    el = time.time() - t0
    total = stats.ok + sum(stats.err.values())
    fail = total - stats.ok
    rate = (fail / total * 100) if total else 0
    print(f"\n=== {n} kişi · {el:.0f} sn ===")
    print(f"  istek: {total}  (~{total / el:.1f}/sn)   başarılı: {stats.ok}   hatalı: {fail}  ({rate:.2f}%)")
    if stats.err:
        print(f"  hata türleri: {dict(sorted(stats.err.items(), key=lambda kv: -kv[1]))}")
    if stats.lat:
        print(f"  gecikme: p50={pct(stats.lat, .5):.0f} ms  p95={pct(stats.lat, .95):.0f} ms  "
              f"max={max(stats.lat):.0f} ms  ort={statistics.mean(stats.lat):.0f} ms")
    if do_vote:
        print(f"  oy: {stats.votes_ok} kabul, {stats.votes_err} başarısız deneme")
    verdict = "SAĞLAM" if rate < 0.5 else ("SINIRDA" if rate < 3 else "AŞILDI")
    print(f"  sonuç: {verdict}")
    return rate


def main():
    ap = argparse.ArgumentParser(description="JamDeck canlı oylama yük testi")
    ap.add_argument("link", help="oy bağlantısı: https://.../v/TOKEN")
    ap.add_argument("--steps", default="100,250,500,1000",
                    help="kademeler (kişi), virgülle. Varsayılan: 100,250,500,1000")
    ap.add_argument("--duration", type=int, default=45, help="her kademe süresi (sn)")
    ap.add_argument("--no-vote", action="store_true", help="oy gönderme, yalnız sayfa+poll")
    ap.add_argument("--stop-on-fail", type=float, default=5.0,
                    help="hata oranı bu yüzdeyi aşınca sonraki kademelere geçme")
    a = ap.parse_args()

    u = urllib.parse.urlparse(a.link)
    if "/v/" not in u.path:
        sys.exit("Bağlantı .../v/TOKEN biçiminde olmalı (JamDeck oylama ekranından kopyala).")
    base = f"{u.scheme}://{u.netloc}"
    token = u.path.split("/v/", 1)[1].strip("/")
    steps = [int(x) for x in a.steps.split(",") if x.strip()]

    st, _, body, ms = fetch(f"{base}/api/current?t={urllib.parse.quote(token)}")
    if st != 200:
        sys.exit(f"Sunucuya ulaşılamadı ya da token geçersiz (durum: {st}).")
    print(f"Hedef: {base}  (ilk yanıt {ms:.0f} ms)")
    if not a.no_vote and not (json.loads(body) or {}).get("current"):
        print("UYARI: şu an başlatılmış oyun yok → oy adımı atlanacak (yalnız poll ölçülür).")
    print("Not: oy gönderildiyse test sonunda JamDeck'te 'Oyları Sıfırla' yap.")
    for n in steps:
        if run_step(base, token, n, a.duration, not a.no_vote) > a.stop_on_fail:
            print(f"\nHata oranı %{a.stop_on_fail} üstünde → daha büyük kademeler atlandı.")
            break
        time.sleep(10)   # kademeler arası soğuma (aktif-kişi sayacı ve poll aralığı otursun)


if __name__ == "__main__":
    main()
