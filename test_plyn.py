import json
from pathlib import Path

from plyn import citaj_magna, citaj_zdruzeny, z_dodavky


def poplatky():
    return json.loads(Path("data/distribucia.json").read_text(encoding="utf-8"))["2027"]["plyn"]


def test_zdruzeny():
    bez = "\n".join(f"D{i} 7,22 8,88 0,05605 0,06894" for i in range(1, 9))
    s = "\n".join(f"D{i} 7,22 8,88 0,04495 0,05529" for i in range(1, 9))
    assert citaj_zdruzeny(bez + "\n" + s)["D2"] == {"s_pomocou": 0.05529, "bez_pomoci": 0.06894, "mesacne": 8.88}


def test_dodavka_plus_poplatky():
    # cena dodávky ZSE/ELGAS 41 €/MWh musí v D2 dať koncovú cenu z cenníka ELGAS
    v = z_dodavky([0.0285] * 8, [0.041] * 8, poplatky())["D2"]
    assert (v["bez_pomoci"], v["mesacne"]) == (0.07066, 8.88)


def test_magna():
    s, bez = citaj_magna("odberateľ plynu v domácnosti nie D1-D8 39,64 28,52 1,50")
    assert (s[0], bez[0]) == (0.02852, 0.03964)
