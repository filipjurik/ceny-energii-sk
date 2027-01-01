"""Nastavenie cez rozhranie Home Assistanta."""
import voluptuous as vol
from aiohttp import ClientError

from homeassistant.config_entries import SOURCE_RECONFIGURE, ConfigFlow
from homeassistant.helpers import selector

from .const import DOMAIN, ROZSAHY, UZEMIA
from .coordinator import async_stiahni
from .vypocet import potrebuje_istic


def vyber(moznosti, translation_key=None):
    nastavenie = selector.SelectSelectorConfig(options=moznosti, mode=selector.SelectSelectorMode.DROPDOWN)
    if translation_key:
        nastavenie["translation_key"] = translation_key
    return selector.SelectSelector(nastavenie)


def cislo(od, do):
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=od, max=do, step=1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="A"))


class CenyEnergiiConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._volba = {}
        self._data = {}

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=["elektrina", "plyn"])

    async def async_step_reconfigure(self, user_input=None):
        energia = self._get_reconfigure_entry().data["energia"]
        return await (self.async_step_plyn() if energia == "plyn" else self.async_step_elektrina())

    async def async_step_elektrina(self, user_input=None):
        return await self._dodavatel("elektrina")

    async def async_step_plyn(self, user_input=None):
        return await self._dodavatel("plyn")

    async def _dodavatel(self, energia):
        try:
            self._data = await async_stiahni(self.hass, f"{energia}.json")
        except (ClientError, TimeoutError, ValueError):
            return self.async_abort(reason="nedostupne")
        self._volba = {"energia": energia}
        return await self.async_step_dodavatel()

    async def async_step_dodavatel(self, user_input=None):
        if user_input is not None:
            self._volba.update(user_input)
            return await self.async_step_sadzba()
        pole = {vol.Required("dodavatel"): vyber(sorted(self._data["dodavatelia"]))}
        if self._volba["energia"] == "elektrina":
            pole[vol.Required("uzemie")] = vyber([{"value": k, "label": v} for k, v in UZEMIA.items()])
        return self.async_show_form(step_id="dodavatel", data_schema=self._s_predvolbami(pole))

    async def async_step_sadzba(self, user_input=None):
        dodavatel = self._data["dodavatelia"][self._volba["dodavatel"]]
        if self._volba["energia"] == "plyn":
            sadzby = list(dodavatel["sadzby"])
        else:
            sadzby = list(dodavatel["uzemia"][self._volba["uzemie"]])
        if user_input is not None:
            self._volba.update(user_input)
            if self._volba["energia"] == "elektrina" and potrebuje_istic(self._data, self._volba):
                return await self.async_step_istic()
            return await self._uloz()
        pole = {
            vol.Required("sadzba"): vyber([{"value": s, "label": ROZSAHY.get(s, s)} for s in sadzby]),
            vol.Required("energopomoc", default=False): selector.BooleanSelector(),
        }
        return self.async_show_form(step_id="sadzba", data_schema=self._s_predvolbami(pole))

    async def async_step_istic(self, user_input=None):
        if user_input is not None:
            self._volba["istic"] = int(user_input["istic"])
            self._volba["fazy"] = int(user_input["fazy"])
            return await self._uloz()
        pole = {
            vol.Required("istic", default=25): cislo(6, 160),
            vol.Required("fazy", default="3"): vyber(["1", "3"], "fazy"),
        }
        return self.async_show_form(step_id="istic", data_schema=self._s_predvolbami(pole))

    def _s_predvolbami(self, pole):
        """Pri zmene nastavenia predvyplní doterajšie hodnoty."""
        schema = vol.Schema(pole)
        if self.source != SOURCE_RECONFIGURE:
            return schema
        stare = dict(self._get_reconfigure_entry().data)
        if "fazy" in stare:
            stare["fazy"] = str(stare["fazy"])
        return self.add_suggested_values_to_schema(schema, stare)

    async def _uloz(self):
        v = self._volba
        casti = [v["energia"].replace("elektrina", "Elektrina").replace("plyn", "Plyn"), v["dodavatel"], v.get("uzemie"), v["sadzba"]]
        titulok = " ".join(c for c in casti if c)
        if self.source == SOURCE_RECONFIGURE:
            return self.async_update_reload_and_abort(self._get_reconfigure_entry(), title=titulok, data=v)
        return self.async_create_entry(title=titulok, data=v)
