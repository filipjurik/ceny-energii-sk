import re, html, requests
from urllib.parse import urljoin
H = {"User-Agent": "ceny-energii-sk (github.com/filipjurik)"}
out = []
for u in ["https://www.urso.gov.sk/220296-sk/ceny-energii-a-vody-na-rok-2027/",
          "https://www.urso.gov.sk/cenove-rozhodnutia/",
          "https://www.urso.gov.sk/elektroenergetika-cenove-rozhodnutia/",
          "https://www.urso.gov.sk/",
          "https://data.urso.gov.sk/CISRES/Agenda.nsf",
          "https://data.urso.gov.sk/robots.txt"]:
    try:
        r = requests.get(u, headers=H, timeout=40)
        out.append(f"\n## {r.status_code} {r.url} ({len(r.text)})")
        if "robots" in u:
            out.append(r.text[:500]); continue
        for h, t in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r.text, re.S):
            t = " ".join(re.sub(r"<[^>]+>", " ", t).split())
            if re.search(r"rozhodnut|CISRES|dom[aá]cnost", h + t, re.I):
                out.append(f"{t[:90]} | {urljoin(r.url, html.unescape(h))}")
    except Exception as e:
        out.append(f"\n## CHYBA {u}: {str(e)[:150]}")
open("pruzkum.txt", "w").write("\n".join(out[:150]))
