"""Dočasný prieskum: texty cenníkov plynu a stránky ďalších dodávateľov."""
import io, re, html, requests, pdfplumber
from urllib.parse import urljoin
H = {"User-Agent": "ceny-energii-sk (github.com/filipjurik)"}
out = []
def pdf(url, n=3500):
    try:
        r = requests.get(url, headers=H, timeout=60); r.raise_for_status()
        with pdfplumber.open(io.BytesIO(r.content)) as p:
            t = "\n".join(s.extract_text() or "" for s in p.pages)
        riadky = [x for x in t.splitlines() if re.search(r"\bD\d|DD\d|nergopomoc|[Úú]činn|€/kWh|EUR/kWh|EUR/MWh|€/MWh", x)]
        out.append(f"\n## PDF {url} ({len(t)})\n" + "\n".join(riadky)[:n])
    except Exception as e:
        out.append(f"## CHYBA {url}: {str(e)[:200]}")
def odkazy(url):
    try:
        r = requests.get(url, headers=H, timeout=40); r.encoding = "utf-8"
        n = [f"{' '.join(re.sub(r'<[^>]+>', ' ', t).split())[:110]} | {urljoin(r.url, html.unescape(h))}"
             for h, t in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r.text, re.S)
             if ".pdf" in h.lower() and re.search(r"cen|domac|2027", h + t, re.I)]
        out.append(f"\n## {r.status_code} {url}\n" + "\n".join(list(dict.fromkeys(n))[:30]))
    except Exception as e:
        out.append(f"## CHYBA {url}: {str(e)[:200]}")
B="https://www.elgas.sk/wp-content/uploads/2026/12/"
pdf(B+"Cennik_dodavky_zemneho_plynu_pre_domacnosti_bez_energopomoci_2027_18_12_K.pdf", 1800)
pdf(B+"Cennik_dodavky_zemneho_plynu_pre_domacnosti_s_energopomocou_2027_18_12_K.pdf", 1800)
pdf(B+"Regulovany_cennik_elektriny_pre_domacnosti_SSD_bez_energopomoci_2027_17_12_L.pdf", 2500)
pdf(B+"Regulovany_cennik_elektriny_pre_domacnosti_SSD_s_energopomocou_2027_17_12_L.pdf", 1500)
pdf("https://www.magna-energia.sk/wp-content/uploads/2026/12/cennik-zranitelni-odberatelia-2027.pdf", 5000)
for u in ["https://www.magna-energia.sk/domacnosti/", "https://www.magna-energia.sk/", "https://www.energie2.sk/domacnosti/", "https://www.energie2.sk/vas-dodavatel-elektriny-a-plynu/", "https://www.energie2.sk/cenniky/", "https://www.sse.sk/", "https://www.sse.sk/domacnosti"]:
    odkazy(u)
    try:
        r = requests.get(u, headers=H, timeout=30)
        out += sorted(set(re.findall(r'href=["\']([^"\']*cenni[^"\']*)', r.text, re.I)))[:15]
    except Exception:
        pass
open("pruzkum.txt", "w").write("\n".join(out) + "\n")
