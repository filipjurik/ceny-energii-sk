import requests
H = {"User-Agent": "ceny-energii-sk (github.com/filipjurik)"}
B = "https://data.urso.gov.sk/CISRES/Agenda.nsf"
out = []
for u in [B, B + "/$defaultview?ReadViewEntries&count=5", B + "/$defaultview?SearchView&Query=Stredoslovensk%C3%A1%20energetika&count=20"]:
    try:
        r = requests.get(u, headers=H, timeout=40)
        out.append(f"## {r.status_code} {u}\n{r.text[:2500]}")
    except Exception as e:
        out.append(f"## CHYBA {u}: {str(e)[:150]}")
open("pruzkum.txt", "w").write("\n".join(out))
