# ceny-energii-sk

Koncové ceny elektriny a plynu pre domácnosti na Slovensku (s DPH), s energopomocou aj bez nej.
Aktualizuje sa denne cez GitHub Actions.

- `data/elektrina.json` – ceny v €/kWh a mesačné platby v €
- `data/plyn.json` – ceny v €/kWh a mesačné platby v €, sadzby D1 až D8
- `data/stav.json` – výsledok poslednej kontroly
- `data/distribucia.json` – distribúcia, poplatky (bez DPH) a DPH, čítané automaticky z cenníkov ELGAS

Nič sa nezadáva ručne. Ak sa niektorý cenník nedá prečítať, ostanú posledné ceny, beh na GitHube skončí chybou
a dôvod je v `data/stav.json`.

## Dodávatelia

- Elektrina: ZSE, SPP, VSE, ELGAS, energie2 (územia ZSD, SSD, VSD)
- Plyn: ZSE, SPP, VSE, ELGAS, energie2, MAGNA

Chýba SSE (jej stránka z GitHubu neodpovedá) a elektrina MAGNA (cenník nemá ceny podľa sadzieb DD).

## Poznámky

- energie2: bez energopomoci sa berie cenník A, s energopomocou cenník E.
- ELGAS má pre ZSD a VSD len sadzby DD1 až DD3.
- SSD: ceny DD1 a DD2 platia pre istič do 3×40 A. Od 1. 7. 2027 sa nad 3×40 A účtuje D1 a D2 inak (za ampér).

Údaje sú informatívne.
