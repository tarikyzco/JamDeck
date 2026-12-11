# -*- coding: utf-8 -*-
"""Karar 4: tüm (açık) oy gruplarının ağırlığı 0 → oylama başlatılamaz. Masaüstü startVoting açık
hata döner (sunucu açılmaz), oylamayı yeniden açma (masaüstü + telefondan yönetim "vote.open") da
açık bir retle döner — sessiz geçiş yok. Bir grubun ağırlığı > 0 ise her şey eskisi gibi.
Çalıştır: python tests/zero_weights_test.py
"""
import copy
import os
import socket
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="jd_zw_")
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


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


api = A.JamDeckAPI()
cfg = api._load_config()
cfg["paths"] = {"gamesDir": os.path.join(TMP, "games")}
cfg["voting"]["port"] = free_port()
for g in cfg["voting"]["groups"].values():
    g["weight"] = 0
api.saveConfig(cfg)

chk("yardımcı: tüm ağırlıklar 0 algılanır", A.voting_weights_all_zero(cfg["voting"]) is True)
r = api.startVoting()
chk("startVoting: ağırlıklar 0 → ok=False, error=zero_weights", r.get("ok") is False and r.get("error") == "zero_weights", r)
chk("startVoting: sunucu açılmadı", api._voting is None or not api._voting.is_running)
chk("startVoting: açık açıklama metni (detail) var", isinstance(r.get("detail"), str) and len(r["detail"]) > 10, r)

# kapalı grup hesaba girmez: kapalı grubun ağırlığı > 0 olsa da açıkların hepsi 0 ise yine engel
cfg2 = copy.deepcopy(cfg)
cfg2["voting"]["groups"]["team"].update({"enabled": False, "weight": 50})
chk("kapalı grubun ağırlığı sayılmaz", A.voting_weights_all_zero(cfg2["voting"]) is True)
cfg3 = copy.deepcopy(cfg)
cfg3["voting"]["groups"]["audience"]["weight"] = 0.5
chk("küçük ama pozitif ağırlık engellemez", A.voting_weights_all_zero(cfg3["voting"]) is False)
chk("eski/bozuk ağırlık değeri çökertmez", A.voting_weights_all_zero({"groups": {"a": {"enabled": True, "weight": "x"}}}) is True)

# yeniden aç (masaüstü)
api._set_voting_closed(True)
r = api.reopenVoting()
chk("reopenVoting: ağırlıklar 0 → zero_weights reddi", r.get("ok") is False and r.get("error") == "zero_weights", r)
chk("reopenVoting reddinde oylama kapalı kalır", api._vs_mod().load_voting_closed() is True)

# bir grup > 0 → başlar
cfg["voting"]["groups"]["jury"]["weight"] = 60
api.saveConfig(cfg)
r = api.startVoting()
chk("bir grup > 0 → başlar", r.get("ok") is True, r)

# telefondan yönetim: sunucu açıkken ağırlıklar 0'a çekildi → vote.open açık retle döner
cfg["voting"]["groups"]["jury"]["weight"] = 0
api.setVotingConfig(cfg["voting"])
api._set_voting_closed(True)
p = api._admin()
p.enable()
res = api._admin_exec("vote.open", {}, None, "127.0.0.1")
chk("telefon vote.open: ok=False, error=zero_weights", res.get("ok") is False and res.get("error") == "zero_weights", res)
chk("telefon reddi okunur metin anahtarına sahip (7 dil)", all(
    "err_zero_weights" in (A.i18n_section("admin", L) or {}) for L in ("tr", "en", "fr", "de", "es", "pt", "ja")))
api.stopVoting()

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
