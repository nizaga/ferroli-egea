"""The Ferroli Egea integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FerroliEgeaApi
from .const import CONF_DEVICE_ID
from .coordinator import FerroliEgeaCoordinator

PLATFORMS: list[Platform] = [
    Platform.WATER_HEATER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]

type FerroliEgeaConfigEntry = ConfigEntry[FerroliEgeaCoordinator]


async def async_setup_entry(
    hass: HomeAssistant, entry: FerroliEgeaConfigEntry
) -> bool:
    """Set up Ferroli Egea from a config entry."""
    session = async_get_clientsession(hass)
    api = FerroliEgeaApi(
        session, entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD]
    )
    coordinator = FerroliEgeaCoordinator(
        hass, entry, api, entry.data[CONF_DEVICE_ID]
    )
    await coordinator.async_load_operation_modes()
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: FerroliEgeaConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
