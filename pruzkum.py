from scraper import citaj_pdf, najdi_elgas, stranka
h = stranka("https://www.elgas.sk/tarify-a-ceny/elektrina/")
out = []
for u in ("ZSD", "VSD"):
    url = najdi_elgas(h, rf"Regulovany_cennik_elektriny_pre_domacnosti_{u}_bez_energopomoci_[^\"'/]+\.pdf")
    out.append(f"## {u}\n" + citaj_pdf(url)[:2500])
open("pruzkum.txt", "w").write("\n".join(out))
