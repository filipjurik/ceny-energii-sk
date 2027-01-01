import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("vypocet", "custom_components/ceny_energii_sk/vypocet.py")
vypocet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vypocet)


def test_vsetky_moznosti():
    elektrina = json.loads(Path("data/elektrina.json").read_text(encoding="utf-8"))
    for dodavatel, d in elektrina["dodavatelia"].items():
        for uzemie, sadzby in d["uzemia"].items():
            for sadzba in sadzby:
                v = vypocet.hodnoty(elektrina, {"energia": "elektrina", "dodavatel": dodavatel, "uzemie": uzemie,
                                               "sadzba": sadzba, "energopomoc": False, "istic": 25, "fazy": 3})
                assert v["cena_vt"] > 0 and v["mesacne"] > 0
                assert ("cena_nt" in v) == (sadzba not in ("DD1", "DD2"))


def test_istic():
    data = {"dodavatelia": {"X": {"uzemia": {"ZSD": {"DD3": {
        "vt_s_pomocou": 0.15, "nt_s_pomocou": 0.12, "mesacne": 1.79, "mesacne_za_1A_istica_1f": 0.1555}}}}}}
    volba = {"energia": "elektrina", "dodavatel": "X", "uzemie": "ZSD", "sadzba": "DD3",
             "energopomoc": True, "istic": 25, "fazy": 3}
    assert vypocet.hodnoty(data, volba)["mesacne"] == round(1.79 + 0.1555 * 75, 2)
