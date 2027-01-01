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
pdf("https://www.zse.sk/dokumenty/cennik-za-zdruzenu-dodavku-plynu-bez-adresnej-energopomoci/cennik-za-zdruzenu-dodavku-plynu-bez-adresnej-energopomoci-2027-01-01_00_00_00.pdf")
pdf("https://www.spp.sk/wp-content/uploads/2026/12/Regulovany-cennik-pre-DOM_rozh.-URSO-a-NV-od-1.1.2027-ev.-c.-RD012027.pdf")
pdf("https://www.vse.sk/documents/20125/2116684/esk+cenn%c3%adk+plynu+a+4427+v5.pdf/bc8b9069-0b6d-6d04-29f5-539306423be6?t=1796820940266")
for u in ["https://www.elgas.sk/tarify-a-ceny/elektrina/", "https://www.elgas.sk/tarify-a-ceny/plyn/", "https://www.magna-energia.sk/dokumenty/",
          "https://www.energie2.sk/cennik-elektrickej-energie/", "https://www.energie2.sk/cennik-plynu/"]:
    odkazy(u)
open("pruzkum.txt", "w").write("\n".join(out) + "\n")
