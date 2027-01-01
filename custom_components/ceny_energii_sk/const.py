"""Konštanty integrácie Ceny energií SK."""
from datetime import timedelta

DOMAIN = "ceny_energii_sk"
URL = "https://raw.githubusercontent.com/filipjurik/ceny-energii-sk/main/data/"
INTERVAL = timedelta(hours=3)
UZEMIA = {"ZSD": "Západ (ZSD)", "SSD": "Stred (SSD)", "VSD": "Východ (VSD)"}
# popisy plynových sadzieb podľa ročnej spotreby
ROZSAHY = {
    "D1": "D1 (do 2 138 kWh ročne)", "D2": "D2 (2 138 – 18 173 kWh)", "D3": "D3 (18 173 – 42 760 kWh)",
    "D4": "D4 (42 760 – 69 485 kWh)", "D5": "D5 (69 485 – 85 000 kWh)", "D6": "D6 (85 000 – 100 000 kWh)",
    "D7": "D7 (100 000 – 300 000 kWh)", "D8": "D8 (300 000 – 641 400 kWh)",
}
