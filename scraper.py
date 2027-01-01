#!/usr/bin/env python3
"""Zisti koncové ceny elektriny pre domácnosti (s DPH) a uloží ich do data/elektrina.json."""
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
    zhoda = re.search(r"Účinný od (\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", text)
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
                spolu = cena + dist["za_kwh"] + uz["straty"] + spolocne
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


def main():
    dnes = dt.date.today()
    poplatky_roky = nacitaj("distribucia.json", {})
    vystup = nacitaj("elektrina.json", {"dodavatelia": {}})
    stav = {"kontrola": dnes.isoformat(), "dodavatelia": {}}

    for meno, cfg in DODAVATELIA.items():
        text = ""
        try:
            odpoved = stiahni(cfg["stranka"])
            odpoved.encoding = "utf-8"
            if "nazov" in cfg:
                url = najdi_podla_nazvu(odpoved.text, cfg["stranka"], cfg["nazov"])
                text = citaj_pdf(url)
                datum = datum_ucinnosti(text, dnes)
            else:
                datum, url = najdi_cennik(odpoved.text, cfg["stranka"], cfg["vzor"], dnes)
                text = citaj_pdf(url)
            poplatky = poplatky_roky.get(str(dnes.year))
            if not poplatky:
                raise ValueError(f"chýbajú distribučné poplatky na rok {dnes.year}")
            dodavka = citaj_dodavku(text, cfg["jednotka"])
            vystup["dodavatelia"][meno] = {
                "platne_od": datum.isoformat(),
                "zdroj": url,
                "uzemia": {u: koncove_ceny(dodavka, poplatky, u) for u in poplatky["uzemia"]},
            }
            stav["dodavatelia"][meno] = {"ok": True}
        except Exception as chyba:  # jeden dodávateľ nesmie zhodiť ostatných
            stav["dodavatelia"][meno] = {
                "ok": False,
                "chyba": str(chyba),
                "riadky": [r for r in text.splitlines() if re.search(r"DD[1-6]", r)][:40],
            }

    uloz("elektrina.json", vystup)
    uloz("stav.json", stav)
    print(json.dumps(stav, ensure_ascii=False, indent=2))
    return 0 if all(d["ok"] for d in stav["dodavatelia"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
