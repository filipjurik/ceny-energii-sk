"""Výber cien zo stiahnutých súborov (bez závislosti na Home Assistante)."""


def zaznam(data, volba):
    """Vráti ceny pre zvoleného dodávateľa, územie a sadzbu, alebo None."""
    dodavatel = data.get("dodavatelia", {}).get(volba["dodavatel"])
    if not dodavatel:
        return None
    if volba["energia"] == "plyn":
        return dodavatel["sadzby"].get(volba["sadzba"])
    return dodavatel["uzemia"].get(volba["uzemie"], {}).get(volba["sadzba"])


def hodnoty(data, volba):
    """Vráti slovník {kľúč senzora: hodnota} pre zvolenú možnosť."""
    ceny = zaznam(data, volba)
    if ceny is None:
        return {}
    variant = "s_pomocou" if volba["energopomoc"] else "bez_pomoci"
    if volba["energia"] == "plyn":
        return {"cena": ceny[variant], "mesacne": ceny["mesacne"]}

    mesacne = ceny["mesacne"]
    if "mesacne_za_1A_istica_1f" in ceny:  # ZSD a SSD: za ampér každej fázy
        mesacne += ceny["mesacne_za_1A_istica_1f"] * volba["istic"] * volba["fazy"]
    elif "mesacne_za_1A_istica_3f" in ceny:  # VSD: za ampér trojfázového ističa
        mesacne += ceny["mesacne_za_1A_istica_3f"] * volba["istic"]
    vysledok = {"cena_vt": ceny[f"vt_{variant}"], "mesacne": round(mesacne, 2)}
    if f"nt_{variant}" in ceny:
        vysledok["cena_nt"] = ceny[f"nt_{variant}"]
    return vysledok


def potrebuje_istic(data, volba):
    ceny = zaznam(data, volba) or {}
    return any(k.startswith("mesacne_za_1A") for k in ceny)
