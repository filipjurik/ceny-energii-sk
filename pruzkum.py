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
import urllib.parse
def text(url):
    r = requests.get(url, headers=H, timeout=60); r.raise_for_status()
    with pdfplumber.open(io.BytesIO(r.content)) as p:
        return "\n".join(x.extract_text() or "" for x in p.pages)
def cely(url, od=None, n=2600):
    try:
        t = text(url); i = t.find(od) if od else 0
        out.append(f"\n## PDF {url}\n" + t[max(i,0):max(i,0)+n])
    except Exception as e:
        out.append(f"## CHYBA {url}: {str(e)[:150]}")
E="https://www.elgas.sk/wp-content/uploads/2026/12/"
cely(E+"Cennik_dodavky_zemneho_plynu_pre_domacnosti_bez_energopomoci_2027_18_12_K.pdf", n=3000)
cely(E+"Regulovany_cennik_elektriny_pre_domacnosti_SSD_bez_energopomoci_2027_17_12_L.pdf", n=3500)
G="https://www.energie2.sk/data/energie2.sk/documents/"
cely(G+"Cennik-dodavky-zemneho-plynu-pre-odberatelov-v-domacnosti-A--platny-od-01.01.2027.pdf", n=3000)
cely("https://www.magna-energia.sk/wp-content/uploads/2026/12/cennik-zranitelni-odberatelia-2027.pdf", n=4000)
try:
    r = requests.get("https://www.energie2.sk/cennik-elektrickej-energie/", headers=H, timeout=40)
    out.append("## energie2 elektrina\n" + "\n".join(sorted(set(x for x in re.findall(r'href="([^"]+\.pdf)"', r.text) if re.search("cennik", x, re.I)))))
except Exception as e:
    out.append(str(e))
cely("https://www.spp.sk/wp-content/uploads/2026/12/Regulovany-cennik-pre-DOM_rozh.-URSO-a-NV-od-1.1.2027-ev.-c.-RD012027.pdf", "regulovanými cenami s energopomocou", 1500)
open("pruzkum.txt", "w").write("\n".join(out) + "\n")
