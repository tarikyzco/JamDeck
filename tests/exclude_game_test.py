# -*- coding: utf-8 -*-
"""Liste dışı bırakma (arka uç): oyun taramada işaretli döner ama _games'e girmez (sıra numarası,
başlatma, oylama onu görmez); sonuç hesabına girmez; oylar silinmez; geri alınınca oylarıyla döner.
Çalıştır: python tests/exclude_game_test.py   (yalnız geçici klasör; ağ yok)
"""
import json
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="jd_excl_")
os.environ["LOCALAPPDATA"] = TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backend.api as API  # noqa: E402
from backend.voting_server import VotingServer  # noqa: E402

assert os.path.abspath(str(API.DATA_DIR)).startswith(os.path.abspath(TMP))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:400]) if (extra != "" and not ok) else ""))


G = os.path.join(TMP, "games")
for team, game in (("a", "bir"), ("b", "iki"), ("c", "uc")):
    d = os.path.join(G, team, game)
    os.makedirs(os.path.join(d, "files"))
    open(os.path.join(d, "files", "Oyun.exe"), "wb").write(b"MZ")
    json.dump({"title": game.title(), "url": f"https://{team}.itch.io/{game}", "errors": []},
              open(os.path.join(d, "metadata.json"), "w", encoding="utf-8"))

api = API.JamDeckAPI()
cfg = api._load_config()
cfg.setdefault("paths", {})["gamesDir"] = G
api.saveConfig(cfg)
games = api.scanGames()
ids = [g["id"] for g in games]
chk("üç oyun tarandı, hiçbiri liste dışı değil", len(games) == 3 and not any(g["excluded"] for g in games), games)
mid = ids[1]

r = api.setGameExcluded(mid, True)
chk("liste dışı bırak: ok", r.get("ok") and r.get("excluded") is True, r)
chk("_games'ten hemen düştü", mid not in api._games and len(api._games) == 2)
chk("sıra numaraları onu saymaz", api._effective_order() == [ids[0], ids[2]], api._effective_order())
games = api.scanGames()
chk("yeniden taramada işaretli döner, _games'e girmez",
    [g["excluded"] for g in games] == [False, True, False] and mid not in api._games, games)
chk("kalıcı: game_overrides.json", json.load(open(api.OVERRIDES_FILE, encoding="utf-8")).get(mid, {}).get("excluded") is True)
chk("_excluded_ids", api._excluded_ids() == {mid})
chk("dosyalara dokunulmadı", os.path.isfile(os.path.join(G, "b", "iki", "files", "Oyun.exe")))

# sonuçlar: liste dışı oyun sıralamaya girmez, oyu silinmez
srv = VotingServer()
srv.config = {"scale": 10, "categories": [{"id": "overall", "label": "Genel", "weight": 100, "enabled": True}],
              "groups": {"jury": {"enabled": True, "weight": 100, "label": "Jüri"}}}
v = lambda gid, sc: {"group": "jury", "game_id": gid, "game_name": gid, "voter": "j1", "scores": {"overall": sc}, "ts": 1}
srv.votes = [v(ids[0], 6), v(mid, 10), v(ids[2], 8)]
srv.launched_games = {i: i for i in ids}
srv.launched_order = list(ids)
chk("önce: üç oyun sonuçta", len(srv.get_results()["games"]) == 3)
srv.set_excluded(api._excluded_ids())
res = srv.get_results()["games"]
chk("liste dışı oyun sonuçta yok; kalanlar 1,2", sorted((g["id"], g["rank"]) for g in res) == sorted([(ids[2], 1), (ids[0], 2)]), res)
chk("telefon oy listesinden düştü", mid not in srv.launched_games and mid not in srv.launched_order)
chk("oyu silinmedi", len(srv.votes) == 3)
srv.add_presented([{"id": mid, "name": "x"}])
chk("liste dışıyken sunulmuşlara eklenemez", mid not in srv.launched_games)

r = api.setGameExcluded(mid, False)
chk("geri al: güncel liste döner, oyun yerinde", r.get("ok") and [g["id"] for g in r.get("games", [])] == ids
    and not any(g["excluded"] for g in r["games"]) and mid in api._games, r)
chk("geri al: override temizlendi", mid not in json.load(open(api.OVERRIDES_FILE, encoding="utf-8")))
srv.set_excluded(api._excluded_ids())
res = srv.get_results()["games"]
chk("geri alınca oylarıyla sıralamaya döner (1.)", len(res) == 3 and [g["id"] for g in res if g["rank"] == 1] == [mid], res)
chk("geçersiz kimlik reddedilir", api.setGameExcluded("", True).get("ok") is False)
# başka ayarı olan oyunda diğer ayar korunur
api.setGameOption(ids[0], "noForceFullscreen", True)
api.setGameExcluded(ids[0], True); api.setGameExcluded(ids[0], False)
chk("diğer oyun ayarı korunur", api.getGameOptions(ids[0]).get("noForceFullscreen") is True)

print(f"\n{P} passed, {F} failed")
sys.exit(1 if F else 0)
