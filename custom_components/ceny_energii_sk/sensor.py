"""Senzory s cenami."""
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .vypocet import hodnoty

JEDNOTKY = {"cena_vt": "EUR/kWh", "cena_nt": "EUR/kWh", "cena": "EUR/kWh", "mesacne": "EUR"}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    if entry.data["energia"] == "plyn":
        kluce = ["cena", "mesacne"]
    else:
        kluce = ["cena_vt", "mesacne"]
        # dvojtarifné sadzby majú aj nízku tarifu
        if entry.data["sadzba"] not in ("DD1", "DD2"):
            kluce.insert(1, "cena_nt")
        else:  # po zmene na jednotarifnú sadzbu odstráni starý senzor nízkej tarify
            registry = er.async_get(hass)
            stary = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_cena_nt")
            if stary:
                registry.async_remove(stary)
    async_add_entities(CenaSenzor(coordinator, entry, kluc) for kluc in kluce)


class CenaSenzor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, kluc):
        super().__init__(coordinator)
        self._kluc = kluc
        self._volba = dict(entry.data)
        self._attr_translation_key = kluc
        self._attr_unique_id = f"{entry.entry_id}_{kluc}"
        self._attr_native_unit_of_measurement = JEDNOTKY[kluc]
        self._attr_suggested_display_precision = 2 if kluc == "mesacne" else 4
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_icon = "mdi:fire" if self._volba["energia"] == "plyn" else "mdi:flash"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=self._volba["dodavatel"],
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self):
        return hodnoty(self.coordinator.data["ceny"], self._volba).get(self._kluc)

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        dodavatel = self.coordinator.data["ceny"].get("dodavatelia", {}).get(self._volba["dodavatel"], {})
        stav = self.coordinator.data["stav"]
        kluc = "plyn" if self._volba["energia"] == "plyn" else "dodavatelia"
        return {
            "platne_od": dodavatel.get("platne_od"),
            "zdroj": dodavatel.get("zdroj"),
            "posledna_kontrola": stav.get("kontrola"),
            # False znamená, že cenník sa nepodarilo prečítať a cena je z minulej kontroly
            "kontrola_uspesna": stav.get(kluc, {}).get(self._volba["dodavatel"], {}).get("ok"),
        }
