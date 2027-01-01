# ceny-energii-sk

Koncové ceny elektriny pre domácnosti na Slovensku (s DPH), s energopomocou aj bez nej.
Aktualizuje sa denne cez GitHub Actions.

- `data/elektrina.json` – ceny v €/kWh a mesačné platby v €
- `data/stav.json` – výsledok poslednej kontroly
- `data/distribucia.json` – distribúcia a poplatky (bez DPH), **zatiaľ zadávané ručne**

Zatiaľ: ZSE, SPP a VSE, územia ZSD, SSD a VSD. Údaje sú informatívne.

SSD: ceny DD1 a DD2 platia pre istič do 3×40 A. Od 1. 7. 2027 sa nad 3×40 A účtuje D1 a D2 inak (za ampér).
