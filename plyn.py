"""Ceny plynu pre domácnosti: koncové ceny s DPH v sadzbách D1 až D8."""
import re

from scraper import citaj_pdf, datum_ucinnosti, najdi_cennik, najdi_elgas, najdi_podla_nazvu, stranka

SADZBY = [f"D{i}" for i in range(1, 9)]


def cislo(text):
    return float(text.replace(",", "."))


def zostav(s_pomocou, bez_pomoci, mesacne):
    """Spojí tri zoznamy po 8 hodnôt a skontroluje, že dávajú zmysel."""
    if not len(s_pomocou) == len(bez_pomoci) == len(mesacne) == 8:
        raise ValueError(f"nečakaný počet sadzieb: {len(s_pomocou)}/{len(bez_pomoci)}/{len(mesacne)}")
    vysledok = {}
    for sadzba, s, bez, mes in zip(SADZBY, s_pomocou, bez_pomoci, mesacne):
        # v D5 až D8 je rozdiel s pomocou a bez nej takmer nulový (zaokrúhľovanie)
        if not (0.03 <= s <= bez + 0.00002 and bez <= 0.15 and 3 <= mes <= 600):
            raise ValueError(f"{sadzba}: podozrivé ceny {s} / {bez} / {mes}")
        vysledok[sadzba] = {"s_pomocou": round(s, 5), "bez_pomoci": round(bez, 5), "mesacne": round(mes, 2)}
    return vysledok


def citaj_zdruzeny(text):
    """ZSE a VSE: 'D2 7,22 8,88 0,05605 0,06894', najprv bez pomoci, potom s pomocou."""
    riadky = re.findall(r"^D([1-8]) \d+,\d\d (\d+,\d\d) 0,\d{5} (0,\d{5})$", text, re.M)
    if [r[0] for r in riadky] != [str(i) for i in range(1, 9)] * 2:
        raise ValueError(f"nečakané riadky s cenami: {len(riadky)}")
    bez, s = riadky[:8], riadky[8:]
    return zostav([cislo(r[2]) for r in s], [cislo(r[2]) for r in bez], [cislo(r[1]) for r in bez])


def citaj_spp(text):
    """SPP: štyri tabuľky 'D2 8,88 0,05578', posledné dve sú s DPH (s pomocou, bez pomoci)."""
    riadky = re.findall(r"^D([1-8]) (\d+,\d\d) (0,\d{5})$", text, re.M)
    if [r[0] for r in riadky] != [str(i) for i in range(1, 9)] * 4:
        raise ValueError(f"nečakané riadky s cenami: {len(riadky)}")
    s_bez_dph, s, bez = riadky[:8], riadky[16:24], riadky[24:]
    for a, b in zip(s_bez_dph, s):
        if abs(cislo(a[2]) * 1.23 - cislo(b[2])) > 0.00002:
            raise ValueError("tabuľka s DPH nesedí s tabuľkou bez DPH")
    return zostav([cislo(r[2]) for r in s], [cislo(r[2]) for r in bez], [cislo(r[1]) for r in bez])


def citaj_elgas_plyn(text):
    """ELGAS: časť 'Koncová cena', riadky 's DPH' (mesačné platby, potom €/MWh)."""
    if "Koncová cena" not in text:
        raise ValueError("v cenníku chýba časť Koncová cena")
    riadky = re.findall(r"^s DPH (.+)$", text[text.index("Koncová cena"):], re.M)
    mesacne, za_mwh = ([cislo(c) for c in r.split()] for r in riadky[:2])
    return mesacne, [c / 1000 for c in za_mwh]


def z_dodavky(dodavka_s, dodavka_bez, p):
    """K cene dodávky bez DPH pripočíta distribúciu, prepravu, skladovanie a DPH."""
    dph = 1 + p["dph"]
    ostatne = [d + t + p["skladovanie"] for d, t in zip(p["distribucia_za_kwh"], p["preprava"])]
    return zostav([(c + o) * dph for c, o in zip(dodavka_s, ostatne)],
                  [(c + o) * dph for c, o in zip(dodavka_bez, ostatne)],
                  [(p["mesacne_dodavka"] + m) * dph for m in p["distribucia_mesacne"]])


def citaj_energie2(text):
    riadky = re.findall(r"^Tarifná skupina ([1-8]) 1,50? 1,845 (0,\d+) 0,\d+", text, re.M)
    if [r[0] for r in riadky] != [str(i) for i in range(1, 9)]:
        raise ValueError(f"nečakané riadky s cenami: {riadky}")
    return [cislo(r[1]) for r in riadky]


def citaj_magna(text):
    """MAGNA: jedna cena komodity (€/MWh bez DPH) pre D1 až D8: bez pomoci, s pomocou."""
    zhoda = re.search(r"odberateľ plynu v domácnosti \S+ D1-D8 (\d+,\d+) (\d+,\d+)", text)
    if not zhoda:
        raise ValueError("v cenníku sa nenašla cena plynu pre domácnosti")
    bez, s = cislo(zhoda[1]) / 1000, cislo(zhoda[2]) / 1000
    return [s] * 8, [bez] * 8


def zse(dnes, poplatky):
    zaklad = "https://www.zse.sk/dokumenty-a-tlaciva"
    datum, url = najdi_cennik(stranka(zaklad), zaklad,
        r"cennik-za-zdruzenu-dodavku-plynu-[a-z-]*energopomoci-(?P<r>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)[^\"']*\.pdf", dnes)
    return datum, url, citaj_zdruzeny(citaj_pdf(url))


def spp(dnes, poplatky):
    zaklad = ("https://www.spp.sk/domacnosti/plyn/plyn-pre-domacnosti/ostatne-informacie-a-dokumenty-na-stiahnutie/"
              "cenniky-plyn/regulovany-cennik/")
    datum, url = najdi_cennik(stranka(zaklad), zaklad,
        r"Regulovany-cennik[^\"'/]*od-(?P<d>\d{1,2})\.(?P<m>\d{1,2})\.(?P<r>\d{4})[^\"'/]*\.pdf", dnes)
    return datum, url, citaj_spp(citaj_pdf(url))


def vse(dnes, poplatky):
    zaklad = "https://www.vse.sk/potrebujem-poradit/cenniky/plyn"
    url = najdi_podla_nazvu(stranka(zaklad), zaklad, "Cenník za združenú dodávku plynu pre domácnosti A")
    text = citaj_pdf(url)
    return datum_ucinnosti(text, dnes), url, citaj_zdruzeny(text)


def elgas(dnes, poplatky):
    html_stranky = stranka("https://www.elgas.sk/tarify-a-ceny/plyn/")
    url_bez, url_s = (najdi_elgas(html_stranky, rf"Cennik_dodavky_zemneho_plynu_pre_domacnosti_{v}_[^\"'/]+\.pdf")
                      for v in ("bez_energopomoci", "s_energopomocou"))
    text_bez = citaj_pdf(url_bez)
    mesacne, bez = citaj_elgas_plyn(text_bez)
    _, s = citaj_elgas_plyn(citaj_pdf(url_s))
    return datum_ucinnosti(text_bez, dnes), url_bez, zostav(s, bez, mesacne)


def energie2(dnes, poplatky):
    zaklad = "https://www.energie2.sk/cennik-plynu/"
    html_stranky = stranka(zaklad)
    datum, url_a = najdi_cennik(html_stranky, zaklad,
        r"plynu-pre-odberatelov-v-domacnosti-A--platny-od-(?P<d>\d\d)\.(?P<m>\d\d)\.(?P<r>\d{4})\.pdf", dnes)
    _, url_e = najdi_cennik(html_stranky, zaklad,
        r"v-domacnosti-E--adresna-energopomoc-platny-od-(?P<d>\d\d)\.(?P<m>\d\d)\.(?P<r>\d{4})\.pdf", dnes)
    return datum, url_a, z_dodavky(citaj_energie2(citaj_pdf(url_e)), citaj_energie2(citaj_pdf(url_a)), poplatky)


def magna(dnes, poplatky):
    zaklad = "https://www.magna-energia.sk/dokumenty/"
    datum, url = najdi_cennik(stranka(zaklad).replace(".pdf", "-01-01.pdf"), zaklad,
        r"cennik-zranitelni-odberatelia-(?P<r>\d{4})-(?P<m>01)-(?P<d>01)\.pdf", dnes)
    url = url.replace("-01-01.pdf", ".pdf")
    s, bez = citaj_magna(citaj_pdf(url))
    return datum, url, z_dodavky(s, bez, poplatky)


ZDROJE = {"ZSE": zse, "SPP": spp, "VSE": vse, "ELGAS": elgas, "energie2": energie2, "MAGNA": magna}
