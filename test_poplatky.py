from poplatky import citaj_plyn, citaj_uzemie

VSD = """Mesačná platba [€/OM/mes.] 1,3412 4,9739 0,3048 x A *
Distribúcia VT [€/MWh] 50,7250 23,3560 8,9250
Distribúcia NT [€/MWh] – – 8,9250
Straty [€/MWh] 5,2510 5,2510 5,2510"""


def test_uzemie():
    v = citaj_uzemie(VSD)
    assert v["sadzby"]["D2"] == {"za_kwh": 0.023356, "mesacne": 4.9739}
    assert v["sadzby"]["D3"] == {"za_kwh": 0.008925, "za_kwh_nt": 0.008925, "za_ampér_3f": 0.3048}


def test_plyn():
    r = lambda h: "bez DPH " + " ".join([h] * 8)
    text = "\n".join([r("2,1800"), "s DPH " + " ".join(["2,6814"] * 8), r("29,1000"), r("2,4800"), r("2,3000"),
                      r("1,5000"), r("50,0000"), "Koncová cena"])
    v = citaj_plyn(text)
    assert (v["dph"], v["distribucia_za_kwh"][0], v["skladovanie"]) == (0.23, 0.0291, 0.0023)
