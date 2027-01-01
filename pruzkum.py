"""Dočasný prieskum: odkazy na cenníky plynu a ostatných dodávateľov."""
import re, html, requests
from urllib.parse import urljoin
H = {"User-Agent": "ceny-energii-sk (github.com/filipjurik)"}
out = []
def pozri(url, filt, max_n=40):
    try:
        r = requests.get(url, headers=H, timeout=40); r.encoding = "utf-8"
        out.append(f"## {r.status_code} {len(r.text)} {r.url}")
        n = []
        for href, txt in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r.text, re.S):
            t = " ".join(re.sub(r"<[^>]+>", " ", txt).split())
            u = urljoin(r.url, html.unescape(href))
            if re.search(filt, t + " " + u, re.I):
                n.append(f"{t[:100]} | {u}")
        for c, t in re.findall(r"""'href':'(/documents/[^']+)'[^\[\]]*\[\s*'([^']*)'""", r.text):
            if re.search(filt, t + c, re.I):
                n.append(f"{t.strip()} | {c}")
        out.extend(list(dict.fromkeys(n))[:max_n])
    except Exception as e:
        out.append(f"## CHYBA {url}: {str(e)[:200]}")
pozri("https://www.zse.sk/dokumenty-a-tlaciva", r"cennik[^|]*plyn|plyn[^|]*\.pdf")
pozri("https://www.spp.sk/domacnosti/plyn/plyn-pre-domacnosti/ostatne-informacie-a-dokumenty-na-stiahnutie/cenniky-plyn/regulovany-cennik/", r"\.pdf|cennik")
pozri("https://www.vse.sk/potrebujem-poradit/cenniky/plyn", r"plyn")
for u in ["https://www.elgas.sk/produkty/domacnost/", "https://www.elgas.sk/", "https://www.magna-energia.sk/", "https://www.energie2.sk/"]:
    pozri(u, r"cenn|dokument|stiahnu", 25)
open("pruzkum.txt", "w").write("\n".join(out) + "\n")
