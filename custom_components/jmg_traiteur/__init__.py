"""Intégration JMG Traiteur : menus commandés et repas à payer."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change

from .coordinator import JMGCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]

type JMGConfigEntry = ConfigEntry[JMGCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: JMGConfigEntry) -> bool:
    coordinator = JMGCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    @callback
    def _minuit(_now) -> None:
        # « Repas du jour » et « de demain » changent à minuit, sans relire le site.
        coordinator.async_update_listeners()

    entry.async_on_unload(async_track_time_change(hass, _minuit, hour=0, minute=0, second=5))
    entry.async_on_unload(entry.add_update_listener(_options_modifiees))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _options_modifiees(hass: HomeAssistant, entry: JMGConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: JMGConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
