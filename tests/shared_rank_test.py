# -*- coding: utf-8 -*-
"""Karar 9 (arka uç): eşit puanlı oyunlar aynı sırayı paylaşır — standart yarışma sıralaması
(1, 2, 2, 4). "Eşit" = gösterilen yuvarlanmış değer (Excel'deki /100 puan, 5 basamak): ekranda aynı
görünen iki oyun asla farklı sıra almaz. get_results her oyuna "rank" verir; Excel Özet "#" sütunu ve
birincilik vurgusu, Özel Ödüller sütunları aynı kuralla.
Çalıştır: python tests/shared_rank_test.py
"""
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="jd_rank_")
os.environ["LOCALAPPDATA"] = TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backend.voting_server as VS  # noqa: E402
from backend.voting_server import VotingServer, competition_ranks  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

assert os.path.abspath(VS.DATA_DIR).startswith(os.path.abspath(TMP))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

P = F = 0


def chk(name, ok, extra=""):
    global P, F
    P, F = (P + 1, F) if ok else (P, F + 1)
    print(("PASS  " if ok else "FAIL  ") + name + ((" — " + str(extra)[:300]) if (extra != "" and not ok) else ""))


# saf yardımcı
chk("1,2,2,4", competition_ranks([9, 8, 8, 7]) == [1, 2, 2, 4], competition_ranks([9, 8, 8, 7]))
chk("1,1,3", competition_ranks([5, 5, 4]) == [1, 1, 3])
chk("hepsi eşit", competition_ranks([3, 3, 3]) == [1, 1, 1])
chk("boş", competition_ranks([]) == [])
chk("5,5 sonda: 1,2,3,4,5,5", competition_ranks([9, 8, 7, 6, 5, 5]) == [1, 2, 3, 4, 5, 5])

srv = VotingServer()
srv.config = {
    "scale": 10,
    "categories": [{"id": "overall", "label": "Genel", "weight": 100, "enabled": True}],
    "groups": {"jury": {"enabled": True, "weight": 100, "label": "Jüri"}},
}


def vote(gid, name, voter, sc):
    return {"group": "jury", "game_id": gid, "game_name": name, "voter": voter, "scores": {"overall": sc}, "ts": 1}


# A=9, B=8, C=8 (eşit), D: 7.9999999 → gösterilen değer (79.99999…→80.00000) C ile AYNI → aynı sıra
# E=7, F=5, G=5
srv.votes = [vote("A", "Alpha", "v1", 9), vote("B", "Beta", "v1", 8), vote("C", "Gamma", "v1", 8),
             vote("D", "Delta", "v1", 7.9999999), vote("E", "Eps", "v1", 7),
             vote("F", "Phi", "v1", 5), vote("G", "Gee", "v1", 5)]
res = srv.get_results()
rk = {g["id"]: g.get("rank") for g in res["games"]}
chk("get_results: her oyunda rank", all(isinstance(v, int) for v in rk.values()), rk)
chk("A=1, B=C=2", rk["A"] == 1 and rk["B"] == 2 and rk["C"] == 2, rk)
chk("ekranda aynı görünen D de 2 (yuvarlanmış değer eşit)", rk["D"] == 2, rk)
chk("sonraki sıra atlanır: E=5", rk["E"] == 5, rk)
chk("F=G=6", rk["F"] == 6 and rk["G"] == 6, rk)
chk("sıra puana göre azalan, rank azalmaz", [g["rank"] for g in res["games"]] == sorted(g["rank"] for g in res["games"]))

# Excel
out = os.path.join(TMP, "r.xlsx")
r = srv.export_xlsx(out, game_meta={}, jam_meta={"name": "T"})
chk("xlsx ok", r.get("ok") is True, r)
wb = load_workbook(out)
ws = wb["Özet"]
rows = [[c.value for c in row] for row in ws.iter_rows(min_row=2, max_row=ws.max_row)]
by_name = {row[1]: row for row in rows if row[1]}
chk("Özet #: Beta=Gamma=Delta=2, Eps=5", by_name["Beta"][0] == 2 and by_name["Gamma"][0] == 2
    and by_name["Delta"][0] == 2 and by_name["Eps"][0] == 5, [(r[0], r[1]) for r in rows])
chk("Özet #: Phi=Gee=6", by_name["Phi"][0] == 6 and by_name["Gee"][0] == 6)
lead = [row[1] for i, row in enumerate(rows, 2) if ws.cell(row=i, column=1).fill.fgColor.rgb in ("00DCFCE7", "FFDCFCE7")]
chk("yalnız 1. sıra vurgulu", lead == ["Alpha"], lead)

# birinciler eşitse ikisi de vurgulu ve ikisi de 1
srv.votes = [vote("A", "Alpha", "v1", 9), vote("B", "Beta", "v1", 9), vote("C", "Gamma", "v1", 8)]
srv.export_xlsx(out, game_meta={}, jam_meta={"name": "T"})
ws = load_workbook(out)["Özet"]
rows = [[c.value for c in row] for row in ws.iter_rows(min_row=2, max_row=ws.max_row)]
lead = [rows[i - 2][1] for i in range(2, ws.max_row + 1) if ws.cell(row=i, column=1).fill.fgColor.rgb in ("00DCFCE7", "FFDCFCE7")]
chk("eşit birinciler: ikisi de #1", sorted(r[0] for r in rows) == [1, 1, 3], [(r[0], r[1]) for r in rows])
chk("eşit birinciler: ikisi de vurgulu", sorted(lead) == ["Alpha", "Beta"], lead)

# Özel Ödüller: kategori ödülünde eşitler aynı sütunda (aynı yer), atlanan yer "—"
ws = load_workbook(out)["Özel Ödüller"]
row = [c.value for c in ws[2]]
chk("Özel Ödüller: 1. sırada iki oyun birlikte", "Alpha" in str(row[1]) and "Beta" in str(row[1]), row)
chk("Özel Ödüller: 2. sıra boş (—), 3. sıra Gamma", row[3] == "—" and row[5] == "Gamma", row)

print(f"\n{P}/{P + F} passed")
sys.exit(1 if F else 0)
