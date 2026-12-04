"""Funnel güvenliği: JamDeck makinedeki BAŞKA serve/funnel yönlendirmelerini bozmaz.
Gerçek tailscale çağrılmaz — _run_ts sahtelenir, çalıştırılan komutlar kaydedilir.
Çalıştır: python tests/tunnel_safety_test.py"""
import json
import sys
import types

sys.path.insert(0, "backend")
import tunnel  # noqa: E402

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + (f" — {extra}" if extra else ""))


calls = []
STATUS = {}


def fake_run(args, timeout=20):
    calls.append(args)
    if args[:2] == ["serve", "status"]:
        return types.SimpleNamespace(stdout=json.dumps(STATUS), stderr="", returncode=0)
    return types.SimpleNamespace(stdout="", stderr="", returncode=0)


tunnel._run_ts = fake_run


def web(proxy443, others=True):
    w = {}
    if proxy443:
        w["host.ts.net:443"] = {"Handlers": {"/": {"Proxy": proxy443}}}
    if others:
        w["host.ts.net:10000"] = {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8190"}}}
        w["host.ts.net:8443"] = {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8000"}}}
    return {"Web": w}


def ran(sub):
    return [c for c in calls if c[:len(sub)] == sub]


# 1) 443 bizim porta (8770) gidiyor → yalnız 443 kapatılır, reset ASLA
STATUS = web("http://127.0.0.1:8770"); calls.clear()
tunnel.funnel_stop(8770)
chk("kendi yönlendirmemiz: --https=443 off çalışır", ran(["funnel", "--https=443", "off"]) != [], str(calls))
chk("kendi yönlendirmemiz: reset ÇALIŞMAZ", ran(["funnel", "reset"]) == [])

# 2) 443 başka servise gidiyor → hiçbir şey kapatılmaz
STATUS = web("http://127.0.0.1:3000"); calls.clear()
r = tunnel.funnel_stop(8770)
chk("başkasının 443'ü: dokunulmaz", ran(["funnel", "--https=443", "off"]) == [] and r.get("skipped") == "not_ours", str(r))

# 3) 443 yok → hiçbir şey yapılmaz
STATUS = web(None); calls.clear()
r = tunnel.funnel_stop(8770)
chk("443 boş: komut çalışmaz", ran(["funnel"]) == [], str(r))

# 4) port 87700 gibi benzer sayılar karışmaz (8770 != 87700)
chk("port eşleşmesi tam", not tunnel._proxies_to_port("http://127.0.0.1:87700", 8770)
    and tunnel._proxies_to_port("http://127.0.0.1:8770", 8770)
    and tunnel._proxies_to_port("http://localhost:8770/", 8770))

# 5) başlatırken 443 başka serviste → ezilmez, funnel_port_busy
STATUS = web("http://127.0.0.1:3000"); calls.clear()
tunnel.tailscale_state = lambda: {"installed": True, "loggedIn": True,
                                  "url": "https://host.ts.net", "nodeId": "n1"}
try:
    tunnel.funnel_start(8770)
    chk("başlatma: dolu 443 → hata", False, "hata yükselmedi")
except RuntimeError as e:
    chk("başlatma: dolu 443 → funnel_port_busy", str(e).startswith("funnel_port_busy"), str(e))
chk("başlatma: dolu 443'te funnel komutu çalışmadı",
    not any(c and c[0] == "funnel" for c in calls) and not ran(["cert"]), str(calls))

# 6) 443 bizim porta (önceki oturumdan kalma) → çakışma sayılmaz
STATUS = web("http://127.0.0.1:8770")
chk("kendi eski yönlendirmemiz çakışma değil", tunnel.funnel_port_conflict(8770) is None)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
