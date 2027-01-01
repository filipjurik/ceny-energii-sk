"""Sťahovanie cien z repozitára."""
import logging

from aiohttp import ClientError, ClientTimeout

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, INTERVAL, URL

_LOGGER = logging.getLogger(__name__)


async def async_stiahni(hass, subor):
    """Stiahne jeden JSON súbor s údajmi."""
    session = async_get_clientsession(hass)
    async with session.get(URL + subor, timeout=ClientTimeout(total=30)) as odpoved:
        odpoved.raise_for_status()
        # GitHub posiela JSON ako text/plain
        return await odpoved.json(content_type=None)


class CenyCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=INTERVAL)
        self.energia = entry.data["energia"]

    async def _async_update_data(self):
        try:
            return {
                "ceny": await async_stiahni(self.hass, f"{self.energia}.json"),
                "stav": await async_stiahni(self.hass, "stav.json"),
            }
        except (ClientError, TimeoutError, ValueError) as chyba:
            raise UpdateFailed(f"Nepodarilo sa stiahnuť ceny: {chyba}") from chyba
