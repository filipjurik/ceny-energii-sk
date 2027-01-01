"""Distribúcia a regulované poplatky (bez DPH), čítané automaticky z cenníkov ELGAS.

Cenníky ELGAS uvádzajú každú zložku ceny zvlášť, takže netreba nič zadávať ručne.
"""
import re

from scraper import citaj_pdf, datum_ucinnosti, najdi_elgas, stranka


def cisla(text):
    return [float(c.replace(",", ".")) for c in re.findall(r"\d+,\d+", text)]


def riadok(text, nazov):
    """Prvý riadok s daným názvom (distribúcia je v cenníku pred dodávkou)."""
    zhoda = re.search(rf"^{nazov} \[[^\]]+\] (.+)$", text, re.M)
    if not zhoda:
        raise ValueError(f"v cenníku chýba riadok '{nazov}'")
    return zhoda[1]


def over(nazov, hodnota, od, do):
    if not od <= hodnota <= do:
        raise ValueError(f"podozrivá hodnota {nazov}: {hodnota}")
    return hodnota


def dph(s_dph, bez_dph):
    return over("DPH", round(s_dph / bez_dph - 1, 2), 0.05, 0.30)


def citaj_uzemie(text):
    """Cenník elektriny pre jedno územie: poplatky pre sadzby D1, D2, D3 (a D4 až D6)."""
    mesacne = re.findall(r"(\d+,\d+)( x Af?)?", riadok(text, "Mesačná platba"))
    vt = cisla(riadok(text, "Distribúcia VT"))
    nt = cisla(riadok(text, "Distribúcia NT"))
    if len(mesacne) != len(vt) or len(vt) not in (3, 6) or len(nt) != len(vt) - 2:
        raise ValueError(f"nečakaný počet distribučných sadzieb: {len(mesacne)}/{len(vt)}/{len(nt)}")
    sadzby = {}
    for i, ((hodnota, za_ampér), cena) in enumerate(zip(mesacne, vt)):
        hodnota = float(hodnota.replace(",", "."))
        zaznam = {"za_kwh": round(over("distribúcia VT", cena, 0.5, 150) / 1000, 7)}
        if i >= 2:
            zaznam["za_kwh_nt"] = round(over("distribúcia NT", nt[i - 2], 0.5, 150) / 1000, 7)
        if za_ampér:
            # "x Af" = za ampér každej fázy, "x A" = za ampér trojfázového ističa
            kluc = "za_ampér" if za_ampér.strip() == "x Af" else "za_ampér_3f"
            zaznam[kluc] = over("cena za ampér", hodnota, 0.02, 1)
        else:
            zaznam["mesacne"] = over("mesačná platba", hodnota, 0.2, 30)
        sadzby[f"D{i + 1}"] = zaznam
    uzemie = {"straty": round(over("straty", cisla(riadok(text, "Straty"))[0], 1, 40) / 1000, 7), "sadzby": sadzby}
    if len(sadzby) == 6:
        uzemie["priradenie"] = {"DD4": "D4", "DD5": "D5", "DD6": "D6"}
    return uzemie


def citaj_spolocne(text):
    def za_kwh(nazov):
        return round(over(nazov, cisla(riadok(text, nazov))[0], 0.5, 60) / 1000, 7)

    dodavka = text[text.index("Dodávka bez DPH"):]
    # mesačné platby pre DD1: bez DPH a s DPH, z nich vychádza sadzba dane
    bez, s = (cisla(r)[0] for r in re.findall(r"^Mesačná platba \[[^\]]+\] (.+)$",
                                                 text[text.index("Koncové ceny bez DPH"):], re.M)[:2])
    return {
        "dph": dph(s, bez),
        "mesacne_dodavka": over("platba za dodávku", cisla(riadok(dodavka, "Mesačná platba"))[0], 0.5, 10),
        "systemove_sluzby": za_kwh("Systémové služby"),
        "prevadzka_systemu": za_kwh("Prevádzkovanie systému"),
        "jadrovy_fond": za_kwh("Odvod do NJF"),
    }


def citaj_plyn(text):
    """Cenník plynu: riadky 'bez DPH' s ôsmimi hodnotami pred časťou 'Koncová cena'."""
    zlozky = text[:text.index("Koncová cena")]
    bez = [cisla(r) for r in re.findall(r"^bez DPH (.+)$", zlozky, re.M)]
    s = [cisla(r) for r in re.findall(r"^s DPH (.+)$", zlozky, re.M)]
    if len(bez) != 6 or not s or any(len(r) != 8 for r in bez):
        raise ValueError(f"nečakaná štruktúra cenníka plynu: {[len(r) for r in bez]}")
    distribucia_mes, distribucia, preprava, skladovanie, obchod_mes, _ = bez
    return {
        "dph": dph(s[0][0], distribucia_mes[0]),
        "mesacne_dodavka": over("platba za dodávku", obchod_mes[0], 0.5, 10),
        "preprava": [round(over("preprava", c, 0.5, 20) / 1000, 7) for c in preprava],
        "skladovanie": round(over("skladovanie", skladovanie[0], 0.5, 20) / 1000, 7),
        "distribucia_mesacne": [over("distribúcia mesačne", c, 0.5, 600) for c in distribucia_mes],
        "distribucia_za_kwh": [round(over("distribúcia plynu", c, 1, 80) / 1000, 7) for c in distribucia],
    }


def elektrina(dnes):
    html_stranky = stranka("https://www.elgas.sk/tarify-a-ceny/elektrina/")
    vysledok, uzemia = None, {}
    for uzemie in ("ZSD", "SSD", "VSD"):
        url = najdi_elgas(html_stranky,
                          rf"Regulovany_cennik_elektriny_pre_domacnosti_{uzemie}_bez_energopomoci_[^\"'/]+\.pdf")
        text = citaj_pdf(url)
        datum = datum_ucinnosti(text, dnes)
        spolocne = {"platne_od": datum.isoformat(), **citaj_spolocne(text)}
        if vysledok and spolocne != {k: v for k, v in vysledok.items() if k != "zdroj"}:
            raise ValueError(f"{uzemie}: spoločné poplatky sa líšia medzi cenníkmi")
        vysledok = vysledok or {**spolocne, "zdroj": url}
        uzemia[uzemie] = citaj_uzemie(text)
    return {**vysledok, "uzemia": uzemia}


def plyn(dnes):
    html_stranky = stranka("https://www.elgas.sk/tarify-a-ceny/plyn/")
    url = najdi_elgas(html_stranky, r"Cennik_dodavky_zemneho_plynu_pre_domacnosti_bez_energopomoci_[^\"'/]+\.pdf")
    text = citaj_pdf(url)
    return {"platne_od": datum_ucinnosti(text, dnes).isoformat(), "zdroj": url, **citaj_plyn(text)}


ZDROJE = {"elektrina": elektrina, "plyn": plyn}
