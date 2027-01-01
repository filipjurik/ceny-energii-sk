import datetime as dt
import json
from pathlib import Path

from scraper import citaj_dodavku, citaj_elgas, datum_ucinnosti, koncove_ceny, najdi_podla_nazvu

# riadky DD2 sú z cenníkov 2027, ostatné sadzby v teste ich napodobňujú
def text_zse():
    out = []
    for vt, vts in (("0,1236", "0,1471"), ("0,0949", "0,1129")):
        out += [f"X - DD{n} 1,50 1,79 {vt} {vts} - -" for n in (1, 2)]
        out += [f"X - DD{n} 1,50 1,79 {vt} {vts} 0,0884 0,1052" if vt == "0,1236"
                else f"X - DD{n} 1,50 1,79 {vt} {vts} 0,0598 0,0712" for n in (3, 4)]
        out += [f"X - DD5, DD6 1,50 1,79 {vt} {vts} " +
                ("0,0884 0,1052" if vt == "0,1236" else "0,0598 0,0712")]
    return "\n".join(out)


def text_spp():
    out = []
    for vt, nt in (("83,96", "57,36"), ("112,60", "86,00")):
        out += [f"DD{n} {vt} (99,91) -" for n in (1, 2)]
        out += [f"DD{n} {vt} (99,91) {nt} (68,26)" for n in (3, 4, 5, 6)]
    return "\n".join(out)


def test_koncove_ceny_dd2():
    poplatky = json.loads(Path("data/distribucia.json").read_text(encoding="utf-8"))["2027"]
    zse = koncove_ceny(citaj_dodavku(text_zse(), "kWh"), poplatky, "ZSD")["DD2"]
    spp = koncove_ceny(citaj_dodavku(text_spp(), "MWh"), poplatky, "ZSD")["DD2"]
    assert (zse["vt_bez_pomoci"], zse["vt_s_pomocou"], zse["mesacne"]) == (0.1983, 0.1641, 7.47)
    assert (spp["vt_bez_pomoci"], spp["vt_s_pomocou"]) == (0.1852, 0.1511)


def test_odkaz_podla_nazvu():
    odkaz = lambda c, t, n: f"h('a',{{'href':'/documents/{c}?t={t}','className':'cl'}},[' {n} '])"
    stranka = ",".join([
        odkaz("stary.pdf", 1, "Cenník za dodávku elektriny pre domácnosti"),
        odkaz("novy.pdf", 2, "Cenník za dodávku elektriny pre domácnosti"),
        odkaz("e.pdf", 3, "Cenník za dodávku elektriny pre domácnosti E"),
    ])
    url = najdi_podla_nazvu(stranka, "https://x.sk/a", "Cenník za dodávku elektriny pre domácnosti")
    assert url == "https://x.sk/documents/novy.pdf?t=2"
    assert datum_ucinnosti("Účinný od 1. 1. 2027", dt.date(2027, 1, 1)) == dt.date(2027, 1, 1)


def test_vsd():
    poplatky = json.loads(Path("data/distribucia.json").read_text(encoding="utf-8"))["2027"]
    v = koncove_ceny(citaj_dodavku(text_zse(), "kWh"), poplatky, "VSD")
    assert v["DD2"]["mesacne"] == round((1.50 + 4.9739) * 1.19, 2)
    # 3x25 A: 7,62 eura bez DPH za distribúciu
    assert abs(v["DD3"]["mesacne_za_1A_istica_3f"] / 1.19 * 25 - 7.62) < 0.01


def test_ssd():
    poplatky = json.loads(Path("data/distribucia.json").read_text(encoding="utf-8"))["2027"]
    v = koncove_ceny(citaj_dodavku(text_zse(), "kWh"), poplatky, "SSD")
    assert list(v) == ["DD1", "DD2", "DD3", "DD4", "DD5", "DD6"]
    assert v["DD5"]["vt_bez_pomoci"] < v["DD3"]["vt_bez_pomoci"]  # D5 má nižšiu distribúciu
    assert v["DD3"]["mesacne_za_1A_istica_1f"] == 0.1522


def test_elgas_tri_sadzby():
    text = lambda vt, nt: f"Dodávka VT [€/MWh] {vt} {vt} {vt}\nDodávka NT [€/MWh] – – {nt}"
    v = citaj_elgas(text("124,6544", "85,1520"), text("94,9000", "59,8000"))
    assert list(v) == ["DD1", "DD2", "DD3"] and len(v["DD3"]["bez_pomoci"]) == 2
