#!/usr/bin/env python3
"""Zistí koncové ceny elektriny a plynu pre domácnosti (s DPH), uloží ich do data/elektrina.json a data/plyn.json."""
import datetime as dt
import html
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import pdfplumber
import requests

DATA = Path(__file__).parent / "data"
SADZBY = ["DD1", "DD2", "DD3", "DD4", "DD5", "DD6"]
DISTRIBUCNA = {"DD1": "D1", "DD2": "D2", "DD3": "D3", "DD4": "D3", "DD5": "D3", "DD6": "D3"}

# stranka: kde hľadať odkaz; vzor: odkaz na cenník, skupiny dávajú dátum účinnosti
DODAVATELIA = {
    "ZSE": {
        "stranka": "https://www.zse.sk/dokumenty-a-tlaciva",
        "vzor": r"cennik-domacnosti-ee/cennik-domacnosti-ee-(?P<r>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)[^\"']*\.pdf",
        "jednotka": "kWh",
    },
    "SPP": {
        "stranka": "https://www.spp.sk/domacnosti/elektrina/elektrina-pre-domacnosti/"
                   "ostatne-informacie-a-dokumenty-na-stiahnutie/cenniky-elektriny/regulovany-cennik-2/",
        "vzor": r"Regulovany-cennik[^\"'/]*od-(?P<d>\d{1,2})\.(?P<m>\d{1,2})\.(?P<r>\d{4})\.pdf",
        "jednotka": "MWh",
    },
    # VSE nemá dátum v názve súboru: odkaz sa hľadá podľa názvu, dátum sa číta z PDF
    "VSE": {
        "stranka": "https://www.vse.sk/potrebujem-poradit/cenniky/elektrina",
        "nazov": "Cenník za dodávku elektriny pre domácnosti",
        "jednotka": "kWh",
    },
}


def stiahni(url):
    odpoved = requests.get(url, timeout=60, headers={"User-Agent": "ceny-energii-sk (github.com/filipjurik)"})
    odpoved.raise_for_status()
    return odpoved


def najdi_cennik(stranka_html, zaklad, vzor, dnes):
    """Vráti (dátum účinnosti, url) najnovšieho už platného cenníka."""
    najdene = []
    for odkaz in re.findall(r"""href=["']([^"']+)["']""", stranka_html):
        odkaz = html.unescape(odkaz)
        zhoda = re.search(vzor, odkaz, re.I)
        if zhoda:
            datum = dt.date(int(zhoda["r"]), int(zhoda["m"]), int(zhoda["d"]))
            if datum <= dnes:
                najdene.append((datum, urljoin(zaklad, odkaz)))
    if not najdene:
        raise ValueError("na stránke sa nenašiel odkaz na platný cenník")
    return max(najdene)


def najdi_podla_nazvu(stranka_html, zaklad, nazov):
    """Vráti url naposledy nahraného PDF, ktorého odkaz má presne daný názov."""
    vzor = r"""'href':'(/documents/[^']+)'[^\[\]]*\[\s*'\s*""" + re.escape(nazov) + r"""\s*'"""
    najdene = re.findall(vzor, stranka_html)
    if not najdene:
        raise ValueError(f"na stránke sa nenašiel odkaz '{nazov}'")
    # parameter t v odkaze je čas nahratia súboru
    najnovsi = max(najdene, key=lambda o: int((re.search(r"[?&]t=(\d+)", o) or [0, 0])[1]))
    return urljoin(zaklad, html.unescape(najnovsi))


def datum_ucinnosti(text, dnes):
    zhoda = re.search(r"účinný od:? (\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", text, re.I)
    if not zhoda:
        raise ValueError("v cenníku sa nenašiel dátum účinnosti")
    datum = dt.date(int(zhoda[3]), int(zhoda[2]), int(zhoda[1]))
    if datum > dnes:
        raise ValueError(f"cenník platí až od {datum}")
    return datum


def citaj_pdf(url):
    with pdfplumber.open(io.BytesIO(stiahni(url).content)) as pdf:
        return "\n".join(strana.extract_text() or "" for strana in pdf.pages)


def citaj_dodavku(text, jednotka):
    """Z textu cenníka vráti ceny dodávky v €/kWh bez DPH: {sadzba: {s_pomocou, bez_pomoci}}."""
    riadky = {}
    for riadok in text.splitlines():
        zhoda = re.search(r"\bDD([1-6])(?:\s*,\s*DD([1-6]))?\b(.*)", riadok)
        if not zhoda:
            continue
        zvysok = zhoda[3]
        if jednotka == "kWh":
            # 4 desatinné miesta: VT bez DPH, VT s DPH, NT bez DPH, NT s DPH
            cisla = [float(c.replace(",", ".")) for c in re.findall(r"\b0,\d{4,}", zvysok)]
            ceny = cisla[0::2]
        else:
            # €/MWh, cena s DPH je v zátvorke; hodnoty pod 20 sú mesačné platby
            bez_zatvoriek = re.sub(r"\([^)]*\)", " ", zvysok)
            cisla = [float(c.replace(",", ".")) for c in re.findall(r"\b\d{2,3},\d{2,4}", bez_zatvoriek)]
            ceny = [round(c / 1000, 7) for c in cisla if c >= 20]
        if not ceny:
            continue
        for cislo in filter(None, (zhoda[1], zhoda[2])):
            riadky.setdefault("DD" + cislo, []).append(ceny[:2])

    vysledok = {}
    for sadzba in SADZBY:
        dvojica = sorted(riadky.get(sadzba, []), key=lambda c: c[0])
        if len(dvojica) != 2:
            raise ValueError(f"{sadzba}: očakávané 2 riadky s cenou, nájdené {len(dvojica)}")
        s, bez = dvojica
        dve_pasma = sadzba not in ("DD1", "DD2")
        if len(s) != len(bez) or len(s) != (2 if dve_pasma else 1):
            raise ValueError(f"{sadzba}: nesedí počet pásiem {s} / {bez}")
        for lacna, draha in zip(s, bez):
            if not (0.02 <= lacna < draha <= 0.40 and 0.005 <= draha - lacna <= 0.06):
                raise ValueError(f"{sadzba}: podozrivé ceny {lacna} / {draha}")
        vysledok[sadzba] = {"s_pomocou": s, "bez_pomoci": bez}
    return vysledok


def citaj_energie2(text_a, text_e):
    """energie2: cenník A (bez energopomoci) a E (s energopomocou), ceny v €/kWh."""
    def riadky(text):
        vysledok = {}
        for cislo, zvysok in re.findall(r"^DD([1-6]) 1,5 1,785 (.+)$", text, re.M):
            vysledok["DD" + cislo] = [float(c.replace(",", ".")) for c in zvysok.split()][0::2]
        return vysledok
    bez, s = riadky(text_a), riadky(text_e)
    return over_dodavku({k: {"s_pomocou": s.get(k, []), "bez_pomoci": bez.get(k, [])} for k in SADZBY})


def citaj_elgas(text_bez, text_s):
    """ELGAS: cenník pre jedno územie, riadky 'Dodávka VT/NT [€/MWh]' bez DPH."""
    def riadky(text):
        pasma = {}
        for pasmo in ("VT", "NT"):
            zhoda = re.search(rf"^Dodávka {pasmo} \[€/MWh\](.+)$", text, re.M)
            if not zhoda:
                raise ValueError(f"v cenníku chýba riadok Dodávka {pasmo}")
            pasma[pasmo] = [round(float(c.replace(",", ".")) / 1000, 7) for c in re.findall(r"\d+,\d+", zhoda[1])]
        # SSD má sadzby DD1 až DD6, cenníky pre ZSD a VSD len DD1 až DD3
        pocet = len(pasma["VT"])
        if pocet not in (3, 6) or len(pasma["NT"]) != pocet - 2:
            raise ValueError(f"nečakaný počet cien: {pasma}")
        return {sadzba: [pasma["VT"][i]] + ([pasma["NT"][i - 2]] if i >= 2 else [])
                for i, sadzba in enumerate(SADZBY[:pocet])}
    bez, s = riadky(text_bez), riadky(text_s)
    return over_dodavku({k: {"s_pomocou": s.get(k, []), "bez_pomoci": bez[k]} for k in bez})


def over_dodavku(dodavka):
    """Kontrola, že ceny dávajú zmysel."""
    for sadzba, ceny in dodavka.items():
        s, bez = ceny["s_pomocou"], ceny["bez_pomoci"]
        pocet = 1 if sadzba in ("DD1", "DD2") else 2
        if len(s) != pocet or len(bez) != pocet:
            raise ValueError(f"{sadzba}: nesedí počet pásiem {s} / {bez}")
        for lacna, draha in zip(s, bez):
            if not (0.02 <= lacna < draha <= 0.40 and 0.005 <= draha - lacna <= 0.06):
                raise ValueError(f"{sadzba}: podozrivé ceny {lacna} / {draha}")
    return dodavka


def koncove_ceny(dodavka, poplatky, uzemie):
    """Pripočíta distribúciu, ostatné poplatky a DPH."""
    spolocne = sum(poplatky[k] for k in ("systemove_sluzby", "prevadzka_systemu", "jadrovy_fond"))
    uz = poplatky["uzemia"][uzemie]
    dph = 1 + poplatky["dph"]
    vysledok = {}
    for sadzba, ceny in dodavka.items():
        # SSD má na rozdiel od ZSD a VSD samostatné sadzby D4 až D6
        dist = uz["sadzby"].get(uz.get("priradenie", {}).get(sadzba, DISTRIBUCNA[sadzba]))
        if not dist:  # pre toto územie ešte nemáme poplatky
            continue
        zaznam = {}
        for variant in ("s_pomocou", "bez_pomoci"):
            for pasmo, cena in zip(("vt", "nt"), ceny[variant]):
                za_kwh = dist.get("za_kwh_nt", dist["za_kwh"]) if pasmo == "nt" else dist["za_kwh"]
                spolu = cena + za_kwh + uz["straty"] + spolocne
                zaznam[f"{pasmo}_{variant}"] = round(spolu * dph, 4)
        dodavka_mes = poplatky["mesacne_dodavka"]
        if "mesacne" in dist:
            zaznam["mesacne"] = round((dodavka_mes + dist["mesacne"]) * dph, 2)
        else:
            zaznam["mesacne"] = round(dodavka_mes * dph, 2)
            # ZSD účtuje za ampér každej fázy, VSD za ampér trojfázového ističa
            kluc = "za_ampér_3f" if "za_ampér_3f" in dist else "za_ampér"
            faza = "3f" if kluc == "za_ampér_3f" else "1f"
            zaznam[f"mesacne_za_1A_istica_{faza}"] = round(dist[kluc] * dph, 4)
        vysledok[sadzba] = zaznam
    return vysledok


def nacitaj(subor, predvolene):
    cesta = DATA / subor
    return json.loads(cesta.read_text(encoding="utf-8")) if cesta.exists() else predvolene


def uloz(subor, obsah):
    (DATA / subor).write_text(json.dumps(obsah, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def stranka(url):
    odpoved = stiahni(url)
    odpoved.encoding = "utf-8"
    return odpoved.text


def najdi_elgas(stranka_html, vzor):
    """ELGAS nemá dátum v adrese: vyberie naposledy nahraný súbor."""
    najdene = re.findall(r"""href=["'](https://www\.elgas\.sk/wp-content/uploads/\d{4}/\d\d/""" + vzor + r""")["']""",
                         stranka_html)
    if not najdene:
        raise ValueError(f"na stránke ELGAS sa nenašiel cenník {vzor}")
    return max(najdene)


def elektrina_z_jedneho_cennika(cfg, dnes):
    html_stranky = stranka(cfg["stranka"])
    if "nazov" in cfg:
        url = najdi_podla_nazvu(html_stranky, cfg["stranka"], cfg["nazov"])
        text = citaj_pdf(url)
        datum = datum_ucinnosti(text, dnes)
    else:
        datum, url = najdi_cennik(html_stranky, cfg["stranka"], cfg["vzor"], dnes)
        text = citaj_pdf(url)
    dodavka = citaj_dodavku(text, cfg["jednotka"])
    return datum, url, {u: dodavka for u in ("ZSD", "SSD", "VSD")}


def elektrina_energie2(dnes):
    zaklad = "https://www.energie2.sk/cennik-elektrickej-energie/"
    html_stranky = stranka(zaklad)
    datum_a, url_a = najdi_cennik(html_stranky, zaklad,
        r"elektriny-pre-odberatelov-v-domacnosti-A--platny-od-(?P<d>\d\d)\.(?P<m>\d\d)\.(?P<r>\d{4})\.pdf", dnes)
    _, url_e = najdi_cennik(html_stranky, zaklad,
        r"adresnu-energopomoc-Cennik-E-platny-od-(?P<d>\d\d)\.(?P<m>\d\d)\.(?P<r>\d{4})\.pdf", dnes)
    dodavka = citaj_energie2(citaj_pdf(url_a), citaj_pdf(url_e))
    return datum_a, url_a, {u: dodavka for u in ("ZSD", "SSD", "VSD")}


def elektrina_elgas(dnes):
    html_stranky = stranka("https://www.elgas.sk/tarify-a-ceny/elektrina/")
    uzemia, datum, zdroj = {}, None, None
    for uzemie in ("ZSD", "SSD", "VSD"):
        texty = []
        for variant in ("bez_energopomoci", "s_energopomocou"):
            url = najdi_elgas(html_stranky, rf"Regulovany_cennik_elektriny_pre_domacnosti_{uzemie}_{variant}_[^\"'/]+\.pdf")
            texty.append(citaj_pdf(url))
            zdroj = zdroj or url
        datum = datum_ucinnosti(texty[0], dnes)
        uzemia[uzemie] = citaj_elgas(*texty)
    return datum, zdroj, uzemia


def obnov_poplatky(dnes, stav):
    """Načíta aktuálne poplatky; ak sa to nepodarí, nechá posledné z tohto roka."""
    import poplatky

    ulozene = nacitaj("distribucia.json", {})
    vysledok = {}
    for druh, zdroj in poplatky.ZDROJE.items():
        try:
            vysledok[druh] = zdroj(dnes)
            stav["poplatky"][druh] = {"ok": True}
        except Exception as chyba:
            stav["poplatky"][druh] = {"ok": False, "chyba": str(chyba)}
            stare = ulozene.get(druh, {})
            if stare.get("platne_od", "").startswith(str(dnes.year)):
                vysledok[druh] = stare
    if vysledok:
        uloz("distribucia.json", {**ulozene, **vysledok})
    return vysledok


def main():
    import plyn

    dnes = dt.date.today()
    stav = {"kontrola": dnes.isoformat(), "poplatky": {}, "dodavatelia": {}, "plyn": {}}
    poplatky = obnov_poplatky(dnes, stav)

    zdroje = {meno: (lambda c=cfg: elektrina_z_jedneho_cennika(c, dnes)) for meno, cfg in DODAVATELIA.items()}
    zdroje["ELGAS"] = lambda: elektrina_elgas(dnes)
    zdroje["energie2"] = lambda: elektrina_energie2(dnes)

    def elektrina(zdroj):
        datum, url, dodavky = zdroj()
        return {"platne_od": datum.isoformat(), "zdroj": url,
                "uzemia": {u: koncove_ceny(d, poplatky["elektrina"], u)
                           for u, d in dodavky.items()}}

    def plynovy(zdroj):
        datum, url, sadzby = zdroj(dnes, poplatky["plyn"])
        return {"platne_od": datum.isoformat(), "zdroj": url, "sadzby": sadzby}

    for subor, kluc, zoznam, spracuj in (("elektrina.json", "dodavatelia", zdroje, elektrina),
                                         ("plyn.json", "plyn", plyn.ZDROJE, plynovy)):
        vystup = nacitaj(subor, {"dodavatelia": {}})
        for meno, zdroj in zoznam.items():
            try:
                druh = "plyn" if kluc == "plyn" else "elektrina"
                if druh not in poplatky:
                    raise ValueError(f"chýbajú distribučné poplatky na rok {dnes.year}")
                vystup["dodavatelia"][meno] = spracuj(zdroj)
                stav[kluc][meno] = {"ok": True}
            except Exception as chyba:  # jeden dodávateľ nesmie zhodiť ostatných
                stav[kluc][meno] = {"ok": False, "chyba": str(chyba)}
        uloz(subor, vystup)

    uloz("stav.json", stav)
    print(json.dumps(stav, ensure_ascii=False, indent=2))
    vsetky = [d for k in ("poplatky", "dodavatelia", "plyn") for d in stav[k].values()]
    return 0 if all(d["ok"] for d in vsetky) else 1


if __name__ == "__main__":
    sys.exit(main())
